from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone as django_timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.clinical.choices import MedicationOrderStatus, MedicationRoute
from apps.clinical.models import MedicationOrder, MedicationOrderLog
from apps.clinical.services import suspend_medication_order
from apps.nursing.choices import (
    DoseStatus,
    MedicationAdministrationStatus,
)
from apps.nursing.models import MedicationAdministration, VitalSigns
from apps.nursing.services import (
    classify_dose,
    current_shift_window,
    get_medication_checklist,
    record_medication_administration,
    record_vital_signs,
    scheduled_doses,
    utc_seconds,
)
from apps.waitlist.choices import Severity
from apps.waitlist.services import register_entry


def create_order(*, actor, entry, start_at, frequency_hours=8, status="activa"):
    order = MedicationOrder.objects.create(
        entry=entry,
        drug=f"Medicamento ficticio {MedicationOrder.objects.count()}",
        dose="10 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=frequency_hours,
        start_at=start_at,
        status=status,
        suspend_reason="Motivo ficticio." if status == "suspendida" else "",
        created_by=actor,
    )
    return order


def vital_data(**overrides):
    return {
        "systolic": 120,
        "diastolic": 80,
        "heart_rate": 75,
        "respiratory_rate": 16,
        "oxygen_saturation": 98,
        "temperature_c": Decimal("36.5"),
        **overrides,
    }


@pytest.mark.django_db
def test_vital_signs_service_requires_nurse_role_and_active_patient(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-vitals-active",
    )
    with pytest.raises(PermissionDenied):
        record_vital_signs(
            actor=nursing_admin,
            entry_id=entry.pk,
            data=vital_data(),
        )

    recorded = record_vital_signs(
        actor=nurse_user,
        entry_id=entry.pk,
        data=vital_data(),
    )
    assert recorded.recorded_at.tzinfo is not None
    assert recorded.recorded_by == nurse_user

    bed.status = "en_limpieza"
    bed.save(update_fields=("status", "updated_at"))
    with pytest.raises(ValidationError):
        record_vital_signs(
            actor=nurse_user,
            entry_id=entry.pk,
            data=vital_data(),
        )
    assert VitalSigns.objects.filter(entry=entry).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "values",
    (
        {"systolic": 49},
        {"systolic": 261},
        {"diastolic": 29},
        {"diastolic": 161},
        {"diastolic": 120, "systolic": 120},
        {"heart_rate": 19},
        {"heart_rate": 251},
        {"respiratory_rate": 3},
        {"respiratory_rate": 81},
        {"oxygen_saturation": 49},
        {"oxygen_saturation": 101},
        {"temperature_c": Decimal("29.9")},
        {"temperature_c": Decimal("43.1")},
    ),
)
def test_vital_signs_model_enforces_plausibility_ranges(values):
    vital = VitalSigns(
        entry_id=1,
        recorded_by_id=1,
        recorded_at=django_timezone.now(),
        **vital_data(**values),
    )
    with pytest.raises(DjangoValidationError):
        vital.clean()


@pytest.mark.parametrize(
    "values",
    (
        {"systolic": 50, "diastolic": 30},
        {"systolic": 260, "diastolic": 159},
        {"diastolic": 160, "systolic": 260},
        {"heart_rate": 20},
        {"heart_rate": 250},
        {"respiratory_rate": 4},
        {"respiratory_rate": 80},
        {"oxygen_saturation": 50},
        {"oxygen_saturation": 100},
        {"temperature_c": Decimal("30.0")},
        {"temperature_c": Decimal("43.0")},
    ),
)
def test_vital_signs_model_accepts_each_inclusive_boundary(values):
    vital = VitalSigns(
        entry_id=1,
        recorded_by_id=1,
        recorded_at=django_timezone.now(),
        **vital_data(**values),
    )

    vital.clean()


@pytest.mark.django_db
def test_vital_signs_database_checks_enforce_ranges_and_pressure_relation(
    nursing_admin, nurse_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-vitals-db-checks",
    )
    vital = record_vital_signs(
        actor=nurse_user,
        entry_id=entry.pk,
        data=vital_data(),
    )
    for update in (
        {"systolic": 49},
        {"systolic": 261},
        {"diastolic": 29},
        {"diastolic": 161},
        {"diastolic": 120},
        {"heart_rate": 19},
        {"heart_rate": 251},
        {"respiratory_rate": 3},
        {"respiratory_rate": 81},
        {"oxygen_saturation": 49},
        {"oxygen_saturation": 101},
        {"temperature_c": Decimal("29.9")},
        {"temperature_c": Decimal("43.1")},
    ):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                VitalSigns.objects.filter(pk=vital.pk).update(**update)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "update",
    (
        {"systolic": 50, "diastolic": 30},
        {"systolic": 260, "diastolic": 159},
        {"diastolic": 30},
        {"diastolic": 160, "systolic": 260},
        {"heart_rate": 20},
        {"heart_rate": 250},
        {"respiratory_rate": 4},
        {"respiratory_rate": 80},
        {"oxygen_saturation": 50},
        {"oxygen_saturation": 100},
        {"temperature_c": Decimal("30.0")},
        {"temperature_c": Decimal("43.0")},
    ),
)
def test_vital_signs_database_checks_accept_inclusive_boundaries(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
    update,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-vitals-db-boundary-{next(iter(update))}-{next(iter(update.values()))}",
    )
    vital = record_vital_signs(
        actor=nurse_user,
        entry_id=entry.pk,
        data=vital_data(),
    )

    VitalSigns.objects.filter(pk=vital.pk).update(**update)


@pytest.mark.django_db
def test_scheduled_doses_uses_integer_window_bounds_without_scanning_from_start(
    nursing_admin, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-dose-window",
    )
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=start,
        frequency_hours=8,
    )
    window_start = datetime(2026, 11, 27, 8, 0, 0, 900000, tzinfo=timezone.utc)
    window_end = datetime(2026, 11, 27, 16, 0, 0, tzinfo=timezone.utc)

    doses = scheduled_doses(order, window_start, window_end)

    assert doses == [
        datetime(2026, 11, 27, 8, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 27, 16, 0, tzinfo=timezone.utc),
    ]
    assert all(dose.microsecond == 0 for dose in doses)


@pytest.mark.django_db
def test_dose_status_values_cover_all_defined_states():
    scheduled = datetime(2026, 11, 27, 8, tzinfo=timezone.utc)

    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled + timedelta(minutes=30),
    ) == DoseStatus.PENDIENTE
    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled + timedelta(minutes=30, seconds=1),
    ) == DoseStatus.ATRASADA
    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled + timedelta(hours=24),
    ) == DoseStatus.ATRASADA
    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled + timedelta(hours=24, seconds=1),
    ) == DoseStatus.VENCIDA

    administered_on_time = MedicationAdministration(
        scheduled_for=scheduled,
        recorded_at=scheduled + timedelta(minutes=30),
        status=MedicationAdministrationStatus.ADMINISTRADA,
    )
    administered_late = MedicationAdministration(
        scheduled_for=scheduled,
        recorded_at=scheduled + timedelta(minutes=30, seconds=1),
        status=MedicationAdministrationStatus.ADMINISTRADA,
    )
    omitted = MedicationAdministration(
        scheduled_for=scheduled,
        recorded_at=scheduled,
        status=MedicationAdministrationStatus.OMITIDA,
    )
    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled,
        administration=administered_on_time,
    ) == DoseStatus.ADMINISTRADA_A_TIEMPO
    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled,
        administration=administered_late,
    ) == DoseStatus.ADMINISTRADA_CON_RETRASO
    assert classify_dose(
        scheduled_for=scheduled,
        now=scheduled,
        administration=omitted,
    ) == DoseStatus.OMITIDA


def test_zoneinfo_and_night_shift_crossing_midnight():
    zone = ZoneInfo("America/La_Paz")
    now = datetime(2026, 11, 27, 8, 0, tzinfo=timezone.utc)

    shift, start, end = current_shift_window(now)

    assert zone.key == "America/La_Paz"
    assert shift == "noche"
    assert start == datetime(2026, 11, 27, 2, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc)
    assert start.astimezone(zone).hour == 22
    assert end.astimezone(zone).hour == 6


def test_nursing_time_functions_reject_naive_datetimes_and_accept_aware_values():
    from types import SimpleNamespace

    naive = datetime(2026, 11, 27, 14)
    aware = datetime(2026, 11, 27, 14, tzinfo=timezone.utc)

    with pytest.raises(ValueError):
        utc_seconds(naive)
    with pytest.raises(ValueError):
        current_shift_window(naive)
    with pytest.raises(ValueError):
        classify_dose(scheduled_for=aware, now=naive)
    with pytest.raises(ValueError):
        scheduled_doses(
            SimpleNamespace(start_at=aware, frequency_hours=8),
            naive,
            aware,
        )
    with pytest.raises(ValueError):
        get_medication_checklist(now=naive)

    assert current_shift_window(aware) == (
        "manana",
        datetime(2026, 11, 27, 10, tzinfo=timezone.utc),
        datetime(2026, 11, 27, 18, tzinfo=timezone.utc),
    )


@pytest.mark.django_db
def test_current_shift_boundaries_for_day_and_evening_shifts():
    morning_shift, morning_start, morning_end = current_shift_window(
        datetime(2026, 11, 27, 14, tzinfo=timezone.utc)
    )
    evening_shift, evening_start, evening_end = current_shift_window(
        datetime(2026, 11, 27, 22, tzinfo=timezone.utc)
    )

    assert morning_shift == "manana"
    assert morning_start == datetime(2026, 11, 27, 10, tzinfo=timezone.utc)
    assert morning_end == datetime(2026, 11, 27, 18, tzinfo=timezone.utc)
    assert evening_shift == "tarde"
    assert evening_start == datetime(2026, 11, 27, 18, tzinfo=timezone.utc)
    assert evening_end == datetime(2026, 11, 28, 2, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("instant", "expected_shift", "expected_start", "expected_end"),
    (
        (
            datetime(2026, 11, 27, 10, tzinfo=timezone.utc),
            "manana",
            datetime(2026, 11, 27, 10, tzinfo=timezone.utc),
            datetime(2026, 11, 27, 18, tzinfo=timezone.utc),
        ),
        (
            datetime(2026, 11, 27, 18, tzinfo=timezone.utc),
            "tarde",
            datetime(2026, 11, 27, 18, tzinfo=timezone.utc),
            datetime(2026, 11, 28, 2, tzinfo=timezone.utc),
        ),
        (
            datetime(2026, 11, 27, 2, tzinfo=timezone.utc),
            "noche",
            datetime(2026, 11, 27, 2, tzinfo=timezone.utc),
            datetime(2026, 11, 27, 10, tzinfo=timezone.utc),
        ),
    ),
)
def test_shift_starts_at_each_local_boundary(
    instant,
    expected_shift,
    expected_start,
    expected_end,
):
    shift, start, end = current_shift_window(instant)

    assert shift == expected_shift
    assert start == expected_start
    assert end == expected_end


@pytest.mark.django_db
def test_medication_administration_validates_schedule_active_order_and_patient(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-admin-validation",
    )
    now = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=now - timedelta(hours=8),
    )

    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=now - timedelta(hours=1),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=now,
        )
    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=now - timedelta(hours=8, seconds=1),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=now,
        )
    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=order.start_at - timedelta(hours=8),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=now,
        )

    order.status = MedicationOrderStatus.SUSPENDIDA
    order.suspend_reason = "Suspensión ficticia."
    order.save(update_fields=("status", "suspend_reason", "updated_at"))
    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=now - timedelta(hours=8),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=now,
        )

    order.status = MedicationOrderStatus.ACTIVA
    order.suspend_reason = ""
    order.save(update_fields=("status", "suspend_reason", "updated_at"))
    bed.status = "en_limpieza"
    bed.save(update_fields=("status", "updated_at"))
    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=now - timedelta(hours=8),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=now,
        )
    assert not MedicationAdministration.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("now_offset", "accepted"),
    (
        (-timedelta(minutes=60), True),
        (-timedelta(minutes=60, seconds=1), False),
        (timedelta(minutes=30), True),
        (timedelta(hours=24), True),
        (timedelta(hours=24, seconds=1), False),
    ),
)
def test_medication_administration_registration_window_boundaries(
    monkeypatch,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
    now_offset,
    accepted,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-window-{accepted}-{now_offset.total_seconds()}",
    )
    scheduled = datetime(2026, 11, 27, 10, tzinfo=timezone.utc)
    now = scheduled + now_offset
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=scheduled,
    )
    monkeypatch.setattr("apps.nursing.services.timezone.now", lambda: now)

    if not accepted:
        with pytest.raises(ValidationError):
            record_medication_administration(
                actor=nurse_user,
                medication_order_id=order.pk,
                scheduled_for=scheduled,
                status=MedicationAdministrationStatus.ADMINISTRADA,
                now=now,
            )
        assert not MedicationAdministration.objects.filter(
            medication_order=order
        ).exists()
        return

    administration = record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=scheduled,
        status=MedicationAdministrationStatus.ADMINISTRADA,
        now=now,
    )

    assert administration.recorded_at == now


@pytest.mark.django_db
def test_scheduled_for_truncates_microseconds_but_rejects_unaligned_time(
    monkeypatch,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-schedule-microseconds",
    )
    scheduled = datetime(2026, 11, 27, 10, tzinfo=timezone.utc)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=scheduled,
        frequency_hours=8,
    )
    monkeypatch.setattr(
        "apps.nursing.services.timezone.now",
        lambda: scheduled,
    )

    administration = record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=scheduled.replace(microsecond=987654),
        status=MedicationAdministrationStatus.ADMINISTRADA,
        now=scheduled,
    )

    assert administration.scheduled_for == scheduled
    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=scheduled + timedelta(seconds=1, microseconds=1),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=scheduled,
        )
    assert MedicationAdministration.objects.filter(
        medication_order=order
    ).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("status", "omit_reason", "valid"),
    (
        (MedicationAdministrationStatus.ADMINISTRADA, "", True),
        (MedicationAdministrationStatus.ADMINISTRADA, "No corresponde", False),
        (MedicationAdministrationStatus.OMITIDA, "", False),
        (MedicationAdministrationStatus.OMITIDA, "Motivo ficticio", True),
        (MedicationAdministrationStatus.OMITIDA, "x" * 201, False),
    ),
)
def test_medication_administration_reason_matches_status(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
    status,
    omit_reason,
    valid,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-omit-{status}-{valid}-{len(omit_reason)}",
    )
    now = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=now - timedelta(minutes=5),
    )
    if not valid:
        with pytest.raises(ValidationError):
            record_medication_administration(
                actor=nurse_user,
                medication_order_id=order.pk,
                scheduled_for=order.start_at,
                status=status,
                omit_reason=omit_reason,
                now=now,
            )
        return

    administration = record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=order.start_at,
        status=status,
        omit_reason=omit_reason,
        now=now,
    )
    assert administration.omit_reason == omit_reason.strip()


@pytest.mark.django_db
def test_medication_administration_database_checks_reason_and_unique_dose(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-administration-db-checks",
    )
    now = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=now - timedelta(minutes=5),
    )
    administration = record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=order.start_at,
        status=MedicationAdministrationStatus.OMITIDA,
        omit_reason="Motivo ficticio.",
        now=now,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            MedicationAdministration.objects.filter(pk=administration.pk).update(
                omit_reason=""
            )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            MedicationAdministration.objects.bulk_create(
                [
                    MedicationAdministration(
                        medication_order=order,
                        scheduled_for=administration.scheduled_for + timedelta(hours=8),
                        recorded_at=now,
                        status=MedicationAdministrationStatus.ADMINISTRADA,
                        omit_reason="No corresponde",
                        recorded_by=nurse_user,
                    )
                ]
            )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            MedicationAdministration.objects.create(
                medication_order=order,
                scheduled_for=administration.scheduled_for,
                recorded_at=now,
                status=MedicationAdministrationStatus.ADMINISTRADA,
                recorded_by=nurse_user,
            )


@pytest.mark.django_db
@pytest.mark.parametrize("omit_reason", ("   ", "\t", "\n"))
def test_database_rejects_whitespace_only_omission_reasons(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
    omit_reason,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-db-blank-omit-{repr(omit_reason)}",
    )
    scheduled = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=scheduled,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            MedicationAdministration.objects.bulk_create(
                [
                    MedicationAdministration(
                        medication_order=order,
                        scheduled_for=scheduled,
                        recorded_at=scheduled,
                        status=MedicationAdministrationStatus.OMITIDA,
                        omit_reason=omit_reason,
                        recorded_by=nurse_user,
                    )
                ]
            )


@pytest.mark.django_db
def test_database_accepts_non_whitespace_omission_reason(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-db-valid-omit",
    )
    scheduled = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=scheduled,
    )
    administration = MedicationAdministration(
        medication_order=order,
        scheduled_for=scheduled,
        recorded_at=scheduled,
        status=MedicationAdministrationStatus.OMITIDA,
        omit_reason="Motivo ficticio",
        recorded_by=nurse_user,
    )

    MedicationAdministration.objects.bulk_create([administration])

    assert MedicationAdministration.objects.filter(
        medication_order=order,
        scheduled_for=scheduled,
    ).exists()


@pytest.mark.django_db
def test_checklist_uses_bounded_number_of_queries_and_hides_personal_fields(
    django_assert_num_queries,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-checklist-queries",
    )
    now = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=now,
        frequency_hours=4,
    )
    record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=now,
        status=MedicationAdministrationStatus.ADMINISTRADA,
        now=now,
    )

    with django_assert_num_queries(4):
        checklist = get_medication_checklist(now=now)

    assert checklist["shift"] == "manana"
    _, expected_start, expected_end = current_shift_window(now)
    assert checklist["shift_start"] == expected_start.isoformat()
    assert checklist["shift_end"] == expected_end.isoformat()
    row = next(
        dose
        for dose in checklist["current_doses"]
        if dose["scheduled_for"] == now.isoformat()
    )
    assert row["status"] == DoseStatus.ADMINISTRADA_A_TIEMPO
    assert row["full_name"] == entry.full_name
    assert row["bed_id"] == bed.pk
    assert row["bed_code"] == bed.code
    assert set(row) == {
        "medication_order_id",
        "full_name",
        "bed_id",
        "bed_code",
        "drug",
        "dose",
        "route",
        "scheduled_for",
        "status",
    }
    assert "document_number" not in row
    assert "reason" not in row


@pytest.mark.django_db
def test_checklist_shows_overdue_from_previous_shift_and_not_expired(
    nursing_admin,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-checklist-overdue",
    )
    now = datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=datetime(2026, 11, 26, 13, 0, tzinfo=timezone.utc),
        frequency_hours=1,
    )

    checklist = get_medication_checklist(now=now)

    overdue_times = [
        row["scheduled_for"]
        for row in checklist["overdue_doses"]
    ]
    assert "2026-11-27T06:00:00+00:00" in overdue_times
    assert "2026-11-27T10:00:00+00:00" not in overdue_times
    assert "2026-11-26T13:00:00+00:00" not in overdue_times
    assert all(row["status"] == DoseStatus.ATRASADA for row in checklist["overdue_doses"])
    assert all(
        row["bed_id"] == bed.pk and row["bed_code"] == bed.code
        for row in checklist["overdue_doses"]
    )


@pytest.mark.django_db
def test_suspended_order_only_shows_registered_doses_scheduled_before_suspension(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-suspended-checklist",
    )
    now = django_timezone.now().replace(microsecond=0)
    _, shift_start, _ = current_shift_window(now)
    scheduled_for = max(shift_start, now - timedelta(minutes=5))
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=scheduled_for,
        frequency_hours=1,
    )
    recorded = record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=scheduled_for,
        status=MedicationAdministrationStatus.ADMINISTRADA,
        now=now,
    )
    suspend_medication_order(
        order_id=order.pk,
        actor=nursing_admin,
        reason="Suspensión ficticia.",
    )

    checklist = get_medication_checklist(now=now)

    order_doses = [
        row
        for row in checklist["current_doses"]
        if row["medication_order_id"] == order.pk
    ]
    assert [row["scheduled_for"] for row in order_doses] == [
        recorded.scheduled_for.isoformat()
    ]
    assert MedicationAdministration.objects.filter(pk=recorded.pk).exists()
    with pytest.raises(ValidationError):
        record_medication_administration(
            actor=nurse_user,
            medication_order_id=order.pk,
            scheduled_for=scheduled_for + timedelta(hours=1),
            status=MedicationAdministrationStatus.ADMINISTRADA,
            now=now,
        )
    assert MedicationAdministration.objects.filter(
        medication_order=order
    ).count() == 1


@pytest.mark.django_db(transaction=True)
def test_simultaneous_duplicate_administration_returns_validation_error_without_partial_data(
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from django.db import close_old_connections

    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-dose-race",
    )
    now = django_timezone.now().replace(microsecond=0)
    order = create_order(
        actor=nursing_admin,
        entry=entry,
        start_at=now - timedelta(minutes=5),
    )
    barrier = Barrier(2)

    def record():
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            return record_medication_administration(
                actor=nurse_user,
                medication_order_id=order.pk,
                scheduled_for=order.start_at,
                status=MedicationAdministrationStatus.ADMINISTRADA,
            )
        except ValidationError:
            return "duplicate"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: record(), range(2)))

    assert sum(outcome == "duplicate" for outcome in outcomes) == 1
    assert MedicationAdministration.objects.filter(
        medication_order=order,
        scheduled_for=order.start_at,
    ).count() == 1
