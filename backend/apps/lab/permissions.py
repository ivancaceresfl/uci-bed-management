from rest_framework.permissions import BasePermission

from apps.accounts.choices import UserRole

from apps.lab.services import LAB_CREATE_ROLES, LAB_READ_ROLES


class CanReadLabRequests(BasePermission):
    message = "Su rol no puede consultar solicitudes de laboratorio."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in LAB_READ_ROLES


class CanCreateLabRequests(BasePermission):
    message = "Su rol no puede crear solicitudes de laboratorio."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) in LAB_CREATE_ROLES


class IsLaboratory(BasePermission):
    message = "Se requiere el rol laboratorio."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == UserRole.LABORATORIO


class IsDoctor(BasePermission):
    message = "Se requiere el rol médico."

    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == UserRole.MEDICO
