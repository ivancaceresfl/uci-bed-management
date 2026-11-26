from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.clinical.choices import MedicationRoute
from apps.clinical.models import MedicationOrder, drug_key
from apps.clinical.services import create_medication_order
from apps.lab.choices import LabExam, LabPriority
from apps.lab.models import LabRequest
from apps.lab.services import create_lab_request
from apps.waitlist.choices import Severity, WaitlistStatus
from apps.waitlist.models import WaitlistEntry
from apps.waitlist.services import (
    active_inpatient_entries,
    assign_entry,
    register_entry,
)


EXAMPLE_PATIENTS = (
    {
        "full_name": "Paciente Ficticio Clínico Uno",
        "age": 46,
        "reason": "Motivo ficticio para prueba clínica.",
        "severity": Severity.CRITICO,
    },
    {
        "full_name": "Paciente Ficticio Clínico Dos",
        "age": 57,
        "reason": "Motivo ficticio para prueba clínica.",
        "severity": Severity.URGENTE,
    },
    {
        "full_name": "Paciente Ficticio Clínico Tres",
        "age": 39,
        "reason": "Motivo ficticio para prueba clínica.",
        "severity": Severity.ESTABLE,
    },
)

EXAMPLE_ORDERS = (
    {
        "drug": "Paracetamol",
        "dose": "500 mg",
        "route": MedicationRoute.ORAL,
        "frequency_hours": 8,
    },
    {
        "drug": "Omeprazol",
        "dose": "20 mg",
        "route": MedicationRoute.ORAL,
        "frequency_hours": 24,
    },
)

EXAMPLE_REQUESTS = (
    {
        "exam": LabExam.HEMOGRAMA,
        "priority": LabPriority.RUTINA,
        "notes": "Solicitud ficticia de control.",
    },
    {
        "exam": LabExam.GLUCOSA,
        "priority": LabPriority.URGENTE,
        "notes": "Solicitud ficticia prioritaria.",
    },
)


class Command(BaseCommand):
    help = "Carga datos clínicos ficticios de forma idempotente."

    def handle(self, *args, **options):
        actor = User.objects.filter(
            role=UserRole.ADMINISTRADOR,
            is_active=True,
        ).order_by("pk").first()
        if actor is None:
            raise CommandError(
                "Se necesita un usuario administrador activo para cargar los ejemplos."
            )

        with transaction.atomic():
            active_entries = list(
                active_inpatient_entries()
                .filter(document_number__istartswith="EJ-")
                .order_by("pk")[:3]
            )
            missing_count = len(EXAMPLE_PATIENTS) - len(active_entries)
            available_bed_ids = list(
                Bed.objects.filter(
                    is_active=True,
                    status=BedStatus.DISPONIBLE,
                )
                .order_by("pk")
                .values_list("pk", flat=True)[:missing_count]
            )
            if len(available_bed_ids) < missing_count:
                raise CommandError(
                    "No hay suficientes camas activas disponibles; ejecute "
                    "load_example_beds e intente nuevamente."
                )

            for index in range(missing_count):
                entry_data = EXAMPLE_PATIENTS[index]
                document_number = self._available_document_number()
                entry = register_entry(
                    actor=actor,
                    data={
                        **entry_data,
                        "document_number": document_number,
                    },
                )
                entry = assign_entry(
                    entry_id=entry.pk,
                    bed_id=available_bed_ids[index],
                    actor=actor,
                )
                active_entries.append(entry)

            created_orders = 0
            created_requests = 0
            for entry in active_entries[:3]:
                created_orders += self._ensure_orders(actor=actor, entry=entry)
                created_requests += self._ensure_requests(actor=actor, entry=entry)

        self.stdout.write(
            self.style.SUCCESS(
                "Pacientes activos: 3; indicaciones nuevas: "
                f"{created_orders}; solicitudes nuevas: {created_requests}."
            )
        )

    @staticmethod
    def _available_document_number():
        candidate = 1
        while True:
            document_number = f"EJ-CLIN-{candidate:02d}"
            if not WaitlistEntry.objects.filter(
                document_number__iexact=document_number,
            ).exists():
                return document_number
            candidate += 1

    @staticmethod
    def _ensure_orders(*, actor, entry):
        created = 0
        for data in EXAMPLE_ORDERS:
            key = drug_key(data["drug"])
            if MedicationOrder.objects.filter(
                entry=entry,
                drug_key=key,
                route=data["route"],
            ).exists():
                continue
            create_medication_order(
                actor=actor,
                entry_id=entry.pk,
                start_at=entry.assigned_at,
                **data,
            )
            created += 1
        return created

    @staticmethod
    def _ensure_requests(*, actor, entry):
        created = 0
        for data in EXAMPLE_REQUESTS:
            if LabRequest.objects.filter(
                entry=entry,
                exam=data["exam"],
                priority=data["priority"],
                notes=data["notes"],
            ).exists():
                continue
            create_lab_request(
                actor=actor,
                entry_id=entry.pk,
                **data,
            )
            created += 1
        return created
