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
    update_bed,
    validate_bed_transition,
)
from apps.waitlist.choices import DischargeReason
from apps.waitlist.models import WaitlistEntry
from apps.waitlist.services import assign_entry, discharge_entry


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


def test_administrator_cannot_close_cleaning_or_maintenance_transitions():
    assert (
        allowed_transitions_for(
            status=BedStatus.EN_LIMPIEZA,
            role=UserRole.ADMINISTRADOR,
        )
        == []
    )
    assert BedStatus.DISPONIBLE not in allowed_transitions_for(
        status=BedStatus.EN_MANTENIMIENTO,
        role=UserRole.ADMINISTRADOR,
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
def test_direct_occupied_to_cleaning_is_blocked_for_active_patient(
    bed_factory,
    admin_user,
):
    from apps.accounts.choices import UserRole

    bed = bed_factory(status=BedStatus.DISPONIBLE)
    entry = WaitlistEntry.objects.create(
        full_name="Paciente Ficticio",
        document_number="BED-GUARD-001",
        age=40,
        reason="Motivo ficticio.",
        severity="urgente",
    )
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)
    nurse = type(admin_user).objects.create_user(
        username="bed-guard-nurse",
        password="Secure-test-password-42!",
        role=UserRole.ENFERMERIA,
    )

    with pytest.raises(ValidationError, match="egreso"):
        change_bed_status(
            bed_id=bed.pk,
            actor=nurse,
            to_status=BedStatus.EN_LIMPIEZA,
        )

    bed.refresh_from_db()
    assert bed.status == BedStatus.OCUPADA
    entry.refresh_from_db()
    assert entry.status == "asignado"


@pytest.mark.django_db
def test_manual_occupied_to_cleaning_without_active_patient_remains_allowed(
    bed_factory,
    user_factory,
):
    nurse = user_factory(UserRole.ENFERMERIA, username="manual-cleaning-nurse")
    bed = bed_factory(status=BedStatus.OCUPADA)

    changed = change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )

    assert changed.status == BedStatus.EN_LIMPIEZA


@pytest.mark.django_db
def test_bed_task_hooks_are_optional_for_beds_service(
    bed_factory,
    admin_user,
    monkeypatch,
):
    from apps.beds import services

    bed = bed_factory(status=BedStatus.OCUPADA)
    monkeypatch.setattr(services, "_bed_status_handler", None)

    changed = change_bed_status(
        bed_id=bed.pk,
        actor=admin_user,
        to_status=BedStatus.EN_LIMPIEZA,
    )

    assert changed.status == BedStatus.EN_LIMPIEZA


@pytest.mark.django_db
def test_egressed_patient_does_not_appear_as_occupant_severity(
    api_client,
    bed_factory,
    admin_user,
):
    from django.urls import reverse

    from apps.accounts.choices import UserRole

    bed = bed_factory()
    entry = WaitlistEntry.objects.create(
        full_name="Paciente Ficticio",
        document_number="BED-EGRESS-001",
        age=40,
        reason="Motivo ficticio.",
        severity="critico",
    )
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)
    discharge_entry(
        entry_id=entry.pk,
        actor=admin_user,
        reason=DischargeReason.ALTA,
    )
    from apps.beds.services import change_bed_status

    cleaner = type(admin_user).objects.create_user(
        username="bed-egress-cleaner",
        password="Secure-test-password-42!",
        role=UserRole.LIMPIEZA,
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=cleaner,
        to_status=BedStatus.DISPONIBLE,
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=admin_user,
        to_status=BedStatus.OCUPADA,
    )
    doctor = type(admin_user).objects.create_user(
        username="bed-egress-doctor",
        password="Secure-test-password-42!",
        role=UserRole.MEDICO,
    )
    api_client.force_authenticate(doctor)

    response = api_client.get(reverse("bed-list"))

    bed_data = next(item for item in response.data if item["id"] == bed.pk)
    assert bed_data["status"] == BedStatus.OCUPADA
    assert bed_data["occupant_severity"] is None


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
    "code",
    ("", "UCI 01", "-UCI", "UCI_", "UCI/01", "É-01", "A" * 21),
)
def test_create_bed_service_rejects_invalid_code_format(admin_user, code):
    with pytest.raises(ValidationError) as error:
        create_bed(
            actor=admin_user,
            data={"code": code, "ward": "Sala de prueba"},
        )

    assert "code" in error.value.detail
    assert not Bed.objects.filter(ward="Sala de prueba").exists()


@pytest.mark.django_db
def test_update_bed_service_validates_changed_code_but_allows_legacy_code_updates(
    bed_factory,
):
    bed = bed_factory()
    Bed.objects.filter(pk=bed.pk).update(code="OLD CODE")

    with pytest.raises(ValidationError) as error:
        update_bed(bed_id=bed.pk, data={"code": "NEW CODE"})
    assert "code" in error.value.detail

    updated = update_bed(
        bed_id=bed.pk,
        data={"ward": "Sala actualizada"},
    )
    assert updated.ward == "Sala actualizada"
    assert updated.code == "OLD CODE"
    assert Bed.objects.get(pk=bed.pk).code == "OLD CODE"


@pytest.mark.django_db
def test_update_bed_service_accepts_normalized_valid_code(bed_factory):
    bed = bed_factory()

    updated = update_bed(
        bed_id=bed.pk,
        data={"code": "  uci-new-01  "},
    )

    assert updated.code == "UCI-NEW-01"
    assert Bed.objects.get(pk=bed.pk).code == "UCI-NEW-01"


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
