from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import IntegrityError, close_old_connections, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.beds.choices import BedStatus
from apps.beds.services import (
    change_bed_status,
    is_active_patient_guard_registered,
    is_bed_status_handler_registered,
)
from apps.core import events
from apps.housekeeping.choices import (
    BedTaskStatus,
    BedTaskType,
    CleaningTaskReason,
)
from apps.housekeeping.models import BedTask
from apps.housekeeping.services import (
    finish_bed_task,
    start_bed_task,
    sync_bed_tasks,
)


@pytest.mark.django_db
def test_transition_guard_and_task_handler_are_registered_from_app_configs():
    assert is_active_patient_guard_registered()
    assert is_bed_status_handler_registered()


@pytest.mark.django_db
def test_manual_occupied_bed_can_enter_cleaning_without_active_patient(
    bed_factory,
    housekeeping_user_factory,
):
    from apps.beds.services import change_bed_status

    bed = bed_factory(status=BedStatus.OCUPADA)
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="housekeeping-manual-nurse",
    )

    changed = change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )

    task = BedTask.objects.get(bed=bed)
    assert changed.status == BedStatus.EN_LIMPIEZA
    assert task.task_type == BedTaskType.LIMPIEZA
    assert task.reason == CleaningTaskReason.OTRO
    assert task.requested_by == nurse


@pytest.mark.django_db
def test_beds_service_works_without_registered_task_handler(
    bed_factory,
    housekeeping_user_factory,
    monkeypatch,
):
    from apps.beds import services

    bed = bed_factory(status=BedStatus.OCUPADA)
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="housekeeping-no-handler-nurse",
    )
    monkeypatch.setattr(services, "_bed_status_handler", None)

    changed = change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )

    assert changed.status == BedStatus.EN_LIMPIEZA
    assert not BedTask.objects.filter(bed=bed).exists()


@pytest.mark.django_db
def test_sync_bed_tasks_is_idempotent_and_marks_system_requester(
    bed_factory,
):
    cleaning_bed = bed_factory(status=BedStatus.EN_LIMPIEZA)
    maintenance_bed = bed_factory(status=BedStatus.EN_MANTENIMIENTO)

    assert sync_bed_tasks() == 2
    assert sync_bed_tasks() == 0

    cleaning_task = BedTask.objects.get(bed=cleaning_bed)
    maintenance_task = BedTask.objects.get(bed=maintenance_bed)
    assert cleaning_task.reason == CleaningTaskReason.OTRO
    assert maintenance_task.reason == ""
    for task in (cleaning_task, maintenance_task):
        assert task.requested_by is None
        assert task.is_system_generated is True
        assert task.status == BedTaskStatus.PENDIENTE


@pytest.mark.django_db
def test_closing_pending_task_sets_start_and_finish_to_closing_actor_and_time(
    bed_factory,
    housekeeping_user_factory,
    monkeypatch,
):
    from apps.housekeeping import services

    bed = bed_factory(status=BedStatus.OCUPADA)
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="housekeeping-pending-close-nurse",
    )
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="housekeeping-pending-close-cleaner",
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    closed_at = timezone.now().replace(microsecond=0)
    monkeypatch.setattr(services.timezone, "now", lambda: closed_at)

    change_bed_status(
        bed_id=bed.pk,
        actor=cleaner,
        to_status=BedStatus.DISPONIBLE,
    )

    task = BedTask.objects.get(bed=bed, task_type=BedTaskType.LIMPIEZA)
    assert task.status == BedTaskStatus.FINALIZADA
    assert task.started_by == cleaner
    assert task.finished_by == cleaner
    assert task.started_at == closed_at
    assert task.finished_at == closed_at


@pytest.mark.django_db
def test_cleaning_can_require_maintenance_then_finish_maintenance(
    bed_factory,
    housekeeping_user_factory,
):
    bed = bed_factory(status=BedStatus.OCUPADA)
    nurse = housekeeping_user_factory(UserRole.ENFERMERIA, username="flow-nurse")
    cleaner = housekeeping_user_factory(UserRole.LIMPIEZA, username="flow-cleaner")
    technician = housekeeping_user_factory(
        UserRole.MANTENIMIENTO,
        username="flow-technician",
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    cleaning_task = BedTask.objects.get(bed=bed, task_type=BedTaskType.LIMPIEZA)

    started_cleaning = start_bed_task(task_id=cleaning_task.pk, actor=cleaner)
    finished_cleaning = finish_bed_task(
        task_id=cleaning_task.pk,
        actor=cleaner,
        requires_maintenance=True,
    )
    bed.refresh_from_db()
    maintenance_task = BedTask.objects.get(
        bed=bed,
        task_type=BedTaskType.MANTENIMIENTO,
        status=BedTaskStatus.PENDIENTE,
    )
    start_bed_task(task_id=maintenance_task.pk, actor=technician)
    finished_maintenance = finish_bed_task(
        task_id=maintenance_task.pk,
        actor=technician,
    )
    bed.refresh_from_db()

    assert started_cleaning.status == BedTaskStatus.EN_PROCESO
    assert finished_cleaning.status == BedTaskStatus.FINALIZADA
    assert maintenance_task.requested_by == cleaner
    assert maintenance_task.reason == ""
    assert finished_maintenance.status == BedTaskStatus.FINALIZADA
    assert bed.status == BedStatus.DISPONIBLE


@pytest.mark.django_db
def test_task_actions_validate_role_state_and_comment_limit(
    bed_factory,
    housekeeping_user_factory,
):
    bed = bed_factory()
    nurse = housekeeping_user_factory(UserRole.ENFERMERIA, username="task-rule-nurse")
    cleaner = housekeeping_user_factory(UserRole.LIMPIEZA, username="task-rule-cleaner")
    technician = housekeeping_user_factory(
        UserRole.MANTENIMIENTO,
        username="task-rule-tech",
    )
    with pytest.raises(ValidationError):
        change_bed_status(
            bed_id=bed.pk,
            actor=technician,
            to_status=BedStatus.EN_MANTENIMIENTO,
            comment="x" * 201,
        )
    assert bed.status == BedStatus.DISPONIBLE

    change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_MANTENIMIENTO,
        comment="  Nota ficticia  ",
    )
    task = BedTask.objects.get(bed=bed)
    assert task.reason == "Nota ficticia"
    with pytest.raises(PermissionDenied):
        start_bed_task(task_id=task.pk, actor=cleaner)
    started = start_bed_task(task_id=task.pk, actor=technician)
    assert started.status == BedTaskStatus.EN_PROCESO
    with pytest.raises(ValidationError):
        start_bed_task(task_id=task.pk, actor=technician)


@pytest.mark.django_db
def test_bed_task_database_checks_enforce_state_and_requester_source(
    bed_factory,
    housekeeping_user_factory,
):
    bed = bed_factory(status=BedStatus.EN_LIMPIEZA)
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="task-check-cleaner",
    )
    timestamp = timezone.now()
    valid_task = BedTask.objects.create(
        bed=bed,
        task_type=BedTaskType.LIMPIEZA,
        reason=CleaningTaskReason.EGRESO,
        requested_by=cleaner,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BedTask.objects.filter(pk=valid_task.pk).update(
                status=BedTaskStatus.EN_PROCESO,
            )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BedTask.objects.bulk_create(
                [
                    BedTask(
                        bed=bed,
                        task_type=BedTaskType.MANTENIMIENTO,
                        status=BedTaskStatus.EN_PROCESO,
                        reason="",
                        requested_by=cleaner,
                        started_by=cleaner,
                        started_at=None,
                    )
                ]
            )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BedTask.objects.create(
                bed=bed,
                task_type=BedTaskType.MANTENIMIENTO,
                requested_by=None,
                is_system_generated=False,
            )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BedTask.objects.bulk_create(
                [
                    BedTask(
                        bed=bed,
                        task_type=BedTaskType.LIMPIEZA,
                        reason="mantenimiento",
                        requested_by=cleaner,
                    )
                ]
            )


@pytest.mark.django_db
def test_only_one_open_task_per_bed_and_type_is_enforced_by_database(
    bed_factory,
    housekeeping_user_factory,
):
    bed = bed_factory(status=BedStatus.OCUPADA)
    requester = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="unique-task-requester",
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=requester,
        to_status=BedStatus.EN_LIMPIEZA,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BedTask.objects.create(
                bed=bed,
                task_type=BedTaskType.LIMPIEZA,
                reason=CleaningTaskReason.OTRO,
                requested_by=requester,
            )


@pytest.mark.django_db
def test_bed_task_database_check_rejects_finish_before_start(
    bed_factory,
    housekeeping_user_factory,
):
    bed = bed_factory(status=BedStatus.EN_LIMPIEZA)
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="task-time-order-cleaner",
    )
    started_at = timezone.now()
    task = BedTask.objects.create(
        bed=bed,
        task_type=BedTaskType.LIMPIEZA,
        status=BedTaskStatus.FINALIZADA,
        reason=CleaningTaskReason.EGRESO,
        requested_by=cleaner,
        started_by=cleaner,
        started_at=started_at,
        finished_by=cleaner,
        finished_at=started_at,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            BedTask.objects.filter(pk=task.pk).update(
                finished_at=started_at - timedelta(seconds=1),
            )


@pytest.mark.django_db
def test_events_are_dispatched_from_captured_on_commit_callbacks(
    bed_factory,
    housekeeping_user_factory,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    dispatched = []
    monkeypatch.setattr(events, "_dispatch_event", dispatched.append)
    bed = bed_factory()
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="event-transition-nurse",
    )

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        change_bed_status(
            bed_id=bed.pk,
            actor=nurse,
            to_status=BedStatus.EN_MANTENIMIENTO,
            comment="Falla ficticia",
        )
        assert dispatched == []

    assert len(callbacks) == 2
    assert [event["type"] for event in dispatched] == [
        "housekeeping.task_changed",
        "bed.status_changed",
    ]
    assert all("full_name" not in event["payload"] for event in dispatched)


@pytest.mark.django_db(transaction=True)
def test_events_are_not_dispatched_when_bed_transition_rolls_back(
    bed_factory,
    housekeeping_user_factory,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    dispatched = []
    monkeypatch.setattr(events, "_dispatch_event", dispatched.append)
    bed = bed_factory()
    original_bed_logs = bed.status_logs.count()
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="event-rollback-nurse",
    )

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                change_bed_status(
                    bed_id=bed.pk,
                    actor=nurse,
                    to_status=BedStatus.EN_MANTENIMIENTO,
                    comment="Falla ficticia",
                )
                raise RuntimeError("Rollback de prueba.")

    assert dispatched == []
    assert callbacks == []
    bed.refresh_from_db()
    assert bed.status == BedStatus.DISPONIBLE
    assert not BedTask.objects.filter(bed=bed).exists()
    assert bed.status_logs.count() == original_bed_logs


@pytest.mark.django_db(transaction=True)
def test_concurrent_task_start_and_bed_transition_follow_bed_then_task_lock_order(
    bed_factory,
    housekeeping_user_factory,
):
    bed = bed_factory(status=BedStatus.OCUPADA)
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="cross-lock-nurse",
    )
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="cross-lock-cleaner",
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    task_id = BedTask.objects.get(bed=bed).pk
    barrier = Barrier(2)

    def start_task():
        close_old_connections()
        try:
            actor = User.objects.get(pk=cleaner.pk)
            barrier.wait(timeout=10)
            try:
                start_bed_task(task_id=task_id, actor=actor)
                return "started"
            except ValidationError:
                return "already_closed"
        finally:
            close_old_connections()

    def close_bed():
        close_old_connections()
        try:
            actor = User.objects.get(pk=cleaner.pk)
            barrier.wait(timeout=10)
            change_bed_status(
                bed_id=bed.pk,
                actor=actor,
                to_status=BedStatus.DISPONIBLE,
            )
            return "closed"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda action: action(), (start_task, close_bed)))

    assert "closed" in results
    task = BedTask.objects.get(pk=task_id)
    bed.refresh_from_db()
    assert task.status == BedTaskStatus.FINALIZADA
    assert task.started_by == cleaner
    assert task.finished_by == cleaner
    assert bed.status == BedStatus.DISPONIBLE
