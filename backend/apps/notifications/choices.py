from django.db import models


class NotificationEventType(models.TextChoices):
    BED_CLEANING = "bed.cleaning", "Cama en limpieza"
    BED_MAINTENANCE = "bed.maintenance", "Cama en mantenimiento"
    BED_AVAILABLE = "bed.available", "Cama disponible"
    LAB_REQUEST_CREATED = "lab.request_created", "Solicitud de laboratorio"
    LAB_RESULT_RECORDED = "lab.result_recorded", "Resultado de laboratorio"
    CLINICAL_INDICATION_CREATED = "clinical.indication_created", "Indicación médica"
    CRITICAL_WAITLIST_ENTRY = "waitlist.critical_registered", "Paciente crítico en espera"


class NotificationMessageType(models.TextChoices):
    NOTIFICATION = "notification", "Notificación"
    REFRESH = "refresh", "Actualización"
