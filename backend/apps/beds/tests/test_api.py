import pytest
from django.urls import reverse
from rest_framework import status

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed, BedStatusLog
from apps.beds.services import TRANSITION_ROLES, change_bed_status
from apps.housekeeping.choices import BedTaskStatus, BedTaskType
from apps.housekeeping.models import BedTask


@pytest.mark.django_db
def test_admin_can_create_edit_and_deactivate_beds(api_client, admin_user, bed_factory):
    api_client.force_authenticate(admin_user)
    response = api_client.post(
        reverse("bed-list"),
        {"code": "uci-01", "ward": " Sala A ", "notes": "Prueba ficticia"},
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    bed_id = response.data["id"]
    assert response.data["code"] == "UCI-01"
    assert response.data["ward"] == "Sala A"

    edit_response = api_client.patch(
        reverse("bed-detail", args=(bed_id,)),
        {"ward": "Sala B"},
        format="json",
    )
    assert edit_response.status_code == status.HTTP_200_OK
    assert edit_response.data["ward"] == "Sala B"

    deactivate_response = api_client.post(
        reverse("bed-deactivate", args=(bed_id,))
    )
    assert deactivate_response.status_code == status.HTTP_200_OK
    assert deactivate_response.data["is_active"] is False
    assert deactivate_response.data["allowed_transitions"] == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    tuple(role for role in UserRole if role != UserRole.ADMINISTRADOR),
)
def test_non_admin_roles_cannot_manage_beds(
    api_client, user_factory, bed_factory, role
):
    actor = user_factory(role, username=f"bed-manager-{role}")
    bed = bed_factory(code=f"UCI-{role}")
    api_client.force_authenticate(actor)
    detail_url = reverse("bed-detail", args=(bed.pk,))

    responses = (
        api_client.post(
            reverse("bed-list"),
            {"code": f"NEW-{role}", "ward": "Sala A"},
            format="json",
        ),
        api_client.patch(detail_url, {"ward": "Sala B"}, format="json"),
        api_client.post(reverse("bed-deactivate", args=(bed.pk,))),
        api_client.post(reverse("bed-activate", args=(bed.pk,))),
    )
    assert [response.status_code for response in responses] == [
        status.HTTP_403_FORBIDDEN
    ] * 4


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_all_authenticated_roles_can_view_active_beds(
    api_client, user_factory, bed_factory, role
):
    actor = user_factory(role, username=f"bed-reader-{role}")
    active = bed_factory(code=f"ACT-{role}")
    inactive = bed_factory(code=f"INACT-{role}", is_active=False)
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("bed-list"), {"is_active": "false"})

    assert response.status_code == status.HTTP_200_OK
    if role == UserRole.ADMINISTRADOR:
        assert [item["id"] for item in response.data] == [inactive.pk]
        assert response.data[0]["status"] == inactive.status
        assert response.data[0]["allowed_transitions"] == []
    else:
        assert [item["id"] for item in response.data] == [active.pk]
        assert response.data[0]["status"] == active.status
        assert response.data[0]["allowed_transitions"] == [
            to_status
            for (from_status, to_status), roles in TRANSITION_ROLES.items()
            if from_status == active.status and role in roles
        ]


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_active_patient_hides_cleaning_transition_without_per_bed_queries(
    api_client,
    user_factory,
    admin_user,
    bed_factory,
    active_inpatient_factory,
    django_assert_num_queries,
    role,
):
    _, active_bed = active_inpatient_factory(
        actor=admin_user,
        suffix=f"transition-guard-{role}",
    )
    manual_bed = bed_factory(
        code=f"MANUAL-{role}",
        status=BedStatus.OCUPADA,
    )
    actor = user_factory(role, username=f"transition-reader-{role}")
    api_client.force_authenticate(actor)

    with django_assert_num_queries(1):
        response = api_client.get(reverse("bed-list"))

    assert response.status_code == status.HTTP_200_OK
    beds_by_id = {item["id"]: item for item in response.data}
    assert BedStatus.EN_LIMPIEZA not in beds_by_id[active_bed.pk]["allowed_transitions"]
    assert (
        BedStatus.EN_LIMPIEZA in beds_by_id[manual_bed.pk]["allowed_transitions"]
    ) is (role in TRANSITION_ROLES[(BedStatus.OCUPADA, BedStatus.EN_LIMPIEZA)])


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("initial_status", "target_status", "task_type", "worker_role"),
    (
        (
            BedStatus.EN_LIMPIEZA,
            BedStatus.DISPONIBLE,
            BedTaskType.LIMPIEZA,
            UserRole.LIMPIEZA,
        ),
        (
            BedStatus.EN_LIMPIEZA,
            BedStatus.EN_MANTENIMIENTO,
            BedTaskType.LIMPIEZA,
            UserRole.LIMPIEZA,
        ),
        (
            BedStatus.EN_MANTENIMIENTO,
            BedStatus.DISPONIBLE,
            BedTaskType.MANTENIMIENTO,
            UserRole.MANTENIMIENTO,
        ),
    ),
)
def test_only_operational_role_can_close_task_through_change_status(
    api_client,
    user_factory,
    bed_factory,
    initial_status,
    target_status,
    task_type,
    worker_role,
):
    requester = user_factory(
        UserRole.ENFERMERIA,
        username=f"transition-requester-{task_type}-{target_status}",
    )
    bed = bed_factory(
        code=f"C-{task_type[0]}-{target_status[:4]}",
        status=(
            BedStatus.OCUPADA
            if initial_status == BedStatus.EN_LIMPIEZA
            else BedStatus.DISPONIBLE
        ),
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=requester,
        to_status=initial_status,
    )
    task = BedTask.objects.get(bed=bed, task_type=task_type)
    original_log_count = BedStatusLog.objects.filter(bed=bed).count()
    administrator = user_factory(
        UserRole.ADMINISTRADOR,
        username=f"transition-admin-{task_type}-{target_status}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(administrator)

    forbidden = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": target_status},
        format="json",
    )

    assert forbidden.status_code == status.HTTP_403_FORBIDDEN
    bed.refresh_from_db()
    task.refresh_from_db()
    assert bed.status == initial_status
    assert task.status == BedTaskStatus.PENDIENTE
    assert BedStatusLog.objects.filter(bed=bed).count() == original_log_count

    worker = user_factory(
        worker_role,
        username=f"transition-worker-{task_type}-{target_status}",
    )
    api_client.force_authenticate(worker)
    allowed = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": target_status},
        format="json",
    )

    assert allowed.status_code == status.HTTP_200_OK
    bed.refresh_from_db()
    task.refresh_from_db()
    assert bed.status == target_status
    assert task.status == BedTaskStatus.FINALIZADA
    if target_status == BedStatus.EN_MANTENIMIENTO:
        assert BedTask.objects.filter(
            bed=bed,
            task_type=BedTaskType.MANTENIMIENTO,
            status=BedTaskStatus.PENDIENTE,
        ).exists()


@pytest.mark.django_db
def test_admin_can_list_inactive_beds_and_filter(api_client, admin_user, bed_factory):
    active = bed_factory(code="UCI-ACTIVE")
    inactive = bed_factory(code="UCI-INACTIVE", is_active=False)
    api_client.force_authenticate(admin_user)

    all_response = api_client.get(reverse("bed-list"))
    inactive_response = api_client.get(
        reverse("bed-list"),
        {"is_active": "false"},
    )
    active_response = api_client.get(
        reverse("bed-list"),
        {"is_active": "true"},
    )

    assert {item["id"] for item in all_response.data} == {active.pk, inactive.pk}
    assert [item["id"] for item in inactive_response.data] == [inactive.pk]
    assert [item["id"] for item in active_response.data] == [active.pk]
    assert inactive_response.data[0]["allowed_transitions"] == []


@pytest.mark.django_db
@pytest.mark.parametrize("method", ("put", "patch"))
@pytest.mark.parametrize("field", ("status", "is_active"))
def test_generic_bed_write_rejects_status_and_activation_fields(
    api_client, admin_user, bed_factory, method, field
):
    bed = bed_factory()
    api_client.force_authenticate(admin_user)

    data = {"code": bed.code, "ward": bed.ward, "notes": bed.notes}
    data[field] = BedStatus.OCUPADA if field == "status" else False
    response = getattr(api_client, method)(
        reverse("bed-detail", args=(bed.pk,)), data, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    bed.refresh_from_db()
    assert bed.status == BedStatus.DISPONIBLE
    assert bed.is_active


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field", "value"),
    (("code", "   "), ("ward", "  ")),
)
def test_create_rejects_blank_required_fields(api_client, admin_user, field, value):
    api_client.force_authenticate(admin_user)
    data = {"code": "UCI-NEW", "ward": "Sala A"}
    data[field] = value

    response = api_client.post(reverse("bed-list"), data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    ("UCI 01", "-UCI", "UCI_", "UCI/01", "É-01", "A" * 21),
)
def test_create_and_update_reject_invalid_bed_code_format(
    api_client,
    admin_user,
    bed_factory,
    code,
):
    api_client.force_authenticate(admin_user)
    create_response = api_client.post(
        reverse("bed-list"),
        {"code": code, "ward": "Sala de prueba"},
        format="json",
    )
    bed = bed_factory(code="UCI-VALID")
    update_response = api_client.patch(
        reverse("bed-detail", args=(bed.pk,)),
        {"code": code},
        format="json",
    )

    assert create_response.status_code == status.HTTP_400_BAD_REQUEST
    assert update_response.status_code == status.HTTP_400_BAD_REQUEST
    bed.refresh_from_db()
    assert bed.code == "UCI-VALID"


@pytest.mark.django_db
def test_patch_other_fields_does_not_reject_legacy_invalid_bed_code(
    api_client,
    admin_user,
    bed_factory,
):
    bed = bed_factory()
    Bed.objects.filter(pk=bed.pk).update(code="OLD CODE")
    api_client.force_authenticate(admin_user)

    response = api_client.patch(
        reverse("bed-detail", args=(bed.pk,)),
        {"ward": "Sala actualizada"},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["code"] == "OLD CODE"
    assert response.data["ward"] == "Sala actualizada"
    assert Bed.objects.get(pk=bed.pk).code == "OLD CODE"


@pytest.mark.django_db
def test_duplicate_bed_code_is_case_insensitive(api_client, admin_user, bed_factory):
    bed_factory(code="uci-duplicate")
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        reverse("bed-list"),
        {"code": "UCI-DUPLICATE", "ward": "Sala A"},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_status_change_records_actor_time_and_comment(
    api_client, admin_user, user_factory, bed_factory
):
    bed = bed_factory()
    nurse = user_factory(
        UserRole.ENFERMERIA,
        username="nurse-second-status-change",
    )
    api_client.force_authenticate(admin_user)

    first_response = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.OCUPADA, "comment": "Ingreso ficticio"},
        format="json",
    )
    api_client.force_authenticate(nurse)
    second_response = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.EN_LIMPIEZA, "comment": "Limpieza ficticia"},
        format="json",
    )

    assert first_response.status_code == status.HTTP_200_OK
    assert second_response.status_code == status.HTTP_200_OK
    logs = list(BedStatusLog.objects.filter(bed=bed).order_by("created_at", "pk"))
    assert [
        (log.previous_status, log.new_status, log.changed_by, log.comment)
        for log in logs
    ] == [
        (BedStatus.DISPONIBLE, BedStatus.OCUPADA, admin_user, "Ingreso ficticio"),
        (BedStatus.OCUPADA, BedStatus.EN_LIMPIEZA, nurse, "Limpieza ficticia"),
    ]
    assert all(log.created_at is not None for log in logs)


@pytest.mark.django_db
def test_same_status_and_unknown_transition_return_400_without_new_log(
    api_client, admin_user, bed_factory
):
    bed = bed_factory()
    api_client.force_authenticate(admin_user)
    original_log_count = BedStatusLog.objects.count()

    same_status = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.DISPONIBLE},
        format="json",
    )
    invalid_transition = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.EN_LIMPIEZA},
        format="json",
    )

    assert same_status.status_code == status.HTTP_400_BAD_REQUEST
    assert invalid_transition.status_code == status.HTTP_400_BAD_REQUEST
    assert BedStatusLog.objects.count() == original_log_count


@pytest.mark.django_db
def test_maintenance_transition_comment_over_200_characters_is_rejected(
    api_client,
    admin_user,
    bed_factory,
):
    bed = bed_factory()
    api_client.force_authenticate(admin_user)
    original_logs = BedStatusLog.objects.count()

    response = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {
            "to_status": BedStatus.EN_MANTENIMIENTO,
            "comment": "x" * 201,
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    bed.refresh_from_db()
    assert bed.status == BedStatus.DISPONIBLE
    assert BedStatusLog.objects.count() == original_logs


@pytest.mark.django_db
def test_role_forbidden_transition_returns_403(api_client, user_factory, bed_factory):
    actor = user_factory(UserRole.ENFERMERIA, username="nurse-status-change")
    bed = bed_factory()
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.RESERVADA},
        format="json",
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert BedStatusLog.objects.filter(bed=bed).count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_complete_api_transition_role_matrix(
    api_client, user_factory, bed_factory, role
):
    role_index = tuple(UserRole).index(role)
    status_indexes = {value: index for index, value in enumerate(BedStatus)}
    for from_status in BedStatus:
        for to_status in BedStatus:
            bed = bed_factory(
                code=(
                    f"M{role_index}"
                    f"{status_indexes[from_status]}"
                    f"{status_indexes[to_status]}"
                ),
                status=from_status,
            )
            actor = user_factory(
                role,
                username=f"matrix-{role}-{from_status}-{to_status}",
            )
            api_client.force_authenticate(actor)
            response = api_client.post(
                reverse("bed-change-status", args=(bed.pk,)),
                {"to_status": to_status},
                format="json",
            )
            allowed_roles = TRANSITION_ROLES.get((from_status, to_status))
            if allowed_roles is None:
                expected_status = status.HTTP_400_BAD_REQUEST
            elif role in allowed_roles:
                expected_status = status.HTTP_200_OK
            else:
                expected_status = status.HTTP_403_FORBIDDEN
            assert response.status_code == expected_status, (
                role,
                from_status,
                to_status,
            )


@pytest.mark.django_db
def test_inactive_bed_rejects_status_change(api_client, admin_user, bed_factory):
    bed = bed_factory(is_active=False)
    api_client.force_authenticate(admin_user)
    original_status = bed.status

    response = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.OCUPADA},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert BedStatusLog.objects.filter(bed=bed).count() == 0
    bed.refresh_from_db()
    assert bed.status == original_status
    assert bed.is_active is False


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_history_is_admin_only(api_client, user_factory, bed_factory, role):
    bed = bed_factory()
    actor = user_factory(role, username=f"history-reader-{role}")
    BedStatusLog.objects.create(
        bed=bed,
        previous_status=None,
        new_status=BedStatus.DISPONIBLE,
        changed_by=actor,
        comment="Registro inicial",
    )
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("bed-history", args=(bed.pk,)))

    expected = (
        status.HTTP_200_OK
        if role == UserRole.ADMINISTRADOR
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected
    if role == UserRole.ADMINISTRADOR:
        assert response.data[0]["changed_by_username"] == actor.username
        assert response.data[0]["created_at"]


@pytest.mark.django_db
def test_activate_is_admin_only_idempotent_and_does_not_add_status_log(
    api_client, admin_user, bed_factory
):
    bed = bed_factory(is_active=False)
    initial_logs = BedStatusLog.objects.count()
    api_client.force_authenticate(admin_user)

    first_response = api_client.post(reverse("bed-activate", args=(bed.pk,)))
    second_response = api_client.post(reverse("bed-activate", args=(bed.pk,)))

    assert first_response.status_code == status.HTTP_200_OK
    assert second_response.status_code == status.HTTP_200_OK
    assert first_response.data["is_active"] is True
    assert second_response.data["is_active"] is True
    assert BedStatusLog.objects.count() == initial_logs


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bed_status",
    tuple(value for value in BedStatus if value not in (
        BedStatus.DISPONIBLE,
        BedStatus.EN_MANTENIMIENTO,
    )),
)
def test_deactivation_rejects_non_deactivatable_statuses(
    api_client, admin_user, bed_factory, bed_status
):
    bed = bed_factory(status=bed_status)
    api_client.force_authenticate(admin_user)

    response = api_client.post(reverse("bed-deactivate", args=(bed.pk,)))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    bed.refresh_from_db()
    assert bed.is_active


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bed_status",
    (BedStatus.DISPONIBLE, BedStatus.EN_MANTENIMIENTO),
)
def test_deactivation_is_allowed_only_for_deactivatable_statuses(
    api_client, admin_user, bed_factory, bed_status
):
    bed = bed_factory(status=bed_status)
    api_client.force_authenticate(admin_user)

    response = api_client.post(reverse("bed-deactivate", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == bed_status
    assert response.data["is_active"] is False
    assert response.data["allowed_transitions"] == []
    bed.refresh_from_db()
    assert bed.status == bed_status
    assert not BedStatusLog.objects.filter(bed=bed).exists()


@pytest.mark.django_db
def test_delete_bed_is_not_allowed(api_client, admin_user, bed_factory):
    bed = bed_factory()
    api_client.force_authenticate(admin_user)

    response = api_client.delete(reverse("bed-detail", args=(bed.pk,)))

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db
def test_bed_endpoints_require_authentication(api_client, bed_factory):
    bed = bed_factory()

    list_response = api_client.get(reverse("bed-list"))
    status_response = api_client.post(
        reverse("bed-change-status", args=(bed.pk,)),
        {"to_status": BedStatus.OCUPADA},
        format="json",
    )
    history_response = api_client.get(reverse("bed-history", args=(bed.pk,)))

    assert list_response.status_code == status.HTTP_401_UNAUTHORIZED
    assert status_response.status_code == status.HTTP_401_UNAUTHORIZED
    assert history_response.status_code == status.HTTP_401_UNAUTHORIZED
