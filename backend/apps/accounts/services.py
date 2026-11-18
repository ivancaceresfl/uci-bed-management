from rest_framework.exceptions import ValidationError

from apps.accounts.choices import UserRole


def validate_role_change(*, actor, target, role):
    if role not in UserRole.values:
        raise ValidationError({"role": "El rol no es válido."})

    if (
        target is not None
        and actor.pk == target.pk
        and target.role == UserRole.ADMINISTRADOR
        and role != UserRole.ADMINISTRADOR
    ):
        raise ValidationError(
            {"role": "Un administrador no puede quitarse su propio rol."}
        )
