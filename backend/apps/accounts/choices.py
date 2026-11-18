from django.db import models


class UserRole(models.TextChoices):
    ADMINISTRADOR = "administrador", "Administrador"
    MEDICO = "medico", "Médico"
    ENFERMERIA = "enfermeria", "Enfermería"
    LABORATORIO = "laboratorio", "Laboratorio"
    LIMPIEZA = "limpieza", "Limpieza"
    MANTENIMIENTO = "mantenimiento", "Mantenimiento"
