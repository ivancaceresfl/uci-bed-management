from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.clinical.models import MedicationOrder
from apps.lab.models import LabRequest
from apps.waitlist.choices import WaitlistStatus
from apps.waitlist.models import WaitlistEntry, WaitlistLog
from apps.waitlist.services import active_inpatient_entries


@pytest.mark.django_db
def test_load_example_clinical_is_idempotent_in_test_database(
    admin_user, bed_factory
):
    for index in range(3):
        bed_factory(code=f"CLINICAL-EXAMPLE-{index + 1}", status=BedStatus.DISPONIBLE)

    call_command("load_example_clinical", stdout=StringIO())
    counts_after_first_run = (
        WaitlistEntry.objects.count(),
        MedicationOrder.objects.count(),
        LabRequest.objects.count(),
    )
    call_command("load_example_clinical", stdout=StringIO())

    assert counts_after_first_run == (
        WaitlistEntry.objects.count(),
        MedicationOrder.objects.count(),
        LabRequest.objects.count(),
    )
    active_entries = active_inpatient_entries().filter(
        document_number__startswith="EJ-"
    )
    assert active_entries.count() == 3
    assert set(active_entries.values_list("document_number", flat=True)) == {
        "EJ-CLIN-01",
        "EJ-CLIN-02",
        "EJ-CLIN-03",
    }
    assert MedicationOrder.objects.count() == 6
    assert LabRequest.objects.count() == 6
    assert not WaitlistEntry.objects.filter(
        document_number__startswith="EJ-CLIN-",
        status=WaitlistStatus.EN_ESPERA,
    ).exists()


@pytest.mark.django_db
def test_load_example_clinical_does_not_add_records_to_non_example_patients(
    admin_user, bed_factory, active_inpatient_factory
):
    non_example_entries = [
        active_inpatient_factory(
            actor=admin_user,
            suffix=f"non-example-clinical-{index}",
        )[0]
        for index in range(3)
    ]
    for index in range(3):
        bed_factory(code=f"CLIN-AVAIL-{index + 1}")

    call_command("load_example_clinical", stdout=StringIO())

    for entry in non_example_entries:
        assert not MedicationOrder.objects.filter(entry=entry).exists()
        assert not LabRequest.objects.filter(entry=entry).exists()

    assert active_inpatient_entries().filter(
        document_number__startswith="EJ-"
    ).count() == 3


@pytest.mark.django_db
def test_load_example_clinical_replaces_inactive_example_without_changing_history(
    admin_user, bed_factory
):
    beds = [
        bed_factory(
            code=f"CLIN-REP-{index + 1}",
            status=BedStatus.DISPONIBLE,
        )
        for index in range(3)
    ]
    call_command("load_example_clinical", stdout=StringIO())

    inactive_entry = WaitlistEntry.objects.get(document_number="EJ-CLIN-01")
    previous_order_ids = list(
        MedicationOrder.objects.filter(entry=inactive_entry).values_list("pk", flat=True)
    )
    previous_request_ids = list(
        LabRequest.objects.filter(entry=inactive_entry).values_list("pk", flat=True)
    )
    previous_log_ids = list(inactive_entry.logs.values_list("pk", flat=True))
    Bed.objects.filter(pk=beds[0].pk).update(status=BedStatus.EN_LIMPIEZA)
    bed_factory(code="CLIN-REP-NEW")

    call_command("load_example_clinical", stdout=StringIO())

    assert not active_inpatient_entries().filter(pk=inactive_entry.pk).exists()
    assert list(
        MedicationOrder.objects.filter(entry=inactive_entry).values_list("pk", flat=True)
    ) == previous_order_ids
    assert list(
        LabRequest.objects.filter(entry=inactive_entry).values_list("pk", flat=True)
    ) == previous_request_ids
    assert list(inactive_entry.logs.values_list("pk", flat=True)) == previous_log_ids
    assert set(
        active_inpatient_entries()
        .filter(document_number__startswith="EJ-")
        .values_list("document_number", flat=True)
    ) == {"EJ-CLIN-02", "EJ-CLIN-03", "EJ-CLIN-04"}


@pytest.mark.django_db
def test_load_example_clinical_prevalidates_beds_without_partial_data(
    admin_user, active_inpatient_factory
):
    existing_entry, _ = active_inpatient_factory(
        actor=admin_user,
        suffix="non-example-no-beds",
    )
    waitlist_count = WaitlistEntry.objects.count()
    waitlist_log_count = WaitlistLog.objects.count()

    with pytest.raises(CommandError) as error:
        call_command("load_example_clinical", stdout=StringIO())

    assert WaitlistEntry.objects.count() == waitlist_count
    assert WaitlistLog.objects.count() == waitlist_log_count
    assert not WaitlistEntry.objects.filter(
        document_number__startswith="EJ-"
    ).exists()
    assert not MedicationOrder.objects.exists()
    assert not LabRequest.objects.exists()
    assert "No hay suficientes camas" in str(error.value)
    assert "load_example_beds" in str(error.value)
