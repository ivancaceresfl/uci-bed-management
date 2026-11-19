import pytest
from django.urls import reverse
from rest_framework import status

from apps.accounts.choices import UserRole
from apps.accounts.models import User

NON_ADMIN_ROLES = (
    UserRole.MEDICO,
    UserRole.ENFERMERIA,
    UserRole.LABORATORIO,
    UserRole.LIMPIEZA,
    UserRole.MANTENIMIENTO,
)


@pytest.mark.django_db
def test_admin_can_create_user_with_required_role_and_hashed_password(
    api_client, admin_user
):
    assert not admin_user.is_superuser
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        reverse("user-list"),
        {
            "username": "nurse",
            "first_name": "Ana",
            "last_name": "Prueba",
            "password": "Secure-test-password-42!",
            "role": UserRole.ENFERMERIA,
        },
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert "password" not in response.data
    user = User.objects.get(username="nurse")
    assert user.check_password("Secure-test-password-42!")
    assert user.password != "Secure-test-password-42!"
    assert user.email == ""
    assert user.role == UserRole.ENFERMERIA


@pytest.mark.django_db
def test_admin_cannot_create_user_without_role(api_client, admin_user):
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        reverse("user-list"),
        {
            "username": "missing-role",
            "password": "Secure-test-password-42!",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not User.objects.filter(username="missing-role").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_non_admin_roles_cannot_manage_users(
    api_client, user_factory, role
):
    actor = user_factory(role, username=f"actor-{role}")
    target = user_factory(UserRole.MEDICO, username=f"target-{role}")
    api_client.force_authenticate(actor)
    user_url = reverse("user-detail", args=(target.pk,))
    create_data = {
        "username": f"created-{role}",
        "password": "Secure-test-password-42!",
        "role": UserRole.MEDICO,
    }

    responses = (
        api_client.get(reverse("user-list")),
        api_client.post(reverse("user-list"), create_data, format="json"),
        api_client.get(user_url),
        api_client.patch(
            user_url,
            {"role": UserRole.LIMPIEZA},
            format="json",
        ),
        api_client.put(
            user_url,
            {
                "username": target.username,
                "first_name": target.first_name,
                "last_name": target.last_name,
                "email": target.email,
                "role": UserRole.LIMPIEZA,
            },
            format="json",
        ),
        api_client.post(f"{user_url}deactivate/"),
        api_client.post(f"{user_url}activate/"),
    )

    assert [response.status_code for response in responses] == [
        status.HTTP_403_FORBIDDEN
    ] * 7


@pytest.mark.django_db
def test_superuser_with_non_admin_role_is_forbidden(api_client, user_factory):
    actor = user_factory(
        UserRole.MEDICO,
        username="medical-superuser",
        is_superuser=True,
        is_staff=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("user-list"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_unauthenticated_user_cannot_manage_users(api_client):
    response = api_client.get(reverse("user-list"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
@pytest.mark.parametrize("role", UserRole.values)
def test_authenticated_user_can_get_own_profile(api_client, user_factory, role):
    password = "Secure-test-password-42!"
    user = user_factory(
        role,
        username=f"profile-{role}",
        first_name="Ana",
        last_name="Prueba",
        email="ana@example.com",
    )
    api_client.force_authenticate(user)

    response = api_client.get(reverse("current-user"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {
        "id": user.pk,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "role": user.role,
    }
    assert "password" not in response.data
    assert password not in str(response.data)


@pytest.mark.django_db
def test_current_user_profile_requires_authentication(api_client):
    response = api_client.get(reverse("current-user"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_inactive_user_cannot_get_own_profile(api_client, user_factory):
    user = user_factory(UserRole.MEDICO, username="inactive-profile")
    token_response = api_client.post(
        reverse("token_obtain_pair"),
        {
            "username": user.username,
            "password": "Secure-test-password-42!",
        },
        format="json",
    )
    assert token_response.status_code == status.HTTP_200_OK
    user.is_active = False
    user.save(update_fields=("is_active",))
    api_client.credentials(
        HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
    )

    response = api_client.get(reverse("current-user"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
@pytest.mark.parametrize("method", ("post", "put", "patch", "delete"))
def test_current_user_profile_rejects_write_methods(
    api_client, user_factory, method
):
    user = user_factory(
        UserRole.MEDICO,
        username="read-only-profile",
        first_name="Ana",
    )
    api_client.force_authenticate(user)

    response = getattr(api_client, method)(
        reverse("current-user"),
        {"first_name": "Changed"},
        format="json",
    )

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    user.refresh_from_db()
    assert user.first_name == "Ana"


@pytest.mark.django_db
def test_admin_panel_route_is_removed(api_client):
    response = api_client.get("/admin/")

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
@pytest.mark.parametrize(
    "method,operation",
    (
        ("get", "list"),
        ("post", "create"),
        ("get", "view"),
        ("put", "edit"),
        ("patch", "edit"),
        ("post", "deactivate"),
        ("post", "activate"),
    ),
)
def test_unauthenticated_user_cannot_access_user_management_operations(
    api_client, user_factory, method, operation
):
    target = user_factory(UserRole.MEDICO, username=f"unauth-target-{operation}")
    detail_url = reverse("user-detail", args=(target.pk,))
    if operation == "list":
        url = reverse("user-list")
        data = None
    elif operation == "create":
        url = reverse("user-list")
        data = {
            "username": "unauth-created",
            "password": "Secure-test-password-42!",
            "role": UserRole.MEDICO,
        }
    elif operation in ("deactivate", "activate"):
        url = f"{detail_url}{operation}/"
        data = None
    else:
        url = detail_url
        data = {
            "username": target.username,
            "first_name": target.first_name,
            "last_name": target.last_name,
            "email": target.email,
            "role": UserRole.LIMPIEZA,
        }

    response = getattr(api_client, method)(url, data, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_admin_cannot_create_user_with_invalid_role(api_client, admin_user):
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        reverse("user-list"),
        {
            "username": "invalid-role-user",
            "password": "Secure-test-password-42!",
            "role": "unknown",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not User.objects.filter(username="invalid-role-user").exists()


@pytest.mark.django_db
def test_password_is_not_returned_by_user_management_responses(
    api_client, admin_user
):
    password = "Secure-test-password-42!"
    api_client.force_authenticate(admin_user)

    def assert_password_not_exposed(response):
        response.render()
        data = response.data
        records = data if isinstance(data, list) else [data]
        assert all(
            isinstance(record, dict) and "password" not in record
            for record in records
        )
        assert password not in response.content.decode()

    create_response = api_client.post(
        reverse("user-list"),
        {
            "username": "password-hidden",
            "first_name": "Ana",
            "last_name": "Prueba",
            "password": password,
            "role": UserRole.ENFERMERIA,
        },
        format="json",
    )
    assert create_response.status_code == status.HTTP_201_CREATED
    assert_password_not_exposed(create_response)
    target = User.objects.get(username="password-hidden")
    assert target.password != password
    assert target.check_password(password)

    token_response = api_client.post(
        reverse("token_obtain_pair"),
        {"username": target.username, "password": password},
        format="json",
    )
    assert token_response.status_code == status.HTTP_200_OK
    assert_password_not_exposed(token_response)
    refresh_response = api_client.post(
        reverse("token_refresh"),
        {"refresh": token_response.data["refresh"]},
        format="json",
    )
    assert refresh_response.status_code == status.HTTP_200_OK
    assert_password_not_exposed(refresh_response)

    responses = (
        api_client.get(reverse("user-list")),
        api_client.get(reverse("user-detail", args=(target.pk,))),
        api_client.put(
            reverse("user-detail", args=(target.pk,)),
            {
                "username": target.username,
                "first_name": target.first_name,
                "last_name": target.last_name,
                "email": target.email,
                "role": target.role,
            },
            format="json",
        ),
        api_client.patch(
            reverse("user-detail", args=(target.pk,)),
            {"first_name": "Ana Actualizada"},
            format="json",
        ),
        api_client.post(
            f"{reverse('user-detail', args=(target.pk,))}deactivate/"
        ),
    )

    assert [response.status_code for response in responses] == [
        status.HTTP_200_OK
    ] * len(responses)
    for response in responses:
        assert_password_not_exposed(response)


@pytest.mark.django_db
def test_login_rejects_invalid_password(api_client, user_factory):
    user = user_factory(UserRole.MEDICO, username="bad-password-login")

    response = api_client.post(
        reverse("token_obtain_pair"),
        {"username": user.username, "password": "wrong-password"},
        format="json",
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_role_choices_are_authenticated_and_use_shared_enum(
    api_client, admin_user
):
    response = api_client.get(reverse("roles"))
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

    api_client.force_authenticate(admin_user)
    response = api_client.get(reverse("roles"))

    assert response.status_code == status.HTTP_200_OK
    assert [role["value"] for role in response.data] == list(UserRole.values)


@pytest.mark.django_db
@pytest.mark.parametrize("method", ("patch", "put"))
def test_admin_cannot_demote_self_through_generic_edit(
    api_client, admin_user, method
):
    api_client.force_authenticate(admin_user)
    data = {"role": UserRole.MEDICO}
    if method == "put":
        data.update(
            username=admin_user.username,
            first_name=admin_user.first_name,
            last_name=admin_user.last_name,
            email=admin_user.email,
        )

    response = getattr(api_client, method)(
        reverse("user-detail", args=(admin_user.pk,)),
        data,
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    admin_user.refresh_from_db()
    assert admin_user.role == UserRole.ADMINISTRADOR


@pytest.mark.django_db
@pytest.mark.parametrize("method", ("patch", "put"))
def test_admin_can_assign_another_users_role_through_generic_edit(
    api_client, admin_user, user_factory, method
):
    target = user_factory(UserRole.MEDICO, username=f"role-target-{method}")
    api_client.force_authenticate(admin_user)
    data = {"role": UserRole.LIMPIEZA}
    if method == "put":
        data.update(
            username=target.username,
            first_name=target.first_name,
            last_name=target.last_name,
            email=target.email,
        )

    response = getattr(api_client, method)(
        reverse("user-detail", args=(target.pk,)),
        data,
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert target.role == UserRole.LIMPIEZA


@pytest.mark.django_db
def test_admin_can_edit_user_details_through_put_and_patch(
    api_client, admin_user, user_factory
):
    target = user_factory(UserRole.MEDICO, username="editable-user")
    api_client.force_authenticate(admin_user)
    user_url = reverse("user-detail", args=(target.pk,))

    put_response = api_client.put(
        user_url,
        {
            "username": target.username,
            "first_name": "Ana",
            "last_name": "Prueba",
            "email": "ana@example.com",
            "role": target.role,
        },
        format="json",
    )

    assert put_response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert target.first_name == "Ana"
    assert target.last_name == "Prueba"
    assert target.email == "ana@example.com"

    patch_response = api_client.patch(
        user_url,
        {"first_name": "Ana Actualizada"},
        format="json",
    )

    assert patch_response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert target.first_name == "Ana Actualizada"


@pytest.mark.django_db
def test_admin_cannot_assign_unknown_role(api_client, admin_user, user_factory):
    target = user_factory(UserRole.MEDICO, username="invalid-role-target")
    api_client.force_authenticate(admin_user)

    response = api_client.patch(
        reverse("user-detail", args=(target.pk,)),
        {"role": "unknown"},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    target.refresh_from_db()
    assert target.role == UserRole.MEDICO


@pytest.mark.django_db
def test_user_cannot_deactivate_self(api_client, admin_user):
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        f"{reverse('user-detail', args=(admin_user.pk,))}deactivate/"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    admin_user.refresh_from_db()
    assert admin_user.is_active


@pytest.mark.django_db
def test_admin_can_deactivate_another_user(api_client, admin_user, user_factory):
    target = user_factory(UserRole.MEDICO, username="to-deactivate")
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        f"{reverse('user-detail', args=(target.pk,))}deactivate/"
    )

    assert response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert not target.is_active
    assert "password" not in response.data


@pytest.mark.django_db
def test_admin_can_activate_an_inactive_user(api_client, admin_user, user_factory):
    target = user_factory(
        UserRole.MEDICO,
        username="to-activate",
        is_active=False,
    )
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        f"{reverse('user-detail', args=(target.pk,))}activate/"
    )

    assert response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert target.is_active
    assert response.data["id"] == target.pk
    assert response.data["is_active"] is True
    assert "password" not in response.data


@pytest.mark.django_db
def test_activating_an_active_user_is_idempotent(
    api_client, admin_user, user_factory
):
    target = user_factory(UserRole.MEDICO, username="already-active")
    original_updated_at = target.updated_at
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        f"{reverse('user-detail', args=(target.pk,))}activate/"
    )

    assert response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert target.is_active
    assert target.updated_at == original_updated_at
    assert response.data["is_active"] is True
    assert "password" not in response.data


@pytest.mark.django_db
def test_reactivated_user_can_log_in(api_client, admin_user, user_factory):
    target = user_factory(
        UserRole.MEDICO,
        username="reactivated-user",
        is_active=False,
    )
    api_client.force_authenticate(admin_user)
    activation_response = api_client.post(
        f"{reverse('user-detail', args=(target.pk,))}activate/"
    )
    assert activation_response.status_code == status.HTTP_200_OK

    api_client.force_authenticate(None)
    login_response = api_client.post(
        reverse("token_obtain_pair"),
        {
            "username": target.username,
            "password": "Secure-test-password-42!",
        },
        format="json",
    )

    assert login_response.status_code == status.HTTP_200_OK
    assert "access" in login_response.data
    assert "refresh" in login_response.data


@pytest.mark.django_db
def test_user_cannot_be_deleted(api_client, admin_user, user_factory):
    target = user_factory(UserRole.MEDICO, username="undeletable")
    api_client.force_authenticate(admin_user)

    response = api_client.delete(reverse("user-detail", args=(target.pk,)))

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    assert User.objects.filter(pk=target.pk).exists()


@pytest.mark.django_db
def test_deactivated_user_cannot_login_or_use_previously_issued_tokens(
    api_client, user_factory
):
    user = user_factory(UserRole.MEDICO, username="inactive-later")
    token_response = api_client.post(
        reverse("token_obtain_pair"),
        {"username": user.username, "password": "Secure-test-password-42!"},
        format="json",
    )
    assert token_response.status_code == status.HTTP_200_OK

    user.is_active = False
    user.save(update_fields=("is_active",))
    api_client.credentials(
        HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
    )

    response = api_client.get(reverse("user-list"))
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

    refresh_response = api_client.post(
        reverse("token_refresh"),
        {"refresh": token_response.data["refresh"]},
        format="json",
    )
    assert refresh_response.status_code == status.HTTP_401_UNAUTHORIZED

    login_response = api_client.post(
        reverse("token_obtain_pair"),
        {"username": user.username, "password": "Secure-test-password-42!"},
        format="json",
    )
    assert login_response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_refresh_error_is_same_for_missing_and_inactive_users(
    api_client, user_factory
):
    inactive_user = user_factory(
        UserRole.MEDICO,
        username="refresh-inactive-user",
    )
    inactive_token_response = api_client.post(
        reverse("token_obtain_pair"),
        {
            "username": inactive_user.username,
            "password": "Secure-test-password-42!",
        },
        format="json",
    )
    assert inactive_token_response.status_code == status.HTTP_200_OK
    inactive_user.is_active = False
    inactive_user.save(update_fields=("is_active",))

    missing_user = user_factory(
        UserRole.MEDICO,
        username="refresh-missing-user",
    )
    missing_token_response = api_client.post(
        reverse("token_obtain_pair"),
        {
            "username": missing_user.username,
            "password": "Secure-test-password-42!",
        },
        format="json",
    )
    assert missing_token_response.status_code == status.HTTP_200_OK
    missing_user.delete()

    inactive_response = api_client.post(
        reverse("token_refresh"),
        {"refresh": inactive_token_response.data["refresh"]},
        format="json",
    )
    missing_response = api_client.post(
        reverse("token_refresh"),
        {"refresh": missing_token_response.data["refresh"]},
        format="json",
    )

    assert inactive_response.status_code == status.HTTP_401_UNAUTHORIZED
    assert missing_response.status_code == status.HTTP_401_UNAUTHORIZED
    assert inactive_response.data == missing_response.data
    assert str(inactive_response.data["detail"]) == "Token de refresh no válido."


@pytest.mark.django_db
def test_access_token_stops_working_after_user_is_deactivated_via_api(
    api_client, admin_user, user_factory
):
    target = user_factory(UserRole.MEDICO, username="deactivate-token-user")
    token_response = api_client.post(
        reverse("token_obtain_pair"),
        {
            "username": target.username,
            "password": "Secure-test-password-42!",
        },
        format="json",
    )
    assert token_response.status_code == status.HTTP_200_OK

    access_token = token_response.data["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    assert api_client.get(reverse("roles")).status_code == status.HTTP_200_OK

    api_client.credentials()
    api_client.force_authenticate(admin_user)
    deactivate_response = api_client.post(
        f"{reverse('user-detail', args=(target.pk,))}deactivate/"
    )
    assert deactivate_response.status_code == status.HTTP_200_OK
    target.refresh_from_db()
    assert not target.is_active
    assert User.objects.filter(pk=target.pk).exists()

    api_client.force_authenticate(None)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    response = api_client.get(reverse("roles"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_cors_allows_vite_origin(api_client):
    response = api_client.options(
        reverse("token_obtain_pair"),
        HTTP_ORIGIN="http://localhost:5173",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
    )

    assert response["Access-Control-Allow-Origin"] == "http://localhost:5173"
