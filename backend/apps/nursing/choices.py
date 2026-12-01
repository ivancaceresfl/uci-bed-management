from django.db import models


class MedicationAdministrationStatus(models.TextChoices):
    ADMINISTRADA = "administrada", "Administrada"
    OMITIDA = "omitida", "Omitida"


class DoseStatus(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    ATRASADA = "atrasada", "Atrasada"
    VENCIDA = "vencida", "Vencida"
    ADMINISTRADA_A_TIEMPO = "administrada_a_tiempo", "Administrada a tiempo"
    ADMINISTRADA_CON_RETRASO = (
        "administrada_con_retraso",
        "Administrada con retraso",
    )
    OMITIDA = "omitida", "Omitida"


class MedicationShift(models.TextChoices):
    MANANA = "manana", "Mañana"
    TARDE = "tarde", "Tarde"
    NOCHE = "noche", "Noche"
