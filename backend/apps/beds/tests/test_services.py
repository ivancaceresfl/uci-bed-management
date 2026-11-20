import pytest
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed, BedStatusLog
from apps.beds.services import (
    TRANSITION_ROLES,
    activate_bed,
    allowed_transitions_for,
    change_bed_status,
    create_bed,
    deactivate_bed,
    validate_bed_transition,
)


@pytest.mark.parametrize(
    ("from_status", "to_status", "role"),
    tuple(
        (from_status, to_status, role)
        for from_status in BedStatus
        for to_status in BedStatus
        for role in UserRole
    ),
)
def test_complete_transition_matrix_uses_central_service_table(
    from_status, to_status, role
):
    allowed_roles = TRANSITION_ROLES.get((from_status, to_status))
    if allowed_roles is None:
        with pytest.raises(ValidationError):
            validate_bed_transition(
                from_status=from_status,
                to_status=to_status,
                role=role,
            )
    elif role in allowed_roles:
        validate_bed_transition(
            from_status=from_status,
            to_status=to_status,
            role=role,
        )
    else:
        with pytest.raises(PermissionDenied):
            validate_bed_transition(
                from_status=from_status,
                to_status=to_status,
                role=role,
            )


@pytest.mark.parametrize("role", tuple(UserRole))
def test_allowed_transitions_are_filtered_by_role(role):
    for bed_status in BedStatus:
        actual = allowed_transitions_for(status=bed_status, role=role)
        expected = [
            to_status
            for (from_status, to_status), roles in TRANSITION_ROLES.items()
            if from_status == bed_status and role in roles
        ]
        assert actual == expected


def test_inactive_bed_has_no_allowed_transitions():
    assert (
        allowed_transitions_for(
            status=BedStatus.DISPONIBLE,
            role=UserRole.ADMINISTRADOR,
            is_active=False,
        )
        == []
    )


@pytest.mark.django_db
def test_same_status_is_rejected_without_creating_history(
    bed_factory, admin_user
):
    bed = bed_factory(status=BedStatus.DISPONIBLE)
    original_log_count = BedStatusLog.objects.count()

    with pytest.raises(ValidationError):
        change_bed_status(
            bed_id=bed.pk,
            actor=admin_user,
            to_status=BedStatus.DISPONIBLE,
        )

    bed.refresh_from_db()
    assert bed.status == BedStatus.DISPONIBLE
    assert BedStatusLog.objects.count() == original_log_count


@pytest.mark.django_db
def test_inactive_bed_rejects_status_change(bed_factory, admin_user):
    bed = bed_factory(is_active=False)
    original_log_count = BedStatusLog.objects.count()

    with pytest.raises(ValidationError):
        change_bed_status(
            bed_id=bed.pk,
            actor=admin_user,
            to_status=BedStatus.OCUPADA,
        )

    assert BedStatusLog.objects.count() == original_log_count


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field", "value"),
    (("status", BedStatus.OCUPADA), ("is_active", False)),
)
def test_create_bed_rejects_explicit_status_and_activation(
    admin_user, field, value
):
    data = {"code": "UCI-SERVICE", "ward": "Sala de prueba", field: value}

    with pytest.raises(ValidationError) as error:
        create_bed(actor=admin_user, data=data)

    assert field in error.value.detail
    assert not Bed.objects.filter(code="UCI-SERVICE").exists()
    assert not BedStatusLog.objects.filter(bed__code="UCI-SERVICE").exists()


@pytest.mark.django_db
def test_create_bed_always_uses_available_and_active_defaults(admin_user):
    bed = create_bed(
        actor=admin_user,
        data={"code": "UCI-SERVICE", "ward": "Sala de prueba"},
    )

    assert bed.status == BedStatus.DISPONIBLE
    assert bed.is_active


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    tuple(role for role in UserRole if role != UserRole.ADMINISTRADOR),
)
def test_deactivate_bed_rejects_non_admin_roles(user_factory, bed_factory, role):
    actor = user_factory(role, username=f"deactivate-service-{role}")
    bed = bed_factory()

    with pytest.raises(PermissionDenied):
        deactivate_bed(bed_id=bed.pk, actor=actor)

    bed.refresh_from_db()
    assert bed.is_active


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    tuple(role for role in UserRole if role != UserRole.ADMINISTRADOR),
)
def test_activate_bed_rejects_non_admin_roles(user_factory, bed_factory, role):
    actor = user_factory(role, username=f"activate-service-{role}")
    bed = bed_factory(is_active=False)

    with pytest.raises(PermissionDenied):
        activate_bed(bed_id=bed.pk, actor=actor)

    bed.refresh_from_db()
    assert not bed.is_active


@pytest.mark.django_db
def test_deactivate_bed_accepts_administrator(admin_user, bed_factory):
    bed = bed_factory()

    result = deactivate_bed(bed_id=bed.pk, actor=admin_user)

    assert result.pk == bed.pk
    assert not result.is_active


@pytest.mark.django_db
def test_activate_bed_accepts_administrator(admin_user, bed_factory):
    bed = bed_factory(is_active=False)

    result = activate_bed(bed_id=bed.pk, actor=admin_user)

    assert result.pk == bed.pk
    assert result.is_active


@pytest.mark.django_db
@pytest.mark.parametrize("operation", ("activate", "deactivate"))
def test_bed_activation_services_do_not_trust_superuser_flags(
    user_factory, bed_factory, operation
):
    actor = user_factory(
        UserRole.MEDICO,
        username=f"bed-service-superuser-{operation}",
        is_staff=True,
        is_superuser=True,
    )
    bed = bed_factory(is_active=(operation == "deactivate"))
    service = activate_bed if operation == "activate" else deactivate_bed

    with pytest.raises(PermissionDenied):
        service(bed_id=bed.pk, actor=actor)

    bed.refresh_from_db()
    assert bed.is_active is (operation == "deactivate")
