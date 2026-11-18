from rest_framework.permissions import BasePermission

from apps.accounts.choices import UserRole


class IsAdministrator(BasePermission):
    message = "Se requiere el rol administrador."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and getattr(user, "role", None) == UserRole.ADMINISTRADOR
        )
