from rest_framework.permissions import BasePermission

from apps.accounts.choices import UserRole


TASK_READ_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.LIMPIEZA, UserRole.MANTENIMIENTO)
)
TASK_WRITE_ROLES = frozenset((UserRole.LIMPIEZA, UserRole.MANTENIMIENTO))


class CanReadBedTasks(BasePermission):
    message = "Su rol no puede consultar la bandeja de tareas."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in TASK_READ_ROLES


class CanOperateBedTasks(BasePermission):
    message = "Solo el rol correspondiente puede iniciar o finalizar esta tarea."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in TASK_WRITE_ROLES
