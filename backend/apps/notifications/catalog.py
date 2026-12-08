from apps.accounts.choices import UserRole
from apps.notifications.choices import NotificationEventType


ALL_ROLES = tuple(UserRole.values)
CLINICAL_ROLES = (
    UserRole.ADMINISTRADOR,
    UserRole.MEDICO,
    UserRole.ENFERMERIA,
)
LAB_ROLES = (
    UserRole.LABORATORIO,
    UserRole.MEDICO,
    UserRole.ADMINISTRADOR,
)
TASK_ROLES = (
    UserRole.LIMPIEZA,
    UserRole.MANTENIMIENTO,
    UserRole.ADMINISTRADOR,
)

NOTIFICATION_TEMPLATES = {
    NotificationEventType.BED_CLEANING: {
        "roles": (UserRole.LIMPIEZA,),
        "route": "/tasks",
        "message": "La cama {bed_code} está en limpieza",
    },
    NotificationEventType.BED_MAINTENANCE: {
        "roles": (UserRole.MANTENIMIENTO,),
        "route": "/tasks",
        "message": "La cama {bed_code} requiere mantenimiento",
    },
    NotificationEventType.BED_AVAILABLE: {
        "roles": CLINICAL_ROLES,
        "route": "/beds",
        "message": "La cama {bed_code} está disponible",
    },
    NotificationEventType.LAB_REQUEST_CREATED: {
        "roles": (UserRole.LABORATORIO,),
        "route": "/lab",
        "message": "Nueva solicitud de laboratorio para cama {bed_code}",
        "urgent_message": "Nueva solicitud urgente de laboratorio para cama {bed_code}",
    },
    NotificationEventType.LAB_RESULT_RECORDED: {
        "roles": (UserRole.MEDICO,),
        "route": "/beds/{bed_id}/patient",
        "message": "Resultado de laboratorio cargado para cama {bed_code}",
    },
    NotificationEventType.CLINICAL_INDICATION_CREATED: {
        "roles": (UserRole.ENFERMERIA,),
        "route": "/beds/{bed_id}/patient",
        "message": "Nueva indicación médica para cama {bed_code}",
    },
    NotificationEventType.CRITICAL_WAITLIST_ENTRY: {
        "roles": (UserRole.MEDICO, UserRole.ADMINISTRADOR),
        "route": "/waitlist",
        "message": "Nuevo paciente crítico en lista de espera",
    },
}

REFRESH_EVENT_TOPICS = {
    "bed.status_changed": (("beds", ALL_ROLES),),
    "housekeeping.task_changed": (("tasks", TASK_ROLES),),
    "waitlist.entry_changed": (("waitlist", CLINICAL_ROLES),),
    "patient.discharged": (
        ("waitlist", CLINICAL_ROLES),
        ("clinical", CLINICAL_ROLES),
    ),
    "lab.request_created": (("lab", LAB_ROLES),),
    "lab.result_recorded": (("lab", LAB_ROLES),),
    "clinical.indication_created": (("clinical", CLINICAL_ROLES),),
    "waitlist.critical_registered": (("waitlist", CLINICAL_ROLES),),
}


def notification_details(event_type, payload):
    template = NOTIFICATION_TEMPLATES.get(event_type)
    if template is None:
        return None
    message_template = template.get("message", "")
    route_template = template["route"]
    bed_code = payload.get("bed_code")
    bed_id = payload.get("bed_id")
    if "{bed_code}" in message_template and (
        not isinstance(bed_code, str) or not bed_code
    ):
        return None
    if "{bed_id}" in route_template and (
        isinstance(bed_id, bool) or not isinstance(bed_id, int) or bed_id < 1
    ):
        return None
    if (
        event_type == NotificationEventType.LAB_REQUEST_CREATED
        and payload.get("priority") == "urgente"
    ):
        message_template = template["urgent_message"]
    message = message_template.format(
        bed_code=bed_code or "",
        bed_id=bed_id or "",
    ).strip()
    if not message:
        return None
    return {
        "roles": template["roles"],
        "route": route_template.format(bed_id=bed_id or ""),
        "message": message,
    }


def notification_route(event_type, bed_id):
    template = NOTIFICATION_TEMPLATES[event_type]
    return template["route"].format(bed_id=bed_id or "")
