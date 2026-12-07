import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DataError, IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError

from apps.accounts.choices import UserRole
from apps.beds.services import change_bed_status
from apps.clinical.choices import MedicationOrderStatus, MedicationRoute
from apps.clinical.models import MedicationOrder, MedicationOrderLog
from apps.clinical.services import (
    create_medication_order,
    suspend_medication_order,
)
from apps.lab.choices import LabExam, LabPriority
from apps.lab.services import create_lab_request, record_lab_result, take_lab_sample
from apps.waitlist.choices import DischargeReason, WaitlistStatus
from apps.waitlist.services import assign_entry, discharge_entry


def order_payload(entry_id, **overrides):
    return {
        "entry_id": entry_id,
        "drug": "  Paracetamol  ",
        "dose": "500 mg",
        "route": " ORAL ",
        "frequency_hours": 8,
        "start_at": timezone.now().isoformat(),
        **overrides,
    }


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_order_create_role_matrix_uses_role_not_staff_flags(
    api_client, user_factory, active_inpatient_factory, role
):
    actor = user_factory(
        role,
        username=f"clinical-create-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry, _ = active_inpatient_factory(
        actor=actor if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO) else None,
        suffix=f"create-{role}",
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )

    expected = (
        status.HTTP_201_CREATED
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO)
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
def test_order_create_normalizes_drug_and_route_and_rejects_duplicate(
    api_client, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="normalization")
    api_client.force_authenticate(admin_user)

    first = api_client.post(
        reverse("clinical-order-list"),
        order_payload(
            entry.pk,
            drug="  PARA   CETAMOL  ",
            route=" O R A L ",
        ),
        format="json",
    )
    duplicate = api_client.post(
        reverse("clinical-order-list"),
        order_payload(
            entry.pk,
            drug="para cetamol",
            route="oral",
        ),
        format="json",
    )

    assert first.status_code == status.HTTP_201_CREATED
    assert first.data["drug"] == "PARA CETAMOL"
    assert first.data["route"] == MedicationRoute.ORAL
    assert duplicate.status_code == status.HTTP_400_BAD_REQUEST
    assert "drug" in duplicate.data
    order = MedicationOrder.objects.get(pk=first.data["id"])
    assert order.drug_key == "para cetamol"
    assert order.route == MedicationRoute.ORAL
    assert order.events.get().event_type == "creada"


@pytest.mark.django_db
def test_suspended_order_releases_unique_active_drug_route(
    api_client, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="reactivate")
    api_client.force_authenticate(admin_user)
    first = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    suspended = api_client.post(
        reverse("clinical-order-suspend", args=(first.data["id"],)),
        {"reason": "  Suspensión ficticia  "},
        format="json",
    )
    second = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk, drug="paracetamol"),
        format="json",
    )

    assert suspended.status_code == status.HTTP_200_OK
    assert suspended.data["suspend_reason"] == "Suspensión ficticia"
    assert second.status_code == status.HTTP_201_CREATED
    assert MedicationOrderLog.objects.filter(order_id=first.data["id"]).count() == 2
    assert MedicationOrder.objects.filter(
        entry=entry,
        status=MedicationOrderStatus.ACTIVA,
    ).count() == 1


@pytest.mark.django_db
def test_order_api_rejects_generic_update_and_delete(
    api_client, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="order-methods")
    api_client.force_authenticate(admin_user)
    created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    detail_url = reverse("clinical-order-detail", args=(created.data["id"],))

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
@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("drug", "x" * 121),
        ("dose", "x" * 101),
        ("frequency_hours", 25),
        ("frequency_hours", 0),
        ("route", "intravenous"),
    ),
)
def test_order_service_validates_fields_beyond_serializer(
    admin_user, active_inpatient_factory, field, value
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"invalid-{field}-{str(value)[:5]}",
    )
    values = {
        "drug": "Paracetamol",
        "dose": "500 mg",
        "route": MedicationRoute.ORAL,
        "frequency_hours": 8,
    }
    values[field] = value
    with pytest.raises(ValidationError) as error:
        create_medication_order(
            actor=admin_user,
            entry_id=entry.pk,
            start_at=timezone.now(),
            **values,
        )
    assert field in str(error.value)


@pytest.mark.django_db
def test_order_cannot_be_created_for_inactive_patient(
    api_client, admin_user, bed_factory, entry_factory
):
    entry = entry_factory(status=WaitlistStatus.EN_ESPERA)
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not MedicationOrder.objects.exists()


@pytest.mark.django_db
def test_order_can_be_suspended_after_patient_becomes_inactive(
    api_client, admin_user, active_inpatient_factory
):
    entry, bed = active_inpatient_factory(actor=admin_user, suffix="inactive-suspend")
    api_client.force_authenticate(admin_user)
    created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    discharge_entry(
        entry_id=entry.pk,
        actor=admin_user,
        reason=DischargeReason.TRASLADO,
    )

    response = api_client.post(
        reverse("clinical-order-suspend", args=(created.data["id"],)),
        {"reason": "Suspensión posterior al traslado"},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == MedicationOrderStatus.SUSPENDIDA


@pytest.mark.django_db
def test_suspend_rejects_blank_and_overlong_reason(
    api_client, admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="suspend-reason")
    api_client.force_authenticate(admin_user)
    created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    url = reverse("clinical-order-suspend", args=(created.data["id"],))

    for reason in ("  ", "x" * 201):
        response = api_client.post(url, {"reason": reason}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_nurse_can_read_orders_but_cannot_write_or_see_nonactive_patients(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="nurse-read")
    other_entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="nurse-read-other",
    )
    nurse = user_factory(UserRole.ENFERMERIA, username="clinical-nurse-read")
    api_client.force_authenticate(admin_user)
    created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    second_created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(other_entry.pk, drug="Ibuprofeno"),
        format="json",
    )
    api_client.force_authenticate(nurse)

    listing = api_client.get(reverse("clinical-order-list"))
    create = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk, drug="Ibuprofeno"),
        format="json",
    )
    suspension = api_client.post(
        reverse("clinical-order-suspend", args=(created.data["id"],)),
        {"reason": "No autorizado"},
        format="json",
    )

    assert listing.status_code == status.HTTP_200_OK
    assert {row["id"] for row in listing.data} == {
        created.data["id"],
        second_created.data["id"],
    }
    assert create.status_code == status.HTTP_403_FORBIDDEN
    assert suspension.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_model_enforces_order_limits_and_active_partial_uniqueness(
    admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(actor=admin_user, suffix="model-constraints")
    order = create_medication_order(
        actor=admin_user,
        entry_id=entry.pk,
        drug="Paracetamol",
        dose="500 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=timezone.now(),
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            MedicationOrder.objects.create(
                entry=entry,
                drug="PARACETAMOL",
                drug_key="paracetamol",
                dose="500 mg",
                route=MedicationRoute.ORAL,
                frequency_hours=8,
                start_at=timezone.now(),
                status=MedicationOrderStatus.ACTIVA,
                created_by=admin_user,
            )

    for fields in (
        {"drug": "x" * 121},
        {"dose": "x" * 101},
        {"suspend_reason": "x" * 201},
    ):
        invalid = MedicationOrder(
            entry=entry,
            drug=fields.get("drug", "Otro fármaco"),
            drug_key="otro farmaco",
            dose=fields.get("dose", "1 mg"),
            route=MedicationRoute.TOPICA,
            frequency_hours=1,
            start_at=timezone.now(),
            status=MedicationOrderStatus.ACTIVA,
            suspend_reason=fields.get("suspend_reason", ""),
            created_by=admin_user,
        )
        with pytest.raises(DjangoValidationError):
            invalid.save()

    order.status = MedicationOrderStatus.SUSPENDIDA
    order.suspend_reason = "Pausa ficticia"
    order.save(update_fields=("status", "suspend_reason", "updated_at"))
    create_medication_order(
        actor=admin_user,
        entry_id=entry.pk,
        drug=" paracetamol ",
        dose="500 mg",
        route=" oral ",
        frequency_hours=8,
        start_at=timezone.now(),
    )


@pytest.mark.django_db
def test_order_varchar_limits_are_enforced_by_database(
    admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="clinical-varchar-db-limits",
    )
    order = create_medication_order(
        actor=admin_user,
        entry_id=entry.pk,
        drug="Fármaco ficticio",
        dose="10 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=timezone.now(),
    )

    for field, value in (
        ("drug", "x" * 121),
        ("dose", "x" * 101),
        ("suspend_reason", "x" * 201),
    ):
        with pytest.raises(DataError):
            with transaction.atomic():
                MedicationOrder.objects.filter(pk=order.pk).update(
                    **{field: value}
                )

    order.refresh_from_db()
    assert order.drug == "Fármaco ficticio"
    assert order.dose == "10 mg"
    assert order.suspend_reason == ""


@pytest.mark.django_db
def test_suspend_service_rejects_blank_and_overlong_reason(
    admin_user, active_inpatient_factory
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="clinical-suspend-service-limits",
    )
    order = create_medication_order(
        actor=admin_user,
        entry_id=entry.pk,
        drug="Ibuprofeno",
        dose="200 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=12,
        start_at=timezone.now(),
    )

    for reason in ("  ", "x" * 201):
        with pytest.raises(ValidationError):
            suspend_medication_order(
                order_id=order.pk,
                actor=admin_user,
                reason=reason,
            )

    order.refresh_from_db()
    assert order.status == MedicationOrderStatus.ACTIVA


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_order_read_role_matrix(
    api_client, admin_user, user_factory, active_inpatient_factory, role
):
    entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix=f"clinical-read-entry-{role}",
    )
    api_client.force_authenticate(admin_user)
    created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    actor = user_factory(
        role,
        username=f"clinical-read-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("clinical-order-list"))
    detail = api_client.get(
        reverse("clinical-order-detail", args=(created.data["id"],))
    )

    expected = (
        status.HTTP_200_OK
        if role
        in (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        )
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected
    assert detail.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_suspend_role_matrix_uses_role_not_staff_flags(
    api_client, user_factory, active_inpatient_factory, role
):
    admin = user_factory(
        UserRole.ADMINISTRADOR,
        username=f"clinical-suspend-owner-{role}",
    )
    entry, _ = active_inpatient_factory(
        actor=admin,
        suffix=f"suspend-role-{role}",
    )
    api_client.force_authenticate(admin)
    created = api_client.post(
        reverse("clinical-order-list"),
        order_payload(entry.pk),
        format="json",
    )
    actor = user_factory(
        role,
        username=f"clinical-suspend-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("clinical-order-suspend", args=(created.data["id"],)),
        {"reason": "Suspensión ficticia"},
        format="json",
    )

    expected = (
        status.HTTP_200_OK
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO)
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA),
)
def test_bed_patient_endpoint_reuses_waitlist_role_serializer(
    api_client, user_factory, active_inpatient_factory, role
):
    actor = user_factory(role, username=f"clinical-bed-reader-{role}")
    entry, bed = active_inpatient_factory(
        actor=actor if role == UserRole.ADMINISTRADOR else None,
        suffix=f"bed-reader-{role}",
    )
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    patient = response.data["patient"]
    assert patient["id"] == entry.pk
    if role == UserRole.ENFERMERIA:
        assert patient["document_number"].endswith(entry.document_number[-3:])
        assert set(patient["document_number"][:-3]) == {"*"}
        assert "assigned_by" not in patient
        assert "assigned_bed" not in patient
        assert "unseen_results_count" not in response.data
    else:
        assert patient["document_number"] == entry.document_number
        assert "unseen_results_count" in response.data


@pytest.mark.django_db
def test_bed_patient_endpoint_returns_404_without_active_patient(
    api_client, admin_user, bed_factory
):
    bed = bed_factory()
    api_client.force_authenticate(admin_user)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_egressed_patient_is_excluded_from_clinical_bed_profile(
    api_client,
    admin_user,
    active_inpatient_factory,
):
    entry, bed = active_inpatient_factory(
        actor=admin_user,
        suffix="clinical-egressed-patient",
    )
    discharge_entry(
        entry_id=entry.pk,
        actor=admin_user,
        reason=DischargeReason.TRASLADO,
    )
    api_client.force_authenticate(admin_user)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_active_patient_is_latest_assignment_for_an_occupied_bed(
    api_client, admin_user, user_factory, entry_factory, active_inpatient_factory
):
    first_entry, bed = active_inpatient_factory(
        actor=admin_user,
        suffix="latest-inpatient-first",
    )
    discharge_entry(
        entry_id=first_entry.pk,
        actor=admin_user,
        reason=DischargeReason.TRASLADO,
    )
    cleaner = user_factory(
        UserRole.LIMPIEZA,
        username="latest-assignment-cleaner",
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=cleaner,
        to_status="disponible",
    )
    latest_entry = entry_factory()
    assign_entry(
        entry_id=latest_entry.pk,
        bed_id=bed.pk,
        actor=admin_user,
    )
    api_client.force_authenticate(admin_user)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["patient"]["id"] == latest_entry.pk
    assert response.data["patient"]["id"] != first_entry.pk


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    (UserRole.LABORATORIO, UserRole.LIMPIEZA, UserRole.MANTENIMIENTO),
)
def test_bed_patient_endpoint_denies_unapproved_roles(
    api_client, user_factory, bed_factory, role
):
    actor = user_factory(role, username=f"clinical-bed-denied-{role}")
    bed = bed_factory()
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_bed_patient_nurse_serializer_never_contains_result_text(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, bed = active_inpatient_factory(actor=admin_user, suffix="nurse-result")
    lab_user = user_factory(UserRole.LABORATORIO, username="clinical-lab-result")
    lab_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    take_lab_sample(request_id=lab_request.pk, actor=lab_user)
    record_lab_result(
        request_id=lab_request.pk,
        actor=lab_user,
        result_text="Resultado clínico ficticio",
    )
    nurse = user_factory(UserRole.ENFERMERIA, username="clinical-result-nurse")
    api_client.force_authenticate(nurse)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["lab_requests"][0]["status"] == "completada"
    assert "result_text" not in response.data["lab_requests"][0]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    (UserRole.ADMINISTRADOR, UserRole.MEDICO),
)
def test_doctor_and_admin_can_see_results_and_new_result_count(
    api_client, user_factory, active_inpatient_factory, role
):
    admin = user_factory(role, username=f"clinical-result-{role}")
    entry, bed = active_inpatient_factory(actor=admin, suffix=f"visible-result-{role}")
    lab_user = user_factory(UserRole.LABORATORIO, username="clinical-result-lab")
    lab_request = create_lab_request(
        actor=admin,
        entry_id=entry.pk,
        exam=LabExam.GLUCOSA,
        priority=LabPriority.URGENTE,
    )
    take_lab_sample(request_id=lab_request.pk, actor=lab_user)
    record_lab_result(
        request_id=lab_request.pk,
        actor=lab_user,
        result_text=" Resultado ficticio ",
    )
    api_client.force_authenticate(admin)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["unseen_results_count"] == 1
    assert response.data["lab_requests"][0]["result_text"] == "Resultado ficticio"
    assert response.data["lab_requests"][0]["has_new_result"] is True


@pytest.mark.django_db
def test_bed_patient_profile_includes_orders_and_request_states(
    api_client, admin_user, user_factory, active_inpatient_factory
):
    entry, bed = active_inpatient_factory(
        actor=admin_user,
        suffix="clinical-profile-complete",
    )
    order = create_medication_order(
        actor=admin_user,
        entry_id=entry.pk,
        drug="Fármaco ficticio",
        dose="10 mg",
        route=MedicationRoute.ORAL,
        frequency_hours=8,
        start_at=timezone.now(),
    )
    pending = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.HEMOGRAMA,
        priority=LabPriority.RUTINA,
    )
    sampled_request = create_lab_request(
        actor=admin_user,
        entry_id=entry.pk,
        exam=LabExam.GLUCOSA,
        priority=LabPriority.URGENTE,
    )
    technician = user_factory(
        UserRole.LABORATORIO,
        username="clinical-profile-technician",
    )
    take_lab_sample(request_id=sampled_request.pk, actor=technician)
    record_lab_result(
        request_id=sampled_request.pk,
        actor=technician,
        result_text="Resultado ficticio.",
    )
    api_client.force_authenticate(admin_user)

    response = api_client.get(reverse("clinical-bed", args=(bed.pk,)))

    assert response.status_code == status.HTTP_200_OK
    assert [row["id"] for row in response.data["medication_orders"]] == [order.pk]
    assert {row["id"]: row["status"] for row in response.data["lab_requests"]} == {
        pending.pk: "pendiente",
        sampled_request.pk: "completada",
    }
    assert response.data["unseen_results_count"] == 1
