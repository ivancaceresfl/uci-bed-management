import pytest

from apps.accounts.models import User
from apps.beds.choices import BedStatus
from apps.beds.models import Bed


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient

    return APIClient()


@pytest.fixture
def housekeeping_user_factory(db):
    def create_user(role, username=None, **extra_fields):
        return User.objects.create_user(
            username=username or f"housekeeping-{role}",
            password="Secure-test-password-42!",
            role=role,
            **extra_fields,
        )

    return create_user


@pytest.fixture
def bed_factory(db):
    def create_bed(**fields):
        defaults = {
            "code": f"HOUSE-{Bed.objects.count() + 1}",
            "ward": "Sala ficticia",
            "status": BedStatus.DISPONIBLE,
            "is_active": True,
            "notes": "",
        }
        defaults.update(fields)
        return Bed.objects.create(**defaults)

    return create_bed
