from datetime import timedelta
from threading import Barrier

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from apps.accounts.choices import UserRole
from apps.clinical.choices import MedicationRoute
from apps.clinical.services import (
    create_medication_order,
    suspend_medication_order,
)
from apps.nursing.choices import MedicationAdministrationStatus
from apps.nursing.models import MedicationAdministration, VitalSigns
from apps.nursing.services import record_medication_administration
from apps.waitlist.choices import DischargeReason
from apps.waitlist.services import discharge_entry


def valid_vital_payload(entry_id, **overrides):
    return {
        "entry_id": entry_id,
        "systolic": 120,
        "diastolic": 80,
        "heart_rate": 75,
        "respiratory_rate": 16,
        "oxygen_saturation": 98,
        "temperature_c": "36.5",
        **overrides,
    }


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_vital_creation_role_matrix_uses_role_not_staff_flags(
    api_client,
    nursing_user_factory,
    nursing_admin,
    active_inpatient_factory,
    role,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-vital-role-{role}",
    )
    actor = nursing_user_factory(
        role,
        username=f"nursing-vital-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("nursing-vitals"),
        valid_vital_payload(
            entry.pk,
            recorded_at="2000-01-01T00:00:00Z",
            recorded_by=nursing_admin.pk,
        ),
        format="json",
    )

    expected = (
        status.HTTP_201_CREATED
        if role == UserRole.ENFERMERIA
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected
    assert VitalSigns.objects.filter(entry=entry).count() == (
        1 if role == UserRole.ENFERMERIA else 0
    )
    if role == UserRole.ENFERMERIA:
        assert response.data["recorded_by"] == actor.pk
        assert response.data["recorded_at"]
        assert response.data["recorded_at"].startswith("2000-") is False


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_nursing_read_role_matrix_uses_role_not_staff_flags(
    api_client,
    nursing_user_factory,
    nursing_admin,
    active_inpatient_factory,
    role,
):
    _, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-read-role-{role}",
    )
    actor = nursing_user_factory(
        role,
        username=f"nursing-read-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    bed_response = api_client.get(reverse("nursing-bed", args=(bed.pk,)))
    checklist_response = api_client.get(reverse("nursing-medication-checklist"))

    expected = (
        status.HTTP_200_OK
        if role in (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        )
        else status.HTTP_403_FORBIDDEN
    )
    assert bed_response.status_code == expected
    assert checklist_response.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_administration_creation_role_matrix_uses_role_not_staff_flags(
    api_client,
    nursing_user_factory,
    nursing_admin,
    active_inpatient_factory,
    role,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-administration-role-{role}",
    )
    now = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug=f"Medicamento prueba {role}",
        dose="10 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=now - timedelta(minutes=5),
    )
    actor = nursing_user_factory(
        role,
        username=f"nursing-administration-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("nursing-administrations"),
        {
            "medication_order_id": order.pk,
            "scheduled_for": order.start_at.isoformat(),
            "status": MedicationAdministrationStatus.ADMINISTRADA,
        },
        format="json",
    )

    expected = (
        status.HTTP_201_CREATED
        if role == UserRole.ENFERMERIA
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected
    assert MedicationAdministration.objects.filter(
        medication_order=order
    ).count() == (1 if role == UserRole.ENFERMERIA else 0)


@pytest.mark.django_db
def test_nursing_bed_returns_latest_vital_signs_and_patient_serializer(
    api_client,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-bed-profile",
    )
    first = VitalSigns.objects.create(
        entry=entry,
        systolic=115,
        diastolic=75,
        heart_rate=70,
        respiratory_rate=15,
        oxygen_saturation=97,
        temperature_c="36.4",
        recorded_at=timezone.now() - timedelta(minutes=10),
        recorded_by=nurse_user,
    )
    latest = VitalSigns.objects.create(
        entry=entry,
        systolic=120,
        diastolic=80,
        heart_rate=80,
        respiratory_rate=18,
        oxygen_saturation=96,
        temperature_c="37.0",
        recorded_at=timezone.now(),
        recorded_by=nurse_user,
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.get(reverse("nursing-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["patient"]["document_number"].endswith(
        entry.document_number[-3:]
    )
    assert "assigned_by" not in response.data["patient"]
    assert response.data["bed"]["code"] == bed.code
    assert response.data["latest_vital_signs"]["id"] == latest.pk
    assert [row["id"] for row in response.data["vital_signs"]] == [
        latest.pk,
        first.pk,
    ]


@pytest.mark.django_db
def test_suspended_order_administrations_remain_visible_in_bed_history(
    api_client,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-suspended-bed-history",
    )
    scheduled = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco retenido ficticio",
        dose="5 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=scheduled,
    )
    administration = record_medication_administration(
        actor=nurse_user,
        medication_order_id=order.pk,
        scheduled_for=scheduled,
        status=MedicationAdministrationStatus.ADMINISTRADA,
        now=scheduled,
    )
    suspend_medication_order(
        order_id=order.pk,
        actor=nursing_admin,
        reason="Suspensión ficticia.",
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.get(reverse("nursing-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert [
        row["id"] for row in response.data["medication_administrations"]
    ] == [administration.pk]


@pytest.mark.django_db
def test_nursing_bed_returns_404_without_active_patient(
    api_client,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    _, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-bed-inactive",
    )
    bed.status = "en_limpieza"
    bed.save(update_fields=("status", "updated_at"))
    api_client.force_authenticate(nurse_user)

    response = api_client.get(reverse("nursing-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_egressed_patient_is_excluded_from_nursing_bed_and_checklist(
    api_client,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-egressed-patient",
    )
    scheduled = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco ficticio egresado",
        dose="2 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=scheduled,
    )
    discharge_entry(
        entry_id=entry.pk,
        actor=nursing_admin,
        reason=DischargeReason.TRASLADO,
    )
    api_client.force_authenticate(nurse_user)

    bed_response = api_client.get(reverse("nursing-bed", args=(bed.pk,)))
    checklist_response = api_client.get(
        reverse("nursing-medication-checklist")
    )

    assert bed_response.status_code == status.HTTP_404_NOT_FOUND
    assert checklist_response.status_code == status.HTTP_200_OK
    dose_rows = (
        checklist_response.data["current_doses"]
        + checklist_response.data["overdue_doses"]
    )
    assert all(row["medication_order_id"] != order.pk for row in dose_rows)


@pytest.mark.django_db
def test_recording_vitals_and_administration_rejects_patient_who_is_no_longer_active(
    api_client,
    nurse_user,
    nursing_admin,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-api-inactive-patient",
    )
    scheduled = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco paciente inactivo",
        dose="2 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=scheduled,
    )
    bed.status = "en_limpieza"
    bed.save(update_fields=("status", "updated_at"))
    api_client.force_authenticate(nurse_user)

    vital_response = api_client.post(
        reverse("nursing-vitals"),
        valid_vital_payload(entry.pk),
        format="json",
    )
    administration_response = api_client.post(
        reverse("nursing-administrations"),
        {
            "medication_order_id": order.pk,
            "scheduled_for": scheduled.isoformat(),
            "status": MedicationAdministrationStatus.ADMINISTRADA,
        },
        format="json",
    )

    assert vital_response.status_code == status.HTTP_400_BAD_REQUEST
    assert administration_response.status_code == status.HTTP_400_BAD_REQUEST
    assert not VitalSigns.objects.filter(entry=entry).exists()
    assert not MedicationAdministration.objects.filter(
        medication_order=order
    ).exists()


@pytest.mark.django_db
def test_vital_endpoint_rejects_invalid_values_without_saving(
    api_client,
    nurse_user,
    nursing_admin,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-vital-invalid",
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.post(
        reverse("nursing-vitals"),
        valid_vital_payload(entry.pk, diastolic=120),
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "diastolic" in response.data
    assert not VitalSigns.objects.filter(entry=entry).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("temperature", "expected_status"),
    (
        ("36.5", status.HTTP_201_CREATED),
        (36.5, status.HTTP_201_CREATED),
        ("not-a-number", status.HTTP_400_BAD_REQUEST),
        ("29.9", status.HTTP_400_BAD_REQUEST),
        ("43.1", status.HTTP_400_BAD_REQUEST),
    ),
)
def test_vital_endpoint_handles_text_numeric_and_invalid_temperature(
    api_client,
    nurse_user,
    nursing_admin,
    active_inpatient_factory,
    temperature,
    expected_status,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-temperature-{temperature}",
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.post(
        reverse("nursing-vitals"),
        valid_vital_payload(entry.pk, temperature_c=temperature),
        format="json",
    )

    assert response.status_code == expected_status
    assert VitalSigns.objects.filter(entry=entry).count() == (
        1 if expected_status == status.HTTP_201_CREATED else 0
    )


@pytest.mark.django_db
def test_checklist_response_omits_personal_document_and_reason(
    api_client,
    nursing_admin,
    nurse_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-checklist-private",
    )
    now = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco ficticio",
        dose="250 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=12,
        start_at=now,
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.get(reverse("nursing-medication-checklist"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["shift_start"].endswith("+00:00")
    assert response.data["shift_end"].endswith("+00:00")
    assert any(
        dose["medication_order_id"] == order.pk
        and dose["full_name"] == entry.full_name
        and dose["bed_id"] == bed.pk
        and dose["bed_code"] == bed.code
        for dose in response.data["current_doses"]
    )
    serialized = str(response.data)
    assert entry.document_number not in serialized
    assert entry.reason not in serialized


@pytest.mark.django_db
def test_administration_api_rejects_duplicate_and_invalid_scheduled_time(
    api_client,
    nurse_user,
    nursing_admin,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-administration-duplicate-api",
    )
    now = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco duplicado ficticio",
        dose="1 tableta",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=now,
    )
    api_client.force_authenticate(nurse_user)
    payload = {
        "medication_order_id": order.pk,
        "scheduled_for": order.start_at.isoformat(),
        "status": MedicationAdministrationStatus.ADMINISTRADA,
    }

    first = api_client.post(
        reverse("nursing-administrations"),
        payload,
        format="json",
    )
    duplicate = api_client.post(
        reverse("nursing-administrations"),
        payload,
        format="json",
    )
    invalid_time = api_client.post(
        reverse("nursing-administrations"),
        {
            **payload,
            "scheduled_for": (
                order.start_at + timedelta(minutes=1)
            ).isoformat(),
        },
        format="json",
    )

    assert first.status_code == status.HTTP_201_CREATED
    assert duplicate.status_code == status.HTTP_400_BAD_REQUEST
    assert invalid_time.status_code == status.HTTP_400_BAD_REQUEST
    assert MedicationAdministration.objects.filter(
        medication_order=order
    ).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("omit_reason", ("", "   ", "\t", "\n"))
def test_administration_api_rejects_blank_omission_reason(
    api_client,
    nurse_user,
    nursing_admin,
    active_inpatient_factory,
    omit_reason,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix=f"nursing-api-blank-omit-{repr(omit_reason)}",
    )
    scheduled = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco omisión sin motivo",
        dose="5 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=scheduled,
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.post(
        reverse("nursing-administrations"),
        {
            "medication_order_id": order.pk,
            "scheduled_for": scheduled.isoformat(),
            "status": MedicationAdministrationStatus.OMITIDA,
            "omit_reason": omit_reason,
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not MedicationAdministration.objects.filter(
        medication_order=order
    ).exists()


@pytest.mark.django_db
def test_administration_api_rejects_naive_scheduled_for(
    api_client,
    nurse_user,
    nursing_admin,
    active_inpatient_factory,
):
    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-api-naive-schedule",
    )
    scheduled = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco fecha ingenua",
        dose="5 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=scheduled,
    )
    api_client.force_authenticate(nurse_user)

    response = api_client.post(
        reverse("nursing-administrations"),
        {
            "medication_order_id": order.pk,
            "scheduled_for": scheduled.replace(tzinfo=None).isoformat(),
            "status": MedicationAdministrationStatus.ADMINISTRADA,
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not MedicationAdministration.objects.filter(
        medication_order=order
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("endpoint", ("nursing-vitals", "nursing-administrations"))
@pytest.mark.parametrize("method", ("put", "patch", "delete"))
def test_nursing_records_have_no_update_or_delete_api(
    api_client,
    nurse_user,
    endpoint,
    method,
):
    api_client.force_authenticate(nurse_user)

    response = getattr(api_client, method)(
        reverse(endpoint),
        {},
        format="json",
    )

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db(transaction=True)
def test_simultaneous_duplicate_administration_requests_return_400_without_partial_data(
    nursing_user_factory,
    nursing_admin,
    active_inpatient_factory,
):
    from concurrent.futures import ThreadPoolExecutor

    from django.db import close_old_connections
    from rest_framework.test import APIClient

    entry, _ = active_inpatient_factory(
        actor=nursing_admin,
        suffix="nursing-api-dose-race",
    )
    nurse = nursing_user_factory(
        UserRole.ENFERMERIA,
        username="nursing-api-dose-race-nurse",
    )
    scheduled = timezone.now().replace(microsecond=0)
    order = create_medication_order(
        actor=nursing_admin,
        entry_id=entry.pk,
        drug="Fármaco API concurrente",
        dose="10 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=scheduled,
    )
    barrier = Barrier(2)
    payload = {
        "medication_order_id": order.pk,
        "scheduled_for": scheduled.isoformat(),
        "status": MedicationAdministrationStatus.ADMINISTRADA,
    }

    def submit():
        close_old_connections()
        try:
            client = APIClient()
            client.force_authenticate(nurse)
            barrier.wait(timeout=10)
            response = client.post(
                reverse("nursing-administrations"),
                payload,
                format="json",
            )
            return response.status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _: submit(), range(2)))

    assert sorted(responses) == [
        status.HTTP_201_CREATED,
        status.HTTP_400_BAD_REQUEST,
    ]
    assert MedicationAdministration.objects.filter(
        medication_order=order,
        scheduled_for=scheduled,
    ).count() == 1
