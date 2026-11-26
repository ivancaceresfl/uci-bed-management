import pytest


@pytest.fixture(autouse=True)
def use_fast_password_hasher(settings):
    settings.PASSWORD_HASHERS = ("django.contrib.auth.hashers.MD5PasswordHasher",)


@pytest.fixture
def active_inpatient_factory(db):
    from apps.accounts.choices import UserRole
    from apps.accounts.models import User
    from apps.beds.choices import BedStatus
    from apps.beds.models import Bed
    from apps.waitlist.choices import Severity
    from apps.waitlist.services import assign_entry, register_entry

    def create_active_inpatient(*, actor=None, suffix="1"):
        safe_suffix = f"{abs(hash(str(suffix))) % 1000000:06d}"
        actor = actor or User.objects.create_user(
            username=f"active-inpatient-admin-{safe_suffix}",
            password="Secure-test-password-42!",
            role=UserRole.ADMINISTRADOR,
        )
        bed = Bed.objects.create(
            code=f"ACTIVE-{safe_suffix}",
            ward="Sala ficticia",
            status=BedStatus.DISPONIBLE,
            is_active=True,
        )
        entry = register_entry(
            actor=actor,
            data={
                "full_name": f"Paciente Ficticio Activo {suffix}",
                "document_number": f"TEST-ACTIVE-{safe_suffix}",
                "age": 42,
                "reason": "Motivo ficticio de prueba.",
                "severity": Severity.URGENTE,
            },
        )
        entry = assign_entry(
            entry_id=entry.pk,
            bed_id=bed.pk,
            actor=actor,
        )
        return entry, bed

    return create_active_inpatient
