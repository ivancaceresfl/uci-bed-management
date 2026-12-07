from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import close_old_connections
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.beds.choices import BedStatus
from apps.beds.models import BedStatusLog
from apps.core import events
from apps.waitlist.choices import (
    DischargeReason,
    Severity,
    WaitlistEventType,
    WaitlistStatus,
)
from apps.waitlist.models import WaitlistEntry, WaitlistLog
from apps.waitlist.services import (
    assign_entry,
    cancel_entry,
    change_entry_severity,
    discharge_entry,
    ordered_waitlist,
    register_entry,
)


@pytest.mark.django_db
def test_registration_normalizes_document_and_records_creation(admin_user):
    entry = register_entry(
        actor=admin_user,
        data={
            "full_name": " Persona Ficticia ",
            "document_number": "  zx   123 ",
            "age": 50,
            "reason": "Motivo ficticio.",
            "severity": Severity.URGENTE,
        },
    )

    assert entry.document_number == "ZX 123"
    log = WaitlistLog.objects.get(entry=entry)
    assert log.event_type == WaitlistEventType.ALTA
    assert log.changed_by == admin_user
    assert log.created_at is not None
    assert log.detail


@pytest.mark.django_db
def test_registration_rejects_duplicate_waiting_document(admin_user):
    data = {
        "full_name": "Paciente Ficticio",
        "document_number": "DUP-1",
        "age": 30,
        "reason": "Motivo ficticio.",
        "severity": Severity.ESTABLE,
    }
    register_entry(actor=admin_user, data=data)

    with pytest.raises(ValidationError):
        register_entry(actor=admin_user, data={**data, "document_number": " dup-1 "})


@pytest.mark.django_db
def test_waitlist_order_uses_severity_then_oldest_first(entry_factory):
    old_stable = entry_factory(
        document_number="FICTICIO-11",
        severity=Severity.ESTABLE,
    )
    urgent = entry_factory(
        document_number="FICTICIO-12",
        severity=Severity.URGENTE,
    )
    newer_critical = entry_factory(
        document_number="FICTICIO-13",
        severity=Severity.CRITICO,
    )
    older_critical = entry_factory(
        document_number="FICTICIO-14",
        severity=Severity.CRITICO,
    )
    now = timezone.now()
    for entry, offset in (
        (old_stable, 10),
        (urgent, 20),
        (newer_critical, 30),
        (older_critical, 40),
    ):
        type(entry).objects.filter(pk=entry.pk).update(
            created_at=now - timedelta(minutes=offset)
        )

    ordered = list(ordered_waitlist())

    assert [entry.pk for entry in ordered] == [
        older_critical.pk,
        newer_critical.pk,
        urgent.pk,
        old_stable.pk,
    ]
    assert [entry.queue_position for entry in ordered] == [1, 2, 3, 4]


@pytest.mark.django_db
def test_severity_change_is_explicit_and_logged(admin_user, entry_factory):
    entry = entry_factory()

    updated = change_entry_severity(
        entry_id=entry.pk,
        actor=admin_user,
        severity=Severity.CRITICO,
    )

    assert updated.severity == Severity.CRITICO
    log = WaitlistLog.objects.get(entry=entry)
    assert log.event_type == WaitlistEventType.CAMBIO_GRAVEDAD
    assert log.changed_by == admin_user


@pytest.mark.django_db
@pytest.mark.parametrize(
    "operation",
    ("severity", "cancel", "assign"),
)
@pytest.mark.parametrize(
    "entry_status",
    (WaitlistStatus.ASIGNADO, WaitlistStatus.CANCELADO),
)
def test_non_waiting_entries_reject_mutations(
    admin_user, entry_factory, bed_factory, operation, entry_status
):
    entry = entry_factory(status=entry_status)
    if operation == "severity":
        call = lambda: change_entry_severity(
            entry_id=entry.pk,
            actor=admin_user,
            severity=Severity.CRITICO,
        )
    elif operation == "cancel":
        call = lambda: cancel_entry(
            entry_id=entry.pk,
            actor=admin_user,
            reason="Motivo ficticio.",
        )
    else:
        call = lambda: assign_entry(
            entry_id=entry.pk,
            actor=admin_user,
            bed_id=bed_factory().pk,
        )

    with pytest.raises(ValidationError):
        call()


@pytest.mark.django_db
def test_assignment_updates_entry_bed_and_both_histories(
    admin_user, entry_factory, bed_factory
):
    entry = entry_factory()
    bed = bed_factory()
    existing_bed_logs = BedStatusLog.objects.count()

    assigned = assign_entry(
        entry_id=entry.pk,
        bed_id=bed.pk,
        actor=admin_user,
    )

    bed.refresh_from_db()
    assert assigned.status == WaitlistStatus.ASIGNADO
    assert assigned.assigned_bed_id == bed.pk
    assert assigned.assigned_by == admin_user
    assert assigned.assigned_at is not None
    assert bed.status == BedStatus.OCUPADA
    assert BedStatusLog.objects.count() == existing_bed_logs + 1
    assert BedStatusLog.objects.latest("created_at").comment
    assert WaitlistLog.objects.get(
        entry=entry,
        event_type=WaitlistEventType.ASIGNACION,
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("status", "is_active"),
    (
        (BedStatus.RESERVADA, True),
        (BedStatus.OCUPADA, True),
        (BedStatus.DISPONIBLE, False),
    ),
)
def test_assignment_rejects_bed_not_active_and_available(
    admin_user, entry_factory, bed_factory, status, is_active
):
    entry = entry_factory()
    bed = bed_factory(status=status, is_active=is_active)
    original_log_count = BedStatusLog.objects.count()

    with pytest.raises(ValidationError):
        assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)

    entry.refresh_from_db()
    bed.refresh_from_db()
    assert entry.status == WaitlistStatus.EN_ESPERA
    assert bed.status == status
    assert BedStatusLog.objects.count() == original_log_count


@pytest.mark.django_db
def test_assignment_rolls_back_bed_transition_if_later_step_fails(
    admin_user, entry_factory, bed_factory, monkeypatch
):
    from apps.waitlist import services

    entry = entry_factory()
    bed = bed_factory()
    original_log_count = BedStatusLog.objects.count()
    transition = services.change_bed_status

    def transition_then_fail(**kwargs):
        transition(**kwargs)
        raise RuntimeError("Simulated failure after bed transition.")

    monkeypatch.setattr(services, "change_bed_status", transition_then_fail)

    with pytest.raises(RuntimeError):
        assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)

    entry.refresh_from_db()
    bed.refresh_from_db()
    assert entry.status == WaitlistStatus.EN_ESPERA
    assert entry.assigned_bed is None
    assert bed.status == BedStatus.DISPONIBLE
    assert BedStatusLog.objects.count() == original_log_count
    assert not WaitlistLog.objects.filter(
        entry=entry,
        event_type=WaitlistEventType.ASIGNACION,
    ).exists()


@pytest.mark.django_db
def test_second_assignment_to_same_bed_is_rejected_without_partial_changes(
    admin_user, entry_factory, bed_factory
):
    bed = bed_factory()
    first = entry_factory(document_number="FICTICIO-21")
    second = entry_factory(document_number="FICTICIO-22")

    assign_entry(entry_id=first.pk, bed_id=bed.pk, actor=admin_user)
    with pytest.raises(ValidationError):
        assign_entry(entry_id=second.pk, bed_id=bed.pk, actor=admin_user)

    second.refresh_from_db()
    bed.refresh_from_db()
    assert second.status == WaitlistStatus.EN_ESPERA
    assert second.assigned_bed is None
    assert bed.status == BedStatus.OCUPADA


@pytest.mark.django_db(transaction=True)
def test_concurrent_assignments_to_one_bed_leave_only_one_entry_assigned(
    admin_user, entry_factory, bed_factory
):
    bed = bed_factory()
    entries = (
        entry_factory(document_number="FICTICIO-RACE-1"),
        entry_factory(document_number="FICTICIO-RACE-2"),
    )
    barrier = Barrier(2)
    initial_bed_log_count = BedStatusLog.objects.count()

    def assign(entry_id):
        close_old_connections()
        try:
            actor = User.objects.get(pk=admin_user.pk)
            barrier.wait(timeout=10)
            try:
                assign_entry(entry_id=entry_id, bed_id=bed.pk, actor=actor)
                return True
            except ValidationError:
                return False
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(assign, (entry.pk for entry in entries)))

    assert sorted(results) == [False, True]
    assigned_entries = WaitlistEntry.objects.filter(
        pk__in=[entry.pk for entry in entries],
        status=WaitlistStatus.ASIGNADO,
    )
    assert len(assigned_entries) == 1
    bed.refresh_from_db()
    assert bed.status == BedStatus.OCUPADA
    assert BedStatusLog.objects.count() == initial_bed_log_count + 1
    assert WaitlistLog.objects.filter(
        entry__in=entries,
        event_type=WaitlistEventType.ASIGNACION,
    ).count() == 1


@pytest.mark.django_db
def test_cancel_requires_reason_and_keeps_entry(admin_user, entry_factory):
    entry = entry_factory()

    with pytest.raises(ValidationError):
        cancel_entry(entry_id=entry.pk, actor=admin_user, reason="  ")

    cancelled = cancel_entry(
        entry_id=entry.pk,
        actor=admin_user,
        reason="  Cancelación ficticia  ",
    )

    assert cancelled.status == WaitlistStatus.CANCELADO
    assert cancelled.cancel_reason == "Cancelación ficticia"
    assert WaitlistLog.objects.get(
        entry=entry,
        event_type=WaitlistEventType.CANCELACION,
    )


@pytest.mark.django_db
def test_discharge_preserves_assignment_and_updates_bed_and_histories(
    admin_user,
    user_factory,
    entry_factory,
    bed_factory,
):
    from apps.accounts.choices import UserRole

    nurse = user_factory(UserRole.ENFERMERIA, username="discharge-service-nurse")
    entry = entry_factory()
    bed = bed_factory()
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)
    entry.refresh_from_db()
    original_assignment = (
        entry.assigned_bed_id,
        entry.assigned_by_id,
        entry.assigned_at,
    )

    discharged = discharge_entry(
        entry_id=entry.pk,
        actor=nurse,
        reason=DischargeReason.ALTA,
    )
    bed.refresh_from_db()

    assert discharged.status == WaitlistStatus.EGRESADO
    assert discharged.discharge_reason == DischargeReason.ALTA
    assert discharged.discharged_by == nurse
    assert discharged.discharged_at is not None
    assert (
        discharged.assigned_bed_id,
        discharged.assigned_by_id,
        discharged.assigned_at,
    ) == original_assignment
    assert bed.status == BedStatus.EN_LIMPIEZA
    assert WaitlistLog.objects.filter(
        entry=entry,
        event_type=WaitlistEventType.EGRESO,
        changed_by=nurse,
    ).exists()


@pytest.mark.django_db
def test_discharge_events_are_post_commit_and_exclude_personal_data(
    admin_user,
    entry_factory,
    bed_factory,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    entry = entry_factory(
        full_name="Nombre Ficticio Reservado",
        document_number="DOC-FICTICIO-882",
        reason="Motivo de ingreso privado ficticio.",
    )
    bed = bed_factory()
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)
    dispatched = []
    monkeypatch.setattr(events, "_dispatch_event", dispatched.append)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        discharge_entry(
            entry_id=entry.pk,
            actor=admin_user,
            reason=DischargeReason.TRASLADO,
        )
        assert dispatched == []

    assert len(callbacks) == 3
    assert {event["type"] for event in dispatched} == {
        "housekeeping.task_changed",
        "bed.status_changed",
        "patient.discharged",
    }
    serialized_events = str(dispatched)
    assert "Nombre Ficticio Reservado" not in serialized_events
    assert "DOC-FICTICIO-882" not in serialized_events
    assert "Motivo de ingreso privado ficticio." not in serialized_events


@pytest.mark.django_db
def test_discharge_rejects_nonassigned_entry_and_invalid_category(
    admin_user,
    entry_factory,
):
    entry = entry_factory()

    with pytest.raises(ValidationError):
        discharge_entry(
            entry_id=entry.pk,
            actor=admin_user,
            reason=DischargeReason.ALTA,
        )
    with pytest.raises(ValidationError):
        discharge_entry(
            entry_id=entry.pk,
            actor=admin_user,
            reason="texto libre",
        )

    entry.refresh_from_db()
    assert entry.status == WaitlistStatus.EN_ESPERA
    assert not WaitlistLog.objects.filter(
        entry=entry,
        event_type=WaitlistEventType.EGRESO,
    ).exists()


@pytest.mark.django_db
def test_discharge_rolls_back_entry_bed_task_and_logs_when_transition_fails(
    admin_user,
    entry_factory,
    bed_factory,
    monkeypatch,
):
    from apps.beds import services as bed_services

    entry = entry_factory()
    bed = bed_factory()
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=admin_user)
    original_waitlist_logs = WaitlistLog.objects.count()
    original_bed_logs = BedStatusLog.objects.count()
    original_task_ids = set(
        bed.housekeeping_tasks.values_list("pk", flat=True)
    )

    def fail_task_hook(**kwargs):
        raise RuntimeError("Simulación ficticia de fallo del manejador.")

    monkeypatch.setattr(bed_services, "_bed_status_handler", fail_task_hook)
    with pytest.raises(RuntimeError):
        discharge_entry(
            entry_id=entry.pk,
            actor=admin_user,
            reason=DischargeReason.TRASLADO,
        )

    entry.refresh_from_db()
    bed.refresh_from_db()
    assert entry.status == WaitlistStatus.ASIGNADO
    assert entry.discharge_reason == ""
    assert entry.discharged_at is None
    assert bed.status == BedStatus.OCUPADA
    assert WaitlistLog.objects.count() == original_waitlist_logs
    assert BedStatusLog.objects.count() == original_bed_logs
    assert set(bed.housekeeping_tasks.values_list("pk", flat=True)) == original_task_ids


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_service_permissions_use_role_not_staff_flags(
    user_factory, entry_factory, role
):
    actor = user_factory(
        role,
        username=f"service-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry = entry_factory()

    if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
        change_entry_severity(
            entry_id=entry.pk,
            actor=actor,
            severity=Severity.CRITICO,
        )
    else:
        with pytest.raises(PermissionDenied):
            change_entry_severity(
                entry_id=entry.pk,
                actor=actor,
                severity=Severity.CRITICO,
            )
