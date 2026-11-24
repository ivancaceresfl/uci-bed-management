from django.core.management.base import BaseCommand

from apps.waitlist.choices import Severity
from apps.waitlist.models import WaitlistEntry, normalize_document_number
from apps.waitlist.services import register_entry


EXAMPLE_ENTRIES = (
    {
        "full_name": "Paciente Ficticio Uno",
        "document_number": "FICTICIO-001",
        "age": 45,
        "reason": "Motivo de ingreso ficticio para demostración.",
        "severity": Severity.CRITICO,
    },
    {
        "full_name": "Paciente Ficticio Dos",
        "document_number": "FICTICIO-002",
        "age": 61,
        "reason": "Motivo de ingreso ficticio para demostración.",
        "severity": Severity.URGENTE,
    },
    {
        "full_name": "Paciente Ficticio Tres",
        "document_number": "FICTICIO-003",
        "age": 37,
        "reason": "Motivo de ingreso ficticio para demostración.",
        "severity": Severity.ESTABLE,
    },
)


class Command(BaseCommand):
    help = "Carga entradas ficticias de lista de espera de forma idempotente."

    def handle(self, *args, **options):
        from apps.accounts.choices import UserRole
        from apps.accounts.models import User

        actor = User.objects.filter(role=UserRole.ADMINISTRADOR).order_by("pk").first()
        if actor is None:
            self.stdout.write(
                self.style.WARNING(
                    "No hay un usuario administrador; no se cargaron ejemplos."
                )
            )
            return

        created_count = 0
        for data in EXAMPLE_ENTRIES:
            document_number = normalize_document_number(data["document_number"])
            if WaitlistEntry.objects.filter(document_number=document_number).exists():
                continue
            register_entry(actor=actor, data=data)
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Entradas ficticias creadas: {created_count}.")
        )
