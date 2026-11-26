from django.db import models


class LabExam(models.TextChoices):
    HEMOGRAMA = "hemograma", "Hemograma"
    GLUCOSA = "glucosa", "Glucosa"
    UREA_CREATININA = "urea_creatinina", "Urea y creatinina"
    ELECTROLITOS = "electrolitos", "Electrolitos"
    GASES_ARTERIALES = "gases_arteriales", "Gases arteriales"
    LACTATO = "lactato", "Lactato"
    PERFIL_HEPATICO = "perfil_hepatico", "Perfil hepático"
    PCR = "pcr", "PCR"
    COAGULACION = "coagulacion", "Coagulación"
    TROPONINA = "troponina", "Troponina"
    HEMOCULTIVO = "hemocultivo", "Hemocultivo"
    UROCULTIVO = "urocultivo", "Urocultivo"
    ORINA = "orina", "Orina"
    GRUPO_SANGUINEO = "grupo_sanguineo", "Grupo sanguíneo"


class LabPriority(models.TextChoices):
    RUTINA = "rutina", "Rutina"
    URGENTE = "urgente", "Urgente"


class LabRequestStatus(models.TextChoices):
    PENDIENTE = "pendiente", "Pendiente"
    MUESTRA_TOMADA = "muestra_tomada", "Muestra tomada"
    COMPLETADA = "completada", "Completada"
    CANCELADA = "cancelada", "Cancelada"


class LabEventType(models.TextChoices):
    CREADA = "creada", "Creada"
    MUESTRA_TOMADA = "muestra_tomada", "Muestra tomada"
    RESULTADO_CARGADO = "resultado_cargado", "Resultado cargado"
    CANCELADA = "cancelada", "Cancelada"
    MARCADA_VISTA = "marcada_vista", "Marcada vista"
