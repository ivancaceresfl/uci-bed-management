from django.db import models


class Severity(models.TextChoices):
    CRITICO = "critico", "Crítico"
    URGENTE = "urgente", "Urgente"
    ESTABLE = "estable", "Estable"


class WaitlistStatus(models.TextChoices):
    EN_ESPERA = "en_espera", "En espera"
    ASIGNADO = "asignado", "Asignado"
    CANCELADO = "cancelado", "Cancelado"
    EGRESADO = "egresado", "Egresado"


class DischargeReason(models.TextChoices):
    ALTA = "alta", "Alta"
    TRASLADO = "traslado", "Traslado"
    FALLECIMIENTO = "fallecimiento", "Fallecimiento"


class WaitlistEventType(models.TextChoices):
    ALTA = "alta", "Alta"
    CAMBIO_GRAVEDAD = "cambio_gravedad", "Cambio de gravedad"
    ASIGNACION = "asignacion", "Asignación"
    CANCELACION = "cancelacion", "Cancelación"
    EGRESO = "egreso", "Egreso"
