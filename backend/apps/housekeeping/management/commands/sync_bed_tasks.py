from django.core.management.base import BaseCommand

from apps.housekeeping.services import sync_bed_tasks


class Command(BaseCommand):
    help = "Crea tareas pendientes para camas ya en limpieza o mantenimiento."

    def handle(self, *args, **options):
        created_count = sync_bed_tasks()
        self.stdout.write(
            self.style.SUCCESS(
                f"Se sincronizaron {created_count} tareas de cama."
            )
        )
