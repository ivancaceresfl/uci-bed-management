from rest_framework.permissions import BasePermission

from apps.accounts.choices import UserRole

from apps.nursing.services import NURSING_READ_ROLES


class CanReadNursingData(BasePermission):
    message = "Su rol no puede consultar datos de enfermería."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in NURSING_READ_ROLES


class CanRecordNursingData(BasePermission):
    message = "Solo enfermería puede registrar datos de enfermería."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == UserRole.ENFERMERIA
