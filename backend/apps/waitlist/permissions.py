from rest_framework.permissions import BasePermission

from apps.accounts.choices import UserRole


WAITLIST_READ_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
)
WAITLIST_MANAGE_ROLES = frozenset((UserRole.ADMINISTRADOR, UserRole.MEDICO))
WAITLIST_DISCHARGE_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
)


class HasWaitlistReadAccess(BasePermission):
    message = "Su rol no puede consultar la lista de espera."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in WAITLIST_READ_ROLES


class CanManageWaitlist(BasePermission):
    message = "Su rol no puede modificar la lista de espera."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in WAITLIST_MANAGE_ROLES


class CanDischargeWaitlist(BasePermission):
    message = "Su rol no puede egresar pacientes."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in WAITLIST_DISCHARGE_ROLES


class IsWaitlistAdministrator(BasePermission):
    message = "Se requiere el rol administrador."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == UserRole.ADMINISTRADOR
