from django.contrib.auth.models import UserManager as DjangoUserManager

from apps.accounts.choices import UserRole


class UserManager(DjangoUserManager):
    def create_user(self, username, email=None, password=None, **extra_fields):
        if not username:
            raise ValueError("The username is required.")

        role = extra_fields.get("role")
        if role not in UserRole.values:
            raise ValueError("A valid role is required.")

        return super().create_user(
            username=username,
            email=email,
            password=password,
            **extra_fields,
        )

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        role = extra_fields.pop("role", UserRole.ADMINISTRADOR)
        if role != UserRole.ADMINISTRADOR:
            raise ValueError("A superuser must have the administrator role.")

        extra_fields["role"] = UserRole.ADMINISTRADOR
        return super().create_superuser(
            username=username,
            email=email,
            password=password,
            **extra_fields,
        )
