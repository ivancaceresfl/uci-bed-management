import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.waitlist.choices import (
    DischargeReason,
    Severity,
    WaitlistEventType,
    WaitlistStatus,
)
from apps.waitlist.models import (
    WaitlistEntry,
    WaitlistLog,
    normalize_document_number,
)


def test_document_number_normalization_collapses_spaces_and_uppercases():
    assert normalize_document_number("  ab   12\tcd  ") == "AB 12 CD"


@pytest.mark.django_db
def test_waitlist_entry_normalizes_document_and_name(entry_factory):
    entry = entry_factory(
        full_name="  Paciente Ficticio  ",
        document_number="  ab   12 ",
    )

    assert entry.full_name == "Paciente Ficticio"
    assert entry.document_number == "AB 12"


@pytest.mark.django_db
def test_document_is_unique_only_while_entry_is_waiting(entry_factory):
    entry_factory(document_number="FICTICIO-77")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WaitlistEntry.objects.create(
                full_name="Otra Persona Ficticia",
                document_number=" ficticio-77 ",
                age=30,
                reason="Motivo ficticio.",
                severity="estable",
                status=WaitlistStatus.EN_ESPERA,
            )

    WaitlistEntry.objects.filter(document_number="FICTICIO-77").update(
        status=WaitlistStatus.CANCELADO
    )
    replacement = entry_factory(document_number="ficticio-77")
    assert replacement.status == WaitlistStatus.EN_ESPERA


@pytest.mark.django_db
def test_entry_and_log_string_representations_do_not_include_personal_data(
    entry_factory, admin_user
):
    entry = entry_factory(
        full_name="Nombre Ficticio Confidencial",
        document_number="DOCUMENTO-FICTICIO-999",
    )
    log = WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.ALTA,
        changed_by=admin_user,
        detail="Alta ficticia.",
    )

    assert str(entry) == f"Entrada #{entry.pk}"
    assert str(log) == f"Evento de lista #{log.pk}"
    assert "Nombre Ficticio Confidencial" not in str(entry)
    assert "DOCUMENTO-FICTICIO-999" not in str(entry)
    assert "Nombre Ficticio Confidencial" not in str(log)
    assert "DOCUMENTO-FICTICIO-999" not in str(log)


@pytest.mark.django_db
def test_discharge_database_check_requires_discharge_and_assignment_data(
    entry_factory,
    admin_user,
    bed_factory,
):
    entry = entry_factory()
    bed = bed_factory()

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WaitlistEntry.objects.filter(pk=entry.pk).update(
                status=WaitlistStatus.EGRESADO,
                discharge_reason=DischargeReason.ALTA,
                discharged_at=timezone.now(),
                discharged_by=admin_user,
            )

    entry.refresh_from_db()
    assert entry.status == WaitlistStatus.EN_ESPERA
