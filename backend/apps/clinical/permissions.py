from rest_framework.permissions import BasePermission

from apps.accounts.choices import UserRole


CLINICAL_READ_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
)
CLINICAL_WRITE_ROLES = frozenset((UserRole.ADMINISTRADOR, UserRole.MEDICO))


class CanReadClinicalData(BasePermission):
    message = "Su rol no puede consultar datos clínicos."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in CLINICAL_READ_ROLES


class CanManageClinicalData(BasePermission):
    message = "Su rol no puede modificar indicaciones médicas."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in CLINICAL_WRITE_ROLES
