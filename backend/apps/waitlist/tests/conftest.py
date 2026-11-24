import pytest
from rest_framework.test import APIClient

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.waitlist.choices import Severity, WaitlistStatus
from apps.waitlist.models import WaitlistEntry


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user_factory(db):
    def create_user(role, username=None, **extra_fields):
        username = username or f"waitlist-user-{role}"
        return User.objects.create_user(
            username=username,
            password="Secure-test-password-42!",
            role=role,
            **extra_fields,
        )

    return create_user


@pytest.fixture
def admin_user(user_factory):
    return user_factory(UserRole.ADMINISTRADOR, username="waitlist-admin")


@pytest.fixture
def bed_factory(db):
    def create_bed(**fields):
        defaults = {
            "code": "WAIT-01",
            "ward": "Sala de prueba",
            "status": BedStatus.DISPONIBLE,
            "is_active": True,
            "notes": "",
        }
        defaults.update(fields)
        return Bed.objects.create(**defaults)

    return create_bed


@pytest.fixture
def entry_factory(db):
    def create_entry(**fields):
        defaults = {
            "full_name": "Paciente Ficticio de Prueba",
            "document_number": "FICTICIO-001",
            "age": 40,
            "reason": "Motivo ficticio de prueba.",
            "severity": Severity.URGENTE,
            "status": WaitlistStatus.EN_ESPERA,
        }
        defaults.update(fields)
        return WaitlistEntry.objects.create(**defaults)

    return create_entry
