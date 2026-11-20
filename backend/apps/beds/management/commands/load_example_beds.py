from django.core.management.base import BaseCommand, CommandError

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.beds.models import Bed
from apps.beds.services import create_bed


class Command(BaseCommand):
    help = "Carga 12 camas ficticias distribuidas en dos salas."

    def handle(self, *args, **options):
        actor = User.objects.filter(
            role=UserRole.ADMINISTRADOR,
            is_active=True,
        ).order_by("pk").first()
        if actor is None:
            raise CommandError(
                "Se necesita un usuario administrador activo para registrar las camas."
            )

        created_count = 0
        for index in range(1, 13):
            code = f"UCI-{index:02d}"
            if Bed.objects.filter(code__iexact=code).exists():
                continue
            create_bed(
                actor=actor,
                data={
                    "code": code,
                    "ward": "Sala A" if index <= 6 else "Sala B",
                    "notes": "",
                },
            )
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Se registraron {created_count} camas ficticias.")
        )
