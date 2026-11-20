import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.beds.choices import BedStatus
from apps.beds.models import Bed, BedStatusLog


@pytest.mark.django_db
def test_bed_normalizes_code_and_ward_and_defaults_to_available(bed_factory):
    bed = bed_factory(code="  uci - 01  ", ward="  Sala A  ")

    assert bed.code == "UCI-01"
    assert bed.ward == "Sala A"
    assert bed.status == BedStatus.DISPONIBLE
    assert bed.is_active


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field", "value"),
    (("code", "   "), ("ward", "  ")),
)
def test_bed_rejects_blank_code_or_ward(bed_factory, field, value):
    with pytest.raises(ValidationError):
        bed_factory(**{field: value})


@pytest.mark.django_db
def test_bed_code_is_unique_without_case_sensitivity(bed_factory):
    bed_factory(code="uci-01")

    with pytest.raises(IntegrityError), transaction.atomic():
        bed_factory(code="UCI-01")


@pytest.mark.django_db
def test_initial_log_allows_null_previous_status(admin_user, api_client):
    from django.urls import reverse

    api_client.force_authenticate(admin_user)
    response = api_client.post(
        reverse("bed-list"),
        {"code": "uci-02", "ward": "Sala B"},
        format="json",
    )

    assert response.status_code == 201
    log = BedStatusLog.objects.get(bed_id=response.data["id"])
    assert log.previous_status is None
    assert log.new_status == BedStatus.DISPONIBLE
    assert log.changed_by == admin_user


@pytest.mark.django_db
def test_bed_and_log_inherit_timestamps(bed_factory, admin_user):
    bed = bed_factory()
    log = BedStatusLog.objects.create(
        bed=bed,
        previous_status=None,
        new_status=BedStatus.DISPONIBLE,
        changed_by=admin_user,
    )

    assert bed.created_at is not None
    assert bed.updated_at is not None
    assert log.created_at is not None
    assert log.updated_at is not None
