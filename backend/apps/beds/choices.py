from django.db import models


class BedStatus(models.TextChoices):
    OCUPADA = "ocupada", "Ocupada"
    EN_LIMPIEZA = "en_limpieza", "En limpieza"
    EN_MANTENIMIENTO = "en_mantenimiento", "En mantenimiento"
    DISPONIBLE = "disponible", "Disponible"
    RESERVADA = "reservada", "Reservada"
