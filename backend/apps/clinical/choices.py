from django.db import models


class MedicationRoute(models.TextChoices):
    ORAL = "oral", "Oral"
    INTRAVENOSA = "intravenosa", "Intravenosa"
    INTRAMUSCULAR = "intramuscular", "Intramuscular"
    SUBCUTANEA = "subcutanea", "Subcutánea"
    SUBLINGUAL = "sublingual", "Sublingual"
    INHALATORIA = "inhalatoria", "Inhalatoria"
    ENTERAL = "enteral", "Enteral (por sonda)"
    TOPICA = "topica", "Tópica"
    RECTAL = "rectal", "Rectal"


class MedicationOrderStatus(models.TextChoices):
    ACTIVA = "activa", "Activa"
    SUSPENDIDA = "suspendida", "Suspendida"


class ClinicalEventType(models.TextChoices):
    CREADA = "creada", "Creada"
    SUSPENDIDA = "suspendida", "Suspendida"
