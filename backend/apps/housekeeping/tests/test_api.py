import pytest
from django.urls import reverse
from rest_framework import status

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.services import change_bed_status
from apps.housekeeping.choices import (
    BedTaskStatus,
    BedTaskType,
    CleaningTaskReason,
)
from apps.housekeeping.models import BedTask
from apps.housekeeping.services import sync_bed_tasks


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_task_tray_role_matrix_filters_task_types_and_staff_flags(
    api_client,
    housekeeping_user_factory,
    bed_factory,
    role,
):
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username=f"tray-create-cleaner-{role}",
    )
    requester = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username=f"tray-requester-{role}",
    )
    cleaning_bed = bed_factory(status=BedStatus.OCUPADA)
    maintenance_bed = bed_factory()
    change_bed_status(
        bed_id=cleaning_bed.pk,
        actor=requester,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    change_bed_status(
        bed_id=maintenance_bed.pk,
        actor=requester,
        to_status=BedStatus.EN_MANTENIMIENTO,
        comment="Descripción ficticia de mantenimiento.",
    )
    actor = housekeeping_user_factory(
        role,
        username=f"tray-reader-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.get(reverse("housekeeping-task-list"))

    expected = (
        status.HTTP_200_OK
        if role
        in (
            UserRole.ADMINISTRADOR,
            UserRole.LIMPIEZA,
            UserRole.MANTENIMIENTO,
        )
        else status.HTTP_403_FORBIDDEN
    )
    assert response.status_code == expected
    if expected == status.HTTP_200_OK:
        expected_types = {
            UserRole.ADMINISTRADOR: {
                BedTaskType.LIMPIEZA,
                BedTaskType.MANTENIMIENTO,
            },
            UserRole.LIMPIEZA: {BedTaskType.LIMPIEZA},
            UserRole.MANTENIMIENTO: {BedTaskType.MANTENIMIENTO},
        }[role]
        assert {task["task_type"] for task in response.data} == expected_types
        serialized = str(response.data)
        assert "Descripción ficticia de mantenimiento." not in serialized or role in (
            UserRole.ADMINISTRADOR,
            UserRole.MANTENIMIENTO,
        )
        assert "Paciente" not in serialized
        private_patient_fields = {
            "full_name",
            "document_number",
            "age",
            "patient",
            "entry_id",
            "reason_of_admission",
        }
        assert all(
            private_patient_fields.isdisjoint(task)
            for task in response.data
        )
        assert all(task["requested_by_username"] for task in response.data)


@pytest.mark.django_db
@pytest.mark.parametrize("role", tuple(UserRole))
def test_only_corresponding_worker_can_start_task_even_with_staff_flags(
    api_client,
    housekeeping_user_factory,
    bed_factory,
    role,
):
    requester = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username=f"start-requester-{role}",
    )
    bed = bed_factory(status=BedStatus.OCUPADA)
    change_bed_status(
        bed_id=bed.pk,
        actor=requester,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    task = BedTask.objects.get(bed=bed, task_type=BedTaskType.LIMPIEZA)
    actor = housekeeping_user_factory(
        role,
        username=f"start-worker-{role}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.post(
        reverse("housekeeping-task-start", args=(task.pk,)),
        {},
        format="json",
    )

    assert response.status_code == (
        status.HTTP_200_OK
        if role == UserRole.LIMPIEZA
        else status.HTTP_403_FORBIDDEN
    )
    task.refresh_from_db()
    assert task.status == (
        BedTaskStatus.EN_PROCESO
        if role == UserRole.LIMPIEZA
        else BedTaskStatus.PENDIENTE
    )


@pytest.mark.django_db
@pytest.mark.parametrize("task_type", tuple(BedTaskType))
@pytest.mark.parametrize("role", tuple(UserRole))
@pytest.mark.parametrize("action", ("start", "finish"))
def test_task_action_role_matrix_for_both_task_types(
    api_client,
    housekeeping_user_factory,
    bed_factory,
    task_type,
    role,
    action,
):
    requester = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username=f"action-matrix-requester-{task_type}-{role}-{action}",
    )
    bed_status = (
        BedStatus.OCUPADA
        if task_type == BedTaskType.LIMPIEZA
        else BedStatus.DISPONIBLE
    )
    bed = bed_factory(status=bed_status)
    change_bed_status(
        bed_id=bed.pk,
        actor=requester,
        to_status=(
            BedStatus.EN_LIMPIEZA
            if task_type == BedTaskType.LIMPIEZA
            else BedStatus.EN_MANTENIMIENTO
        ),
        comment="Descripción ficticia de mantenimiento.",
    )
    task = BedTask.objects.get(bed=bed, task_type=task_type)
    worker_role = (
        UserRole.LIMPIEZA
        if task_type == BedTaskType.LIMPIEZA
        else UserRole.MANTENIMIENTO
    )
    worker = housekeeping_user_factory(
        worker_role,
        username=f"action-matrix-worker-{task_type}-{role}-{action}",
    )
    if action == "finish":
        from apps.housekeeping.services import start_bed_task

        start_bed_task(task_id=task.pk, actor=worker)

    actor = housekeeping_user_factory(
        role,
        username=f"action-matrix-actor-{task_type}-{role}-{action}",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)
    route_name = (
        "housekeeping-task-start"
        if action == "start"
        else "housekeeping-task-finish"
    )
    payload = {} if action == "start" else {"requires_maintenance": False}

    response = api_client.post(
        reverse(route_name, args=(task.pk,)),
        payload,
        format="json",
    )

    assert response.status_code == (
        status.HTTP_200_OK if role == worker_role else status.HTTP_403_FORBIDDEN
    )
    task.refresh_from_db()
    assert task.status == (
        BedTaskStatus.EN_PROCESO
        if action == "start" and role == worker_role
        else BedTaskStatus.FINALIZADA
        if action == "finish" and role == worker_role
        else BedTaskStatus.PENDIENTE
        if action == "start"
        else BedTaskStatus.EN_PROCESO
    )


@pytest.mark.django_db
def test_task_actions_and_read_only_finalized_filter(
    api_client,
    housekeeping_user_factory,
    bed_factory,
):
    requester = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="actions-requester",
    )
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="actions-cleaner",
    )
    administrator = housekeeping_user_factory(
        UserRole.ADMINISTRADOR,
        username="actions-admin",
        is_staff=True,
        is_superuser=True,
    )
    bed = bed_factory(status=BedStatus.OCUPADA)
    change_bed_status(
        bed_id=bed.pk,
        actor=requester,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    task = BedTask.objects.get(bed=bed)
    api_client.force_authenticate(cleaner)
    started = api_client.post(
        reverse("housekeeping-task-start", args=(task.pk,)),
        {},
        format="json",
    )
    finished = api_client.post(
        reverse("housekeeping-task-finish", args=(task.pk,)),
        {"requires_maintenance": False},
        format="json",
    )
    second_finish = api_client.post(
        reverse("housekeeping-task-finish", args=(task.pk,)),
        {"requires_maintenance": False},
        format="json",
    )
    api_client.force_authenticate(administrator)
    completed = api_client.get(
        reverse("housekeeping-task-list"),
        {"status": BedTaskStatus.FINALIZADA},
    )
    admin_start = api_client.post(
        reverse("housekeeping-task-start", args=(task.pk,)),
        {},
        format="json",
    )

    assert started.status_code == status.HTTP_200_OK
    assert started.data["started_by_username"] == cleaner.username
    assert finished.status_code == status.HTTP_200_OK
    assert finished.data["status"] == BedTaskStatus.FINALIZADA
    assert finished.data["finished_by_username"] == cleaner.username
    assert second_finish.status_code == status.HTTP_400_BAD_REQUEST
    assert completed.status_code == status.HTTP_200_OK
    assert [row["id"] for row in completed.data] == [task.pk]
    assert admin_start.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_finished_filter_is_forbidden_to_operational_roles(
    api_client,
    housekeeping_user_factory,
):
    actor = housekeeping_user_factory(
        UserRole.MANTENIMIENTO,
        username="finished-filter-tech",
        is_staff=True,
        is_superuser=True,
    )
    api_client.force_authenticate(actor)

    response = api_client.get(
        reverse("housekeeping-task-list"),
        {"status": BedTaskStatus.FINALIZADA},
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_sync_bed_task_uses_system_label_in_pending_tray(
    api_client,
    housekeeping_user_factory,
    bed_factory,
):
    bed = bed_factory(status=BedStatus.EN_LIMPIEZA)
    assert sync_bed_tasks() == 1
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="system-task-cleaner",
    )
    api_client.force_authenticate(cleaner)

    response = api_client.get(reverse("housekeeping-task-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data[0]["bed_code"] == bed.code
    assert response.data[0]["requested_by_username"] == "Sistema"
    assert response.data[0]["reason"] == CleaningTaskReason.OTRO


@pytest.mark.django_db
def test_task_endpoints_reject_put_patch_and_delete(
    api_client,
    housekeeping_user_factory,
    bed_factory,
):
    nurse = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="method-test-requester",
    )
    bed = bed_factory(status=BedStatus.OCUPADA)
    change_bed_status(
        bed_id=bed.pk,
        actor=nurse,
        to_status=BedStatus.EN_LIMPIEZA,
    )
    task = BedTask.objects.get(bed=bed)
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="method-test-cleaner",
    )
    api_client.force_authenticate(cleaner)
    list_url = reverse("housekeeping-task-list")
    detail_url = reverse("housekeeping-task-detail", args=(task.pk,))
    action_url = reverse("housekeeping-task-start", args=(task.pk,))

    for method in ("put", "patch", "delete"):
        list_response = getattr(api_client, method)(
            list_url,
            {},
            format="json",
        )
        detail_response = getattr(api_client, method)(
            detail_url,
            {},
            format="json",
        )
        action_response = getattr(api_client, method)(
            action_url,
            {},
            format="json",
        )
        assert list_response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert detail_response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert action_response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db
def test_maintenance_note_limit_and_role_visibility(
    api_client,
    housekeeping_user_factory,
    bed_factory,
):
    requester = housekeeping_user_factory(
        UserRole.ENFERMERIA,
        username="maintenance-note-requester",
    )
    bed = bed_factory()
    exactly_maximum = "N" * 200
    change_bed_status(
        bed_id=bed.pk,
        actor=requester,
        to_status=BedStatus.EN_MANTENIMIENTO,
        comment=exactly_maximum,
    )
    task = BedTask.objects.get(bed=bed, task_type=BedTaskType.MANTENIMIENTO)
    maintenance_user = housekeeping_user_factory(
        UserRole.MANTENIMIENTO,
        username="maintenance-note-tech",
    )
    administrator = housekeeping_user_factory(
        UserRole.ADMINISTRADOR,
        username="maintenance-note-admin",
    )
    cleaner = housekeeping_user_factory(
        UserRole.LIMPIEZA,
        username="maintenance-note-cleaner",
    )

    for actor in (maintenance_user, administrator):
        api_client.force_authenticate(actor)
        response = api_client.get(reverse("housekeeping-task-list"))
        assert response.status_code == status.HTTP_200_OK
        assert response.data[0]["reason"] == exactly_maximum

    api_client.force_authenticate(cleaner)
    cleaning_response = api_client.get(reverse("housekeeping-task-list"))
    assert cleaning_response.status_code == status.HTTP_200_OK
    assert cleaning_response.data == []

    too_long_bed = bed_factory()
    api_client.force_authenticate(requester)
    too_long = api_client.post(
        reverse("bed-change-status", args=(too_long_bed.pk,)),
        {
            "to_status": BedStatus.EN_MANTENIMIENTO,
            "comment": "x" * 201,
        },
        format="json",
    )
    assert too_long.status_code == status.HTTP_400_BAD_REQUEST
    too_long_bed.refresh_from_db()
    assert too_long_bed.status == BedStatus.DISPONIBLE
    task.refresh_from_db()
    assert task.reason == exactly_maximum
