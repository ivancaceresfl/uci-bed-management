import pytest
from rest_framework.test import APIClient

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
        return User.objects.create_user(
            username=username or f"clinical-{role}",
            password="Secure-test-password-42!",
            role=role,
            **extra_fields,
        )

    return create_user


@pytest.fixture
def admin_user(user_factory):
    from apps.accounts.choices import UserRole

    return user_factory(UserRole.ADMINISTRADOR, username="clinical-admin")


@pytest.fixture
def nurse_user(user_factory):
    from apps.accounts.choices import UserRole

    return user_factory(UserRole.ENFERMERIA, username="clinical-nurse")


@pytest.fixture
def bed_factory(db):
    def create_bed(**fields):
        defaults = {
            "code": f"CLINICAL-{Bed.objects.count() + 1}",
            "ward": "Sala ficticia",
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
            "full_name": "Paciente Ficticio Clínico",
            "document_number": f"CLINICAL-WAITING-{WaitlistEntry.objects.count() + 1}",
            "age": 40,
            "reason": "Motivo ficticio.",
            "severity": Severity.URGENTE,
            "status": WaitlistStatus.EN_ESPERA,
        }
        defaults.update(fields)
        return WaitlistEntry.objects.create(**defaults)

    return create_entry
