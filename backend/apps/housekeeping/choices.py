from django.db import models


class BedTaskType(models.TextChoices):
    LIMPIEZA = "limpieza", "Limpieza"
    MANTENIMIENTO = "mantenimiento", "Mantenimiento"


class BedTaskStatus(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    EN_PROCESO = "en_proceso", "En proceso"
    FINALIZADA = "finalizada", "Finalizada"


class CleaningTaskReason(models.TextChoices):
    EGRESO = "egreso", "Egreso"
    OTRO = "otro", "Otro"
