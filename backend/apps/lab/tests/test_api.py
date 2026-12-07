from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DataError, IntegrityError, close_old_connections, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.lab.choices import LabExam, LabPriority, LabRequestStatus
from apps.lab.models import LabRequest, LabRequestLog
from apps.lab.services import (
    cancel_lab_request,
    create_lab_request,
    mark_lab_result_seen,
    record_lab_result,
    take_lab_sample,
)
from apps.waitlist.choices import DischargeReason
from apps.waitlist.services import discharge_entry


def request_payload(entry_id, **overrides):
    return {
        "entry_id": entry_id,
        "exam": LabExam.HEMOGRAMA,
        "priority": LabPriority.RUTINA,
        "notes": "Notas ficticias.",
        **overrides,
    }


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_request_create_role_matrix_uses_role_not_staff_flags(
    api_client, user_factory, active_inpatient_factory, role
):
    actor = user_factory(
        role,
        username=f"lab-create-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry, _ = active_inpatient_factory(
        actor=actor if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO) else None,
        suffix=f"lab-create-{role}",
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("lab-request-list"),
        request_payload(entry.pk),
        format="json",
    )

    expected = (
        status.HTTP_201_CREATED
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO)
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
def test_request_create_rejects_inactive_patient_and_overlong_notes(
    api_client, user_factory, active_inpatient_factory
):
    doctor = user_factory(UserRole.MEDICO, username="lab-inactive-doctor")
    entry, bed = active_inpatient_factory(actor=doctor, suffix="lab-inactive")
    api_client.force_authenticate(doctor)
    long_notes = api_client.post(
        reverse("lab-request-list"),
        request_payload(entry.pk, notes="x" * 201),
        format="json",
    )
    discharge_entry(
        entry_id=entry.pk,
        actor=doctor,
        reason=DischargeReason.TRASLADO,
    )

    inactive = api_client.post(
        reverse("lab-request-list"),
        request_payload(entry.pk),
        format="json",
    )

    assert inactive.status_code == status.HTTP_400_BAD_REQUEST
    assert long_notes.status_code == status.HTTP_400_BAD_REQUEST
    assert not LabRequest.objects.exists()


@pytest.mark.django_db
def test_service_and_model_enforce_laboratory_text_limits(
    admin_user, user_factory, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="lab-model-limits",
    )
    with pytest.raises(ValidationError):
        create_lab_request(
            actor=admin_user,
            entry_id=entry.pk,
            exam=LabExam.HEMOGRAMA,
            priority=LabPriority.RUTINA,
            notes="x" * 201,
        )

    technician = user_factory(
        UserRole.LABORATORIO,
        username="lab-limits-technician",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    with pytest.raises(ValidationError):
        record_lab_result(
            request_id=lab_request.pk,
            actor=technician,
            result_text="x" * 2001,
        )

    for fields in (
        {
            "status": LabRequestStatus.PENDIENTE,
            "notes": "x" * 201,
        },
        {
            "status": LabRequestStatus.COMPLETADA,
            "result_text": "x" * 2001,
        },
        {
            "status": LabRequestStatus.CANCELADA,
            "cancel_reason": "x" * 201,
        },
    ):
        invalid = LabRequest(
            entry=entry,
            exam=LabExam.GLUCOSA,
            priority=LabPriority.RUTINA,
            requested_by=admin_user,
            **fields,
        )
        with pytest.raises(DjangoValidationError):
            invalid.save()


@pytest.mark.django_db
def test_result_text_length_is_enforced_by_database_constraint(
    admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="lab-result-db-check",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            LabRequest.objects.filter(pk=lab_request.pk).update(
                result_text="x" * 2001
            )

    lab_request.refresh_from_db()
    assert lab_request.result_text == ""


@pytest.mark.django_db
def test_varchar_limits_are_enforced_by_database(
    admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="lab-varchar-db-limits",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )

    for field, value in (
        ("notes", "x" * 201),
        ("cancel_reason", "x" * 201),
    ):
        with pytest.raises(DataError):
            with transaction.atomic():
                LabRequest.objects.filter(pk=lab_request.pk).update(
                    **{field: value}
                )

    lab_request.refresh_from_db()
    assert lab_request.notes == ""
    assert lab_request.cancel_reason == ""


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_lab_tray_is_laboratory_only(api_client, user_factory, role):
    actor = user_factory(role, username=f"lab-tray-role-{role}")
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("lab-tray"))

    if role == UserRole.LABORATORIO:
        assert response.status_code == status.HTTP_200_OK
    else:
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "expected_status"),
    tuple(
        (role, status.HTTP_200_OK)
        if role
        in (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        )
        else (role, status.HTTP_403_FORBIDDEN)
        for role in UserRole
    ),
)
def test_request_read_role_matrix_uses_role_not_staff_flags(
    api_client,
    admin_user,
    user_factory,
    active_inpatient_factory,
    role,
    expected_status,
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"lab-read-role-entry-{role}",
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username=f"lab-read-role-tech-{role}",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    record_lab_result(
        request_id=lab_request.pk,
        actor=technician,
        result_text="Resultado ficticio para matriz.",
    )
    actor = user_factory(
        role,
        username=f"lab-read-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("lab-request-list"))
    detail = api_client.get(
        reverse("lab-request-detail", args=(lab_request.pk,))
    )

    assert response.status_code == expected_status
    assert detail.status_code == expected_status
    if role in (
        UserRole.ADMINISTRADOR,
        UserRole.MEDICO,
    ):
        assert response.data[0]["result_text"] == "Resultado ficticio para matriz."
        assert detail.data["result_text"] == "Resultado ficticio para matriz."
    elif role == UserRole.ENFERMERIA:
        assert "result_text" not in response.data[0]
        assert "result_text" not in detail.data


@pytest.mark.django_db
def test_laboratory_cannot_read_result_text_from_tray_list_or_detail(
    api_client, user_factory, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="lab-result-read-denied",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username="lab-result-read-denied-technician",
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    record_lab_result(
        request_id=lab_request.pk,
        actor=technician,
        result_text="Resultado ficticio solo para la prueba.",
    )
    api_client.force_authenticate(technician)

    tray = api_client.get(reverse("lab-tray"))
    listing = api_client.get(reverse("lab-request-list"))
    detail = api_client.get(
        reverse("lab-request-detail", args=(lab_request.pk,))
    )

    assert tray.status_code == status.HTTP_200_OK
    assert all("result_text" not in row for row in tray.data)
    assert listing.status_code == status.HTTP_403_FORBIDDEN
    assert detail.status_code == status.HTTP_403_FORBIDDEN
    assert "Resultado ficticio solo para la prueba." not in str(listing.data)
    assert "Resultado ficticio solo para la prueba." not in str(detail.data)


@pytest.mark.django_db
def test_lab_tray_has_minimized_fields_and_server_priority_order(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, bed = active_inpatient_factory(actor=admin_user, suffix="lab-tray-order")
    routine = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
        notes="Nota ficticia de rutina.",
    )
    urgent = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.GLUCOSA,
        priority=LabPriority.URGENTE,
        notes="Nota ficticia urgente.",
    )
    routine_old = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.LACTATO,
        priority=LabPriority.RUTINA,
        notes="Nota ficticia más antigua.",
    )
    inactive_entry, inactive_bed = active_inpatient_factory(
        actor=admin_user,
        suffix="lab-tray-inactive",
    )
    inactive_request = create_lab_request(
        actor=admin_user,
        entry_id=inactive_entry.pk,
        exam=LabExam.PCR,
        priority=LabPriority.URGENTE,
    )
    discharge_entry(
        entry_id=inactive_entry.pk,
        actor=admin_user,
        reason=DischargeReason.TRASLADO,
    )
    LabRequest.objects.filter(pk=routine_old.pk).update(
        created_at=timezone.now() - timedelta(minutes=5)
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username="lab-tray-technician",
    )
    api_client.force_authenticate(technician)

    response = api_client.get(reverse("lab-tray"))

    assert response.status_code == status.HTTP_200_OK
    assert [row["id"] for row in response.data] == [
        urgent.pk,
        routine_old.pk,
        routine.pk,
    ]
    assert inactive_request.pk not in [row["id"] for row in response.data]
    for row in response.data:
        assert row["full_name"] == entry.full_name
        assert row["age"] == entry.age
        assert row["bed_code"] == bed.code
        assert "document_number" not in row
        assert "reason" not in row
        assert "result_text" not in row


@pytest.mark.django_db
def test_nurse_request_list_never_includes_result_text(
    api_client, user_factory, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="nurse-lab-result")
    technician = user_factory(
        UserRole.LABORATORIO,
        username="nurse-list-lab-tech",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.GLUCOSA,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    record_lab_result(
        request_id=lab_request.pk,
        actor=technician,
        result_text="Resultado ficticio confidencial.",
    )
    nurse = user_factory(UserRole.ENFERMERIA, username="nurse-lab-read")
    api_client.force_authenticate(nurse)

    response = api_client.get(reverse("lab-request-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data[0]["status"] == LabRequestStatus.COMPLETADA
    assert "result_text" not in response.data[0]
    assert "resulted_by" not in response.data[0]
    assert "has_new_result" not in response.data[0]


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_take_sample_role_matrix_uses_role_not_superuser(
    api_client, user_factory, admin_user, active_inpatient_factory, role
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"lab-sample-role-{role}",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    actor = user_factory(
        role,
        username=f"lab-sample-role-actor-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("lab-request-take-sample", args=(lab_request.pk,)),
        {},
        format="json",
    )

    expected = (
        status.HTTP_200_OK
        if role == UserRole.LABORATORIO
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_result_role_matrix_uses_role_not_superuser(
    api_client, user_factory, admin_user, active_inpatient_factory, role
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"lab-result-role-{role}",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username=f"lab-result-setup-{role}",
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    actor = user_factory(
        role,
        username=f"lab-result-role-actor-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("lab-request-result", args=(lab_request.pk,)),
        {"result_text": "Resultado ficticio."},
        format="json",
    )

    expected = (
        status.HTTP_200_OK
        if role == UserRole.LABORATORIO
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize("action", ("take-sample", "result"))
def test_administrator_cannot_take_sample_or_record_result_even_as_superuser(
    api_client, user_factory, active_inpatient_factory, action
):
    admin = user_factory(
        UserRole.ADMINISTRADOR,
        username=f"lab-admin-forbidden-{action}",
        is_staff=True,
        is_superuser=True,
    )
    entry, _ = active_inpatient_factory(actor=admin, suffix=f"admin-{action}")
    lab_request = create_lab_request(
        actor=admin,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    if action == "result":
        technician = user_factory(
            UserRole.LABORATORIO,
            username=f"lab-tech-setup-{action}",
        )
        take_lab_sample(request_id=lab_request.pk, actor=technician)
    api_client.force_authenticate(admin)

    body = {"result_text": "Resultado ficticio."} if action == "result" else {}
    response = api_client.post(
        reverse(f"lab-request-{action}", args=(lab_request.pk,)),
        body,
        format="json",
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_sampling_requires_active_patient_but_result_can_follow_patient_inactivation(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, bed = active_inpatient_factory(actor=admin_user, suffix="sample-after-inactive")
    technician = user_factory(UserRole.LABORATORIO, username="lab-sample-technician")
    sampled = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    pending = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.GLUCOSA,
        priority=LabPriority.URGENTE,
    )
    take_lab_sample(request_id=sampled.pk, actor=technician)
    discharge_entry(
        entry_id=entry.pk,
        actor=admin_user,
        reason=DischargeReason.TRASLADO,
    )
    api_client.force_authenticate(technician)

    sampling_response = api_client.post(
        reverse("lab-request-take-sample", args=(pending.pk,)),
        {},
        format="json",
    )
    result_response = api_client.post(
        reverse("lab-request-result", args=(sampled.pk,)),
        {"result_text": " Resultado cargado después del traslado "},
        format="json",
    )

    assert sampling_response.status_code == status.HTTP_400_BAD_REQUEST
    assert result_response.status_code == status.HTTP_200_OK
    assert result_response.data["result_text"] == "Resultado cargado después del traslado"


@pytest.mark.django_db
def test_lab_transitions_reject_second_attempt_and_validate_result(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="lab-transitions")
    technician = user_factory(UserRole.LABORATORIO, username="lab-transitions-tech")
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.TROPONINA,
        priority=LabPriority.URGENTE,
    )
    api_client.force_authenticate(technician)
    sample_url = reverse("lab-request-take-sample", args=(lab_request.pk,))
    result_url = reverse("lab-request-result", args=(lab_request.pk,))

    first_sample = api_client.post(sample_url, {}, format="json")
    second_sample = api_client.post(sample_url, {}, format="json")
    blank_result = api_client.post(
        result_url,
        {"result_text": "  "},
        format="json",
    )
    oversized_result = api_client.post(
        result_url,
        {"result_text": "x" * 2001},
        format="json",
    )
    valid_result = api_client.post(
        result_url,
        {"result_text": "  Resultado ficticio  "},
        format="json",
    )
    duplicate_result = api_client.post(
        result_url,
        {"result_text": "Otro resultado"},
        format="json",
    )

    assert first_sample.status_code == status.HTTP_200_OK
    assert second_sample.status_code == status.HTTP_400_BAD_REQUEST
    assert blank_result.status_code == status.HTTP_400_BAD_REQUEST
    assert oversized_result.status_code == status.HTTP_400_BAD_REQUEST
    assert valid_result.status_code == status.HTTP_200_OK
    assert valid_result.data["result_text"] == "Resultado ficticio"
    assert duplicate_result.status_code == status.HTTP_400_BAD_REQUEST
    events = list(
        LabRequestLog.objects.filter(request=lab_request).order_by("created_at", "pk")
    )
    assert len(events) == 3
    assert [event.event_type for event in events] == [
        "creada",
        "muestra_tomada",
        "resultado_cargado",
    ]
    assert all(event.changed_by == technician for event in events[1:])
    assert "result_text" not in {
        field.name for field in LabRequestLog._meta.fields
    }
    assert "notes" not in {field.name for field in LabRequestLog._meta.fields}


@pytest.mark.django_db
def test_request_api_rejects_generic_update_and_delete(
    api_client, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="lab-methods")
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    api_client.force_authenticate(admin_user)
    detail_url = reverse("lab-request-detail", args=(lab_request.pk,))

    responses = (
        api_client.put(detail_url, {}, format="json"),
        api_client.patch(detail_url, {}, format="json"),
        api_client.delete(detail_url),
    )

    assert [response.status_code for response in responses] == [
        status.HTTP_405_METHOD_NOT_ALLOWED,
        status.HTTP_405_METHOD_NOT_ALLOWED,
        status.HTTP_405_METHOD_NOT_ALLOWED,
    ]


@pytest.mark.django_db
def test_lab_cancellation_is_locked_and_reason_is_trimmed_and_limited(
    admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="lab-cancel")
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.ORINA,
        priority=LabPriority.RUTINA,
    )

    with pytest.raises(ValidationError):
        cancel_lab_request(request_id=lab_request.pk, actor=admin_user, reason="  ")
    with pytest.raises(ValidationError):
        cancel_lab_request(
            request_id=lab_request.pk,
            actor=admin_user,
            reason="x" * 201,
        )

    cancelled = cancel_lab_request(
        request_id=lab_request.pk,
        actor=admin_user,
        reason="  Cancelación ficticia  ",
    )

    assert cancelled.status == LabRequestStatus.CANCELADA
    assert cancelled.cancel_reason == "Cancelación ficticia"
    assert cancelled.events.count() == 2
    event = cancelled.events.get(event_type="cancelada")
    assert event.changed_by == admin_user
    assert event.event_type == "cancelada"
    assert not hasattr(event, "notes")
    assert not hasattr(event, "result_text")
    with pytest.raises(ValidationError):
        cancel_lab_request(
            request_id=lab_request.pk,
            actor=admin_user,
            reason="Segundo intento",
        )


@pytest.mark.django_db
def test_only_doctor_marks_results_seen_and_timestamp_is_global(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, bed = active_inpatient_factory(actor=admin_user, suffix="lab-seen")
    technician = user_factory(UserRole.LABORATORIO, username="lab-seen-technician")
    doctor = user_factory(UserRole.MEDICO, username="lab-seen-doctor")
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.PCR,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    record_lab_result(
        request_id=lab_request.pk,
        actor=technician,
        result_text="PCR ficticia negativa",
    )
    api_client.force_authenticate(admin_user)

    forbidden = api_client.post(
        reverse("lab-request-mark-seen", args=(lab_request.pk,)),
        {},
        format="json",
    )
    api_client.force_authenticate(doctor)
    seen = api_client.post(
        reverse("lab-request-mark-seen", args=(lab_request.pk,)),
        {},
        format="json",
    )
    repeated = api_client.post(
        reverse("lab-request-mark-seen", args=(lab_request.pk,)),
        {},
        format="json",
    )

    assert forbidden.status_code == status.HTTP_403_FORBIDDEN
    assert seen.status_code == status.HTTP_200_OK
    assert seen.data["result_seen_at"] is not None
    assert seen.data["has_new_result"] is False
    assert repeated.status_code == status.HTTP_400_BAD_REQUEST

    api_client.force_authenticate(admin_user)
    profile = api_client.get(reverse("clinical-bed", args=(bed.pk,)))
    assert profile.data["unseen_results_count"] == 0
    another_doctor = user_factory(
        UserRole.MEDICO,
        username="lab-seen-other-doctor",
    )
    api_client.force_authenticate(another_doctor)
    other_doctor_list = api_client.get(reverse("lab-request-list"))
    assert other_doctor_list.data[0]["has_new_result"] is False


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_cancel_api_role_matrix_uses_role_not_superuser(
    api_client, user_factory, admin_user, active_inpatient_factory, role
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"lab-cancel-api-role-{role}",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.ORINA,
        priority=LabPriority.RUTINA,
    )
    actor = user_factory(
        role,
        username=f"lab-cancel-api-actor-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("lab-request-cancel", args=(lab_request.pk,)),
        {"reason": "Cancelación ficticia"},
        format="json",
    )

    expected = (
        status.HTTP_200_OK
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO)
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_mark_seen_api_role_matrix_uses_role_not_superuser(
    api_client, user_factory, admin_user, active_inpatient_factory, role
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"lab-seen-api-role-{role}",
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username=f"lab-seen-api-tech-{role}",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.PCR,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    record_lab_result(
        request_id=lab_request.pk,
        actor=technician,
        result_text="Resultado ficticio.",
    )
    actor = user_factory(
        role,
        username=f"lab-seen-api-actor-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("lab-request-mark-seen", args=(lab_request.pk,)),
        {},
        format="json",
    )

    expected = (
        status.HTTP_200_OK
        if role == UserRole.MEDICO
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
def test_nurse_never_receives_result_text_in_detail_or_action_responses(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="nurse-result-action-privacy",
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username="nurse-result-action-tech",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=technician)
    record_lab_result(
        request_id=lab_request.pk,
        actor=technician,
        result_text="Resultado ficticio confidencial.",
    )
    nurse = user_factory(
        UserRole.ENFERMERIA,
        username="nurse-result-action-reader",
    )
    api_client.force_authenticate(nurse)

    detail = api_client.get(
        reverse("lab-request-detail", args=(lab_request.pk,))
    )
    actions = (
        (
            "lab-request-list",
            {
                "entry_id": entry.pk,
                "exam": LabExam.HEMOGRAMA,
                "priority": LabPriority.RUTINA,
            },
        ),
        ("take-sample", {}),
        ("result", {"result_text": "Otro resultado"}),
        ("cancel", {"reason": "Motivo ficticio"}),
        ("mark-seen", {}),
    )
    action_responses = [
        api_client.post(
            reverse(action)
            if action == "lab-request-list"
            else reverse(f"lab-request-{action}", args=(lab_request.pk,)),
            body,
            format="json",
        )
        for action, body in actions
    ]

    assert detail.status_code == status.HTTP_200_OK
    assert "result_text" not in detail.data
    for response in action_responses:
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "result_text" not in response.data


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_cancel_role_matrix_uses_role_not_staff_flags(
    user_factory, active_inpatient_factory, admin_user, role
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"lab-cancel-role-{role}",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.LACTATO,
        priority=LabPriority.RUTINA,
    )
    actor = user_factory(
        role,
        username=f"lab-cancel-actor-{role}",
        is_staff=True,
        is_superuser=True,
    )

    if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
        cancelled = cancel_lab_request(
            request_id=lab_request.pk,
            actor=actor,
            reason="Motivo ficticio",
        )
        assert cancelled.status == LabRequestStatus.CANCELADA
    else:
        with pytest.raises(PermissionDenied):
            cancel_lab_request(
                request_id=lab_request.pk,
                actor=actor,
                reason="Motivo ficticio",
            )


@pytest.mark.django_db(transaction=True)
def test_concurrent_sample_attempts_change_request_only_once(
    admin_user, user_factory, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="lab-sample-race")
    technician = user_factory(UserRole.LABORATORIO, username="lab-race-technician")
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOCULTIVO,
        priority=LabPriority.URGENTE,
    )
    barrier = Barrier(2)

    def sample():
        close_old_connections()
        try:
            actor = type(technician).objects.get(pk=technician.pk)
            barrier.wait(timeout=10)
            try:
                take_lab_sample(request_id=lab_request.pk, actor=actor)
                return True
            except ValidationError:
                return False
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: sample(), range(2)))

    lab_request.refresh_from_db()
    assert sorted(outcomes) == [False, True]
    assert lab_request.status == LabRequestStatus.MUESTRA_TOMADA
    assert LabRequestLog.objects.filter(
        request=lab_request,
        event_type="muestra_tomada",
    ).count() == 1


@pytest.mark.django_db
def test_sample_transition_rolls_back_if_event_creation_fails(
    admin_user, user_factory, active_inpatient_factory, monkeypatch
):
    from apps.lab import services

    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="lab-sample-rollback",
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username="lab-sample-rollback-tech",
    )
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    initial_event_count = lab_request.events.count()

    def fail_event_write(**kwargs):
        raise RuntimeError("Simulated event write failure.")

    monkeypatch.setattr(services, "_write_event", fail_event_write)

    with pytest.raises(RuntimeError, match="Simulated event write failure"):
        services.take_lab_sample(
            request_id=lab_request.pk,
            actor=technician,
        )

    lab_request.refresh_from_db()
    assert lab_request.status == LabRequestStatus.PENDIENTE
    assert lab_request.sampled_by is None
    assert lab_request.sampled_at is None
    assert lab_request.events.count() == initial_event_count
