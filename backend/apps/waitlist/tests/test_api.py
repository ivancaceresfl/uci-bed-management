from datetime import timedelta

import pytest
from django.urls import reverse
from rest_framework import status
from django.utils import timezone

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import BedStatusLog
from apps.waitlist.choices import Severity, WaitlistEventType, WaitlistStatus
from apps.waitlist.models import WaitlistEntry, WaitlistLog


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_list_role_matrix_and_staff_flags_do_not_grant_access(
    api_client, user_factory, role
):
    user = user_factory(
        role,
        username=f"list-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(user)

    response = api_client.get(reverse("waitlist-entry-list"))

    expected = (
        status.HTTP_200_OK
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    tuple(role for role in UserRole if role not in (UserRole.ADMINISTRADOR, UserRole.MEDICO)),
)
def test_only_admin_and_doctor_can_create_or_mutate(
    api_client, user_factory, entry_factory, bed_factory, role
):
    user = user_factory(role, username=f"mutate-role-{role}")
    entry = entry_factory()
    bed = bed_factory()
    api_client.force_authenticate(user)
    create_response = api_client.post(
        reverse("waitlist-entry-list"),
        {
            "full_name": "Paciente Ficticio",
            "document_number": "FICTICIO-101",
            "age": 45,
            "reason": "Motivo ficticio.",
            "severity": Severity.URGENTE,
        },
        format="json",
    )
    assert create_response.status_code == status.HTTP_403_FORBIDDEN
    responses = (
        api_client.post(
            reverse("waitlist-entry-change-severity", args=(entry.pk,)),
            {"severity": Severity.CRITICO},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-assign", args=(entry.pk,)),
            {"bed_id": bed.pk},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-cancel", args=(entry.pk,)),
            {"reason": "Motivo ficticio."},
            format="json",
        ),
    )
    assert [response.status_code for response in responses] == [
        status.HTTP_403_FORBIDDEN
    ] * 3


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
@pytest.mark.parametrize("action", ("create", "change-severity", "assign", "cancel"))
def test_complete_write_action_role_matrix(
    api_client, user_factory, entry_factory, bed_factory, role, action
):
    actor = user_factory(
        role,
        username=f"write-matrix-{action}-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry = entry_factory(document_number=f"MATRIX-{action}-{role}")
    bed = bed_factory()
    api_client.force_authenticate(actor)

    if action == "create":
        response = api_client.post(
            reverse("waitlist-entry-list"),
            {
                "full_name": "Paciente Ficticio de Matriz",
                "document_number": f"NEW-{action}-{role}",
                "age": 45,
                "reason": "Motivo ficticio.",
                "severity": Severity.URGENTE,
            },
            format="json",
        )
    else:
        body = {
            "change-severity": {"severity": Severity.CRITICO},
            "assign": {"bed_id": bed.pk},
            "cancel": {"reason": "Cancelación ficticia."},
        }[action]
        response = api_client.post(
            reverse(f"waitlist-entry-{action}", args=(entry.pk,)),
            body,
            format="json",
        )

    if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
        expected_status = (
            status.HTTP_201_CREATED
            if action == "create"
            else status.HTTP_200_OK
        )
        assert response.status_code == expected_status
    else:
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
@pytest.mark.parametrize("role", (UserRole.ADMINISTRADOR, UserRole.MEDICO))
def test_admin_and_doctor_can_register_with_normalized_document(
    api_client, user_factory, role
):
    user = user_factory(role, username=f"create-role-{role}")
    api_client.force_authenticate(user)

    response = api_client.post(
        reverse("waitlist-entry-list"),
        {
            "full_name": " Paciente Ficticio ",
            "document_number": "  ab   123 ",
            "age": 45,
            "reason": "Motivo ficticio.",
            "severity": Severity.URGENTE,
        },
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["full_name"] == "Paciente Ficticio"
    assert response.data["document_number"] == "AB 123"
    assert response.data["age"] == 45
    assert response.data["reason"] == "Motivo ficticio."
    assert response.data["severity"] == Severity.URGENTE
    assert response.data["suggested"] is True
    assert response.data["status"] == WaitlistStatus.EN_ESPERA
    log = WaitlistLog.objects.get(entry_id=response.data["id"])
    assert log.event_type == WaitlistEventType.ALTA
    assert log.changed_by == user
    assert log.created_at is not None
    assert log.detail


@pytest.mark.django_db
def test_nursing_responses_mask_document_and_omit_private_fields(
    api_client,
    user_factory,
    entry_factory,
    bed_factory,
    django_assert_num_queries,
):
    nurse = user_factory(UserRole.ENFERMERIA, username="nurse-private-fields")
    assigner = user_factory(UserRole.MEDICO, username="doctor-private-fields")
    bed = bed_factory()
    waiting = entry_factory(
        document_number="AB 12345",
        reason="Motivo ficticio en espera.",
    )
    assigned = entry_factory(
        document_number="CD 67890",
        reason="Motivo ficticio asignado.",
        status=WaitlistStatus.ASIGNADO,
        assigned_bed=bed,
        assigned_by=assigner,
        assigned_at=timezone.now(),
    )
    cancelled = entry_factory(
        document_number="EF 24680",
        reason="Motivo ficticio cancelado.",
        status=WaitlistStatus.CANCELADO,
        cancel_reason="Cancelación ficticia.",
    )
    api_client.force_authenticate(nurse)
    expected_fields = {
        "id",
        "full_name",
        "document_number",
        "age",
        "reason",
        "severity",
        "status",
        "discharge_reason",
        "discharged_at",
        "suggested",
        "waiting_time_seconds",
        "queue_position",
    }

    with django_assert_num_queries(1):
        waiting_list = api_client.get(reverse("waitlist-entry-list"))
    waiting_detail = api_client.get(
        reverse("waitlist-entry-detail", args=(waiting.pk,))
    )
    assigned_list = api_client.get(
        reverse("waitlist-entry-list"),
        {"status": WaitlistStatus.ASIGNADO},
    )
    cancelled_list = api_client.get(
        reverse("waitlist-entry-list"),
        {"status": WaitlistStatus.CANCELADO},
    )
    cancelled_detail = api_client.get(
        reverse("waitlist-entry-detail", args=(cancelled.pk,))
    )

    for response, entry, masked_document, expected_position in (
        (waiting_list, waiting, "*****345", 1),
        (waiting_detail, waiting, "*****345", 1),
        (assigned_list, assigned, "*****890", None),
        (cancelled_list, cancelled, "*****680", None),
        (cancelled_detail, cancelled, "*****680", None),
    ):
        assert response.status_code == status.HTTP_200_OK
        payload = (
            response.data[0]
            if isinstance(response.data, list)
            else response.data
        )
        assert set(payload) == expected_fields
        assert payload["id"] == entry.pk
        assert payload["document_number"] == masked_document
        assert payload["queue_position"] == expected_position
        assert payload["suggested"] is (expected_position == 1)
        assert payload["waiting_time_seconds"] >= 0
        assert "cancel_reason" not in payload
        assert "assigned_bed" not in payload
        assert "assigned_by" not in payload
        assert "assigned_at" not in payload

    attempted_actions = (
        api_client.post(
            reverse("waitlist-entry-change-severity", args=(waiting.pk,)),
            {"severity": Severity.CRITICO},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-assign", args=(waiting.pk,)),
            {"bed_id": bed.pk},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-cancel", args=(waiting.pk,)),
            {"reason": "Cancelación ficticia."},
            format="json",
        ),
    )
    for response in attempted_actions:
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "document_number" not in response.data
        assert "cancel_reason" not in response.data


@pytest.mark.django_db
@pytest.mark.parametrize("role", (UserRole.ADMINISTRADOR, UserRole.MEDICO))
def test_admin_and_doctor_receive_full_data_in_read_and_action_responses(
    api_client, user_factory, entry_factory, bed_factory, role
):
    actor = user_factory(role, username=f"full-data-{role}")
    waiting = entry_factory(
        document_number=f"FULL-{role}",
        cancel_reason="",
    )
    to_cancel = entry_factory(
        document_number=f"CANCEL-{role}",
        cancel_reason="",
    )
    bed = bed_factory()
    api_client.force_authenticate(actor)
    detail_url = reverse("waitlist-entry-detail", args=(waiting.pk,))
    expected_full_fields = {
        "full_name",
        "document_number",
        "age",
        "reason",
        "severity",
        "status",
        "assigned_bed",
        "assigned_by",
        "assigned_at",
        "cancel_reason",
        "suggested",
    }

    read_responses = (
        api_client.get(reverse("waitlist-entry-list")),
        api_client.get(detail_url),
    )
    for response in read_responses:
        assert response.status_code == status.HTTP_200_OK
        payload = response.data[0] if isinstance(response.data, list) else response.data
        if payload["id"] == waiting.pk:
            assert expected_full_fields.issubset(payload)
            assert payload["document_number"] == f"FULL-{role}".upper()
            assert payload["full_name"] == waiting.full_name

    severity_response = api_client.post(
        reverse("waitlist-entry-change-severity", args=(waiting.pk,)),
        {"severity": Severity.CRITICO},
        format="json",
    )
    assignment_response = api_client.post(
        reverse("waitlist-entry-assign", args=(waiting.pk,)),
        {"bed_id": bed.pk},
        format="json",
    )
    cancellation_response = api_client.post(
        reverse("waitlist-entry-cancel", args=(to_cancel.pk,)),
        {"reason": "Cancelación ficticia."},
        format="json",
    )

    for response in (severity_response, assignment_response, cancellation_response):
        assert response.status_code == status.HTTP_200_OK
        assert expected_full_fields.issubset(response.data)
    assert assignment_response.data["assigned_bed"] == bed.pk
    assert assignment_response.data["assigned_by"] == actor.pk
    assert cancellation_response.data["cancel_reason"] == "Cancelación ficticia."


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("document_number", "expected"),
    (("ABC", "***"), ("AB", "**"), ("A", "*")),
)
def test_nursing_document_mask_hides_short_document_entirely(
    api_client, user_factory, entry_factory, document_number, expected
):
    nurse = user_factory(
        UserRole.ENFERMERIA,
        username=f"nurse-mask-{len(document_number)}",
    )
    entry = entry_factory(document_number=document_number)
    api_client.force_authenticate(nurse)

    response = api_client.get(
        reverse("waitlist-entry-detail", args=(entry.pk,))
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["document_number"] == expected


@pytest.mark.django_db
def test_default_list_orders_pending_entries_and_marks_only_first_suggested(
    api_client, admin_user, entry_factory, django_assert_num_queries
):
    oldest_stable = entry_factory(
        document_number="FICTICIO-111",
        severity=Severity.ESTABLE,
    )
    newer_critical = entry_factory(
        document_number="FICTICIO-112",
        severity=Severity.CRITICO,
    )
    older_critical = entry_factory(
        document_number="FICTICIO-113",
        severity=Severity.CRITICO,
    )
    entry_factory(
        document_number="FICTICIO-114",
        status=WaitlistStatus.ASIGNADO,
    )
    entry_factory(
        document_number="FICTICIO-115",
        status=WaitlistStatus.CANCELADO,
    )
    now = timezone.now()
    type(oldest_stable).objects.filter(pk=oldest_stable.pk).update(
        created_at=now - timedelta(minutes=5)
    )
    type(newer_critical).objects.filter(pk=newer_critical.pk).update(
        created_at=now - timedelta(minutes=10)
    )
    type(older_critical).objects.filter(pk=older_critical.pk).update(
        created_at=now - timedelta(minutes=20)
    )
    api_client.force_authenticate(admin_user)

    with django_assert_num_queries(1):
        response = api_client.get(reverse("waitlist-entry-list"))

    assert response.status_code == status.HTTP_200_OK
    assert [entry["id"] for entry in response.data] == [
        older_critical.pk,
        newer_critical.pk,
        oldest_stable.pk,
    ]
    assert [entry["suggested"] for entry in response.data] == [True, False, False]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA),
)
def test_status_filter_accepts_all_statuses_for_every_reader_role(
    api_client, user_factory, entry_factory, role
):
    actor = user_factory(role, username=f"status-filter-{role}")
    waiting = entry_factory(document_number="FICTICIO-121")
    assigned = entry_factory(
        document_number="FICTICIO-122",
        status=WaitlistStatus.ASIGNADO,
    )
    cancelled = entry_factory(
        document_number="FICTICIO-123",
        status=WaitlistStatus.CANCELADO,
    )
    api_client.force_authenticate(actor)

    for entry in (waiting, assigned, cancelled):
        response = api_client.get(
            reverse("waitlist-entry-list"),
            {"status": entry.status},
        )
        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.data] == [entry.pk]
        assert response.data[0]["suggested"] is (
            entry.status == WaitlistStatus.EN_ESPERA
        )

    invalid = api_client.get(
        reverse("waitlist-entry-list"),
        {"status": "invalid"},
    )
    assert invalid.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA),
)
def test_discharge_and_egresado_filter_use_role_specific_fields(
    api_client,
    user_factory,
    entry_factory,
    bed_factory,
    role,
):
    from apps.waitlist.choices import DischargeReason
    from apps.waitlist.services import assign_entry, discharge_entry

    administrator = user_factory(
        UserRole.ADMINISTRADOR,
        username=f"discharge-admin-{role}",
    )
    actor = user_factory(
        role,
        username=f"discharge-reader-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry = entry_factory(document_number=f"DISCHARGE-{role}")
    bed = bed_factory(code=f"D-{tuple(UserRole).index(role):02d}")
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=administrator)
    discharged = discharge_entry(
        entry_id=entry.pk,
        actor=actor,
        reason=DischargeReason.TRASLADO,
    )
    api_client.force_authenticate(actor)

    response = api_client.get(
        reverse("waitlist-entry-list"),
        {"status": WaitlistStatus.EGRESADO},
    )

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 1
    payload = response.data[0]
    assert payload["id"] == discharged.pk
    assert payload["status"] == WaitlistStatus.EGRESADO
    assert payload["discharge_reason"] == DischargeReason.TRASLADO
    assert payload["discharged_at"]
    if role == UserRole.ENFERMERIA:
        assert "discharged_by" not in payload
        assert "assigned_bed" not in payload
        assert "assigned_by" not in payload
        assert "assigned_at" not in payload
    else:
        assert payload["discharged_by"] == actor.pk
        assert payload["assigned_bed"] == bed.pk
        assert payload["assigned_by"] == administrator.pk
        assert payload["assigned_at"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role",
    tuple(
        role
        for role in UserRole
        if role
        not in (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        )
    ),
)
def test_only_healthcare_roles_can_discharge_even_with_staff_flags(
    api_client,
    user_factory,
    entry_factory,
    bed_factory,
    role,
):
    from apps.waitlist.choices import DischargeReason
    from apps.waitlist.services import assign_entry

    administrator = user_factory(
        UserRole.ADMINISTRADOR,
        username=f"discharge-role-admin-{role}",
    )
    actor = user_factory(
        role,
        username=f"discharge-role-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry = entry_factory(document_number=f"DISCHARGE-DENY-{role}")
    bed = bed_factory(code=f"X-{tuple(UserRole).index(role):02d}")
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=administrator)
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("waitlist-entry-discharge", args=(entry.pk,)),
        {"discharge_reason": DischargeReason.ALTA},
        format="json",
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    entry.refresh_from_db()
    bed.refresh_from_db()
    assert entry.status == WaitlistStatus.ASIGNADO
    assert bed.status == BedStatus.OCUPADA


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_discharge_endpoint_role_matrix_uses_role_not_staff_flags(
    api_client,
    user_factory,
    entry_factory,
    bed_factory,
    role,
):
    from apps.waitlist.choices import DischargeReason
    from apps.waitlist.services import assign_entry

    administrator = user_factory(
        UserRole.ADMINISTRADOR,
        username=f"discharge-matrix-admin-{role}",
    )
    actor = user_factory(
        role,
        username=f"discharge-matrix-actor-{role}",
        is_staff=True,
        is_superuser=True,
    )
    entry = entry_factory(document_number=f"DISCHARGE-MATRIX-{role}")
    bed = bed_factory(code=f"DM-{tuple(UserRole).index(role):02d}")
    assign_entry(entry_id=entry.pk, bed_id=bed.pk, actor=administrator)
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("waitlist-entry-discharge", args=(entry.pk,)),
        {"discharge_reason": DischargeReason.TRASLADO},
        format="json",
    )

    allowed = role in (
        UserRole.ADMINISTRADOR,
        UserRole.MEDICO,
        UserRole.ENFERMERIA,
    )
    assert response.status_code == (
        status.HTTP_200_OK if allowed else status.HTTP_403_FORBIDDEN
    )
    entry.refresh_from_db()
    bed.refresh_from_db()
    assert entry.status == (
        WaitlistStatus.EGRESADO if allowed else WaitlistStatus.ASIGNADO
    )
    assert bed.status == (
        BedStatus.EN_LIMPIEZA if allowed else BedStatus.OCUPADA
    )


@pytest.mark.django_db
def test_discharge_api_requires_valid_category_active_assignment_and_single_use(
    api_client,
    admin_user,
    entry_factory,
    bed_factory,
):
    from django.utils import timezone

    from apps.waitlist.choices import DischargeReason
    from apps.waitlist.models import WaitlistEntry
    from apps.waitlist.services import assign_entry

    waiting_entry = entry_factory(document_number="DISCHARGE-WAITING")
    bed = bed_factory(code="DISCHARGE-API")
    assignable_entry = entry_factory(document_number="DISCHARGE-ASSIGNABLE")
    assign_entry(
        entry_id=assignable_entry.pk,
        bed_id=bed.pk,
        actor=admin_user,
    )
    api_client.force_authenticate(admin_user)
    url = reverse("waitlist-entry-discharge", args=(assignable_entry.pk,))

    for payload in ({}, {"discharge_reason": ""}, {"discharge_reason": "otro"}):
        response = api_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    waiting_response = api_client.post(
        reverse("waitlist-entry-discharge", args=(waiting_entry.pk,)),
        {"discharge_reason": DischargeReason.ALTA},
        format="json",
    )
    assert waiting_response.status_code == status.HTTP_400_BAD_REQUEST

    inactive_bed = bed_factory(code="DISCHARGE-INACTIVE")
    inactive_entry = entry_factory(
        document_number="DISCHARGE-INACTIVE",
        status=WaitlistStatus.ASIGNADO,
        assigned_bed=inactive_bed,
        assigned_by=admin_user,
        assigned_at=timezone.now(),
    )
    inactive_response = api_client.post(
        reverse("waitlist-entry-discharge", args=(inactive_entry.pk,)),
        {"discharge_reason": DischargeReason.ALTA},
        format="json",
    )
    assert inactive_response.status_code == status.HTTP_400_BAD_REQUEST

    successful = api_client.post(
        url,
        {"discharge_reason": DischargeReason.ALTA},
        format="json",
    )
    repeated = api_client.post(
        url,
        {"discharge_reason": DischargeReason.ALTA},
        format="json",
    )
    assert successful.status_code == status.HTTP_200_OK
    assert repeated.status_code == status.HTTP_400_BAD_REQUEST
    assert WaitlistLog.objects.filter(
        entry=assignable_entry,
        event_type=WaitlistEventType.EGRESO,
    ).count() == 1
    assignable_entry.refresh_from_db()
    assert assignable_entry.status == WaitlistStatus.EGRESADO
    assert WaitlistEntry.objects.filter(pk=inactive_entry.pk).exists()


@pytest.mark.django_db
def test_waitlist_endpoints_require_authentication(
    api_client, entry_factory, bed_factory
):
    entry = entry_factory()
    bed = bed_factory()
    endpoints = (
        api_client.get(reverse("waitlist-entry-list")),
        api_client.post(
            reverse("waitlist-entry-list"),
            {
                "full_name": "Paciente Ficticio",
                "document_number": "FICTICIO-UNAUTH",
                "age": 40,
                "reason": "Motivo ficticio.",
                "severity": Severity.ESTABLE,
            },
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-change-severity", args=(entry.pk,)),
            {"severity": Severity.CRITICO},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-assign", args=(entry.pk,)),
            {"bed_id": bed.pk},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-cancel", args=(entry.pk,)),
            {"reason": "Motivo ficticio."},
            format="json",
        ),
        api_client.get(reverse("waitlist-entry-history", args=(entry.pk,))),
    )

    assert [response.status_code for response in endpoints] == [
        status.HTTP_401_UNAUTHORIZED
    ] * len(endpoints)


@pytest.mark.django_db
def test_generic_entry_put_patch_and_delete_are_rejected(
    api_client, admin_user, entry_factory
):
    entry = entry_factory()
    original_severity = entry.severity
    api_client.force_authenticate(admin_user)
    detail_url = reverse("waitlist-entry-detail", args=(entry.pk,))

    responses = (
        api_client.put(
            detail_url,
            {"severity": Severity.CRITICO},
            format="json",
        ),
        api_client.patch(
            detail_url,
            {"severity": Severity.CRITICO},
            format="json",
        ),
        api_client.delete(detail_url),
    )

    assert [response.status_code for response in responses] == [
        status.HTTP_405_METHOD_NOT_ALLOWED
    ] * 3
    entry.refresh_from_db()
    assert entry.severity == original_severity


@pytest.mark.django_db
@pytest.mark.parametrize(
    "terminal_status",
    (WaitlistStatus.ASIGNADO, WaitlistStatus.CANCELADO),
)
def test_non_waiting_entries_reject_all_state_mutations(
    api_client, admin_user, entry_factory, bed_factory, terminal_status
):
    entry = entry_factory(status=terminal_status)
    api_client.force_authenticate(admin_user)

    responses = (
        api_client.post(
            reverse("waitlist-entry-change-severity", args=(entry.pk,)),
            {"severity": Severity.CRITICO},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-cancel", args=(entry.pk,)),
            {"reason": "Motivo ficticio."},
            format="json",
        ),
        api_client.post(
            reverse("waitlist-entry-assign", args=(entry.pk,)),
            {"bed_id": bed_factory().pk},
            format="json",
        ),
    )

    assert [response.status_code for response in responses] == [
        status.HTTP_400_BAD_REQUEST
    ] * 3


@pytest.mark.django_db
def test_duplicate_waiting_document_returns_400_but_cancelled_document_can_recur(
    api_client, admin_user, entry_factory
):
    api_client.force_authenticate(admin_user)
    entry = entry_factory(document_number="FICTICIO-131")
    data = {
        "full_name": "Otro Paciente Ficticio",
        "document_number": " ficticio-131 ",
        "age": 50,
        "reason": "Motivo ficticio.",
        "severity": Severity.ESTABLE,
    }

    duplicate = api_client.post(reverse("waitlist-entry-list"), data, format="json")
    assert duplicate.status_code == status.HTTP_400_BAD_REQUEST

    cancellation = api_client.post(
        reverse("waitlist-entry-cancel", args=(entry.pk,)),
        {"reason": "Cancelación ficticia."},
        format="json",
    )
    assert cancellation.status_code == status.HTTP_200_OK
    allowed = api_client.post(reverse("waitlist-entry-list"), data, format="json")
    assert allowed.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_document_can_be_reused_after_assignment(
    api_client, admin_user, entry_factory, bed_factory
):
    entry = entry_factory(document_number="FICTICIO-ASSIGNED-REUSE")
    bed = bed_factory()
    api_client.force_authenticate(admin_user)

    assignment = api_client.post(
        reverse("waitlist-entry-assign", args=(entry.pk,)),
        {"bed_id": bed.pk},
        format="json",
    )
    assert assignment.status_code == status.HTTP_200_OK

    registration = api_client.post(
        reverse("waitlist-entry-list"),
        {
            "full_name": "Segundo Paciente Ficticio",
            "document_number": "FICTICIO-ASSIGNED-REUSE",
            "age": 51,
            "reason": "Motivo ficticio.",
            "severity": Severity.ESTABLE,
        },
        format="json",
    )

    assert registration.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_severity_cancel_and_assignment_actions_validate_and_log(
    api_client, admin_user, entry_factory, bed_factory
):
    api_client.force_authenticate(admin_user)
    entry = entry_factory()
    bed = bed_factory()

    severity_response = api_client.post(
        reverse("waitlist-entry-change-severity", args=(entry.pk,)),
        {"severity": Severity.CRITICO},
        format="json",
    )
    assert severity_response.status_code == status.HTTP_200_OK
    assert severity_response.data["severity"] == Severity.CRITICO
    severity_log = WaitlistLog.objects.get(
        entry=entry,
        event_type=WaitlistEventType.CAMBIO_GRAVEDAD,
    )
    assert severity_log.changed_by == admin_user
    assert severity_log.created_at is not None
    assert "urgente" in severity_log.detail
    assert "critico" in severity_log.detail

    assign_response = api_client.post(
        reverse("waitlist-entry-assign", args=(entry.pk,)),
        {"bed_id": bed.pk},
        format="json",
    )
    assert assign_response.status_code == status.HTTP_200_OK
    assert assign_response.data["status"] == WaitlistStatus.ASIGNADO
    bed_log = BedStatusLog.objects.get(
        bed=bed,
        new_status=BedStatus.OCUPADA,
        changed_by=admin_user,
    )
    assert bed_log.previous_status == BedStatus.DISPONIBLE
    assert bed_log.created_at is not None
    assert "Asignada desde la lista de espera" in bed_log.comment
    bed_history = api_client.get(reverse("bed-history", args=(bed.pk,)))
    assert bed_history.status_code == status.HTTP_200_OK
    assignment_history = next(
        log for log in bed_history.data if log["new_status"] == BedStatus.OCUPADA
    )
    assert assignment_history["previous_status"] == BedStatus.DISPONIBLE
    assert assignment_history["changed_by"] == admin_user.pk
    assert assignment_history["created_at"]
    assert "Asignada desde la lista de espera" in assignment_history["comment"]
    assignment_log = WaitlistLog.objects.get(
        entry=entry,
        event_type=WaitlistEventType.ASIGNACION,
    )
    assert assignment_log.changed_by == admin_user
    assert assignment_log.created_at is not None
    assert bed.code in assignment_log.detail

    repeated = api_client.post(
        reverse("waitlist-entry-assign", args=(entry.pk,)),
        {"bed_id": bed.pk},
        format="json",
    )
    assert repeated.status_code == status.HTTP_400_BAD_REQUEST

    waiting = entry_factory(document_number="FICTICIO-141")
    missing_reason = api_client.post(
        reverse("waitlist-entry-cancel", args=(waiting.pk,)),
        {"reason": "  "},
        format="json",
    )
    assert missing_reason.status_code == status.HTTP_400_BAD_REQUEST
    cancelled = api_client.post(
        reverse("waitlist-entry-cancel", args=(waiting.pk,)),
        {"reason": "Motivo ficticio."},
        format="json",
    )
    assert cancelled.status_code == status.HTTP_200_OK
    assert cancelled.data["status"] == WaitlistStatus.CANCELADO
    cancellation_log = WaitlistLog.objects.get(
        entry=waiting,
        event_type=WaitlistEventType.CANCELACION,
    )
    assert cancellation_log.changed_by == admin_user
    assert cancellation_log.created_at is not None
    assert cancellation_log.detail


@pytest.mark.django_db
def test_cancel_reason_is_trimmed_and_limited_to_200_characters(
    api_client, admin_user, entry_factory
):
    api_client.force_authenticate(admin_user)
    accepted_entry = entry_factory(document_number="CANCEL-LIMIT-200")
    accepted_reason = f"  {'a' * 200}  "

    accepted = api_client.post(
        reverse("waitlist-entry-cancel", args=(accepted_entry.pk,)),
        {"reason": accepted_reason},
        format="json",
    )

    assert accepted.status_code == status.HTTP_200_OK
    assert accepted.data["cancel_reason"] == "a" * 200
    accepted_log = WaitlistLog.objects.get(
        entry=accepted_entry,
        event_type=WaitlistEventType.CANCELACION,
    )
    assert accepted_log.detail == f"Entrada cancelada: {'a' * 200}"

    rejected_entry = entry_factory(document_number="CANCEL-LIMIT-201")
    rejected = api_client.post(
        reverse("waitlist-entry-cancel", args=(rejected_entry.pk,)),
        {"reason": "a" * 201},
        format="json",
    )
    assert rejected.status_code == status.HTTP_400_BAD_REQUEST
    rejected_entry.refresh_from_db()
    assert rejected_entry.status == WaitlistStatus.EN_ESPERA
    assert not WaitlistLog.objects.filter(entry=rejected_entry).exists()


@pytest.mark.django_db
def test_only_administrator_can_read_history_and_api_is_read_only(
    api_client, user_factory, admin_user, entry_factory
):
    entry = entry_factory()
    from apps.waitlist.models import WaitlistLog

    WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.ALTA,
        changed_by=admin_user,
        detail="Alta ficticia.",
    )
    history_url = reverse("waitlist-entry-history", args=(entry.pk,))

    for role in UserRole:
        user = user_factory(
            role,
            username=f"history-role-{role}",
            is_staff=True,
            is_superuser=True,
        )
        api_client.force_authenticate(user)
        response = api_client.get(history_url)
        expected = (
            status.HTTP_200_OK
            if role == UserRole.ADMINISTRADOR
            else status.HTTP_403_FORBIDDEN
        )
        assert response.status_code == expected

    api_client.force_authenticate(admin_user)
    assert api_client.delete(history_url).status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    assert api_client.delete(
        reverse("waitlist-entry-detail", args=(entry.pk,))
    ).status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    assert (
        api_client.put(history_url, {}, format="json").status_code
        == status.HTTP_405_METHOD_NOT_ALLOWED
    )
    assert (
        api_client.patch(history_url, {}, format="json").status_code
        == status.HTTP_405_METHOD_NOT_ALLOWED
    )


@pytest.mark.django_db
def test_non_first_entry_is_not_suggested_in_create_response(
    api_client, admin_user, entry_factory
):
    entry_factory(document_number="FICTICIO-SUGGESTED-1", severity=Severity.CRITICO)
    api_client.force_authenticate(admin_user)

    created = api_client.post(
        reverse("waitlist-entry-list"),
        {
            "full_name": "Paciente Ficticio Posterior",
            "document_number": "FICTICIO-SUGGESTED-2",
            "age": 35,
            "reason": "Motivo ficticio.",
            "severity": Severity.ESTABLE,
        },
        format="json",
    )

    assert created.data["suggested"] is False


@pytest.mark.django_db
def test_non_first_entry_is_not_suggested_in_detail_response(
    api_client, admin_user, entry_factory
):
    entry_factory(
        document_number="FICTICIO-SUGGESTED-DETAIL-1",
        severity=Severity.CRITICO,
    )
    second = entry_factory(
        document_number="FICTICIO-SUGGESTED-DETAIL-2",
        severity=Severity.ESTABLE,
    )
    api_client.force_authenticate(admin_user)

    detail = api_client.get(
        reverse("waitlist-entry-detail", args=(second.pk,))
    )

    assert detail.data["suggested"] is False


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_bed_board_exposes_only_latest_occupant_severity_to_allowed_roles(
    api_client, user_factory, bed_factory, role
):
    bed = bed_factory(status=BedStatus.OCUPADA)
    available_bed = bed_factory(code="WAIT-AVAILABLE", status=BedStatus.DISPONIBLE)
    older_time = timezone.now() - timedelta(hours=2)
    latest_time = timezone.now() - timedelta(hours=1)
    for document_number, severity, assigned_at in (
        ("FICTICIO-151", Severity.ESTABLE, older_time),
        ("FICTICIO-152", Severity.CRITICO, latest_time),
    ):
        WaitlistEntry.objects.create(
            full_name="Paciente Ficticio",
            document_number=document_number,
            age=40,
            reason="Motivo ficticio.",
            severity=severity,
            status=WaitlistStatus.ASIGNADO,
            assigned_bed=bed,
            assigned_by=user_factory(
                UserRole.ADMINISTRADOR,
                username=f"assigner-{document_number}",
            ),
            assigned_at=assigned_at,
        )
    user = user_factory(role, username=f"occupant-severity-{role}")
    api_client.force_authenticate(user)

    response = api_client.get(reverse("bed-list"))

    assert response.status_code == status.HTTP_200_OK
    bed_payload = next(item for item in response.data if item["id"] == bed.pk)
    available_payload = next(
        item for item in response.data if item["id"] == available_bed.pk
    )
    if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA):
        assert bed_payload["occupant_severity"] == Severity.CRITICO
        assert "occupant_severity" not in available_payload
        assert "full_name" not in bed_payload
        assert "document_number" not in bed_payload
        assert "reason" not in bed_payload
    else:
        assert "occupant_severity" not in bed_payload
        assert "occupant_severity" not in available_payload


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("bed_status", "is_active"),
    (
        (BedStatus.RESERVADA, True),
        (BedStatus.OCUPADA, True),
        (BedStatus.EN_LIMPIEZA, True),
        (BedStatus.EN_MANTENIMIENTO, True),
        (BedStatus.DISPONIBLE, False),
    ),
)
def test_assignment_api_rejects_every_non_assignable_bed(
    api_client, admin_user, entry_factory, bed_factory, bed_status, is_active
):
    entry = entry_factory()
    bed = bed_factory(status=bed_status, is_active=is_active)
    original_bed_log_count = BedStatusLog.objects.count()
    api_client.force_authenticate(admin_user)

    response = api_client.post(
        reverse("waitlist-entry-assign", args=(entry.pk,)),
        {"bed_id": bed.pk},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    entry.refresh_from_db()
    bed.refresh_from_db()
    assert entry.status == WaitlistStatus.EN_ESPERA
    assert entry.assigned_bed is None
    assert bed.status == bed_status
    assert BedStatusLog.objects.count() == original_bed_log_count
