import pytest

from apps.accounts.choices import UserRole
from apps.accounts.models import User


def test_create_user_requires_valid_role():
    with pytest.raises(ValueError, match="valid role"):
        User.objects.create_user(
            username="no-role",
            password="Secure-test-password-42!",
        )

    with pytest.raises(ValueError, match="valid role"):
        User.objects.create_user(
            username="invalid-role",
            password="Secure-test-password-42!",
            role="unknown",
        )


@pytest.mark.django_db
def test_create_superuser_always_uses_administrator_role():
    user = User.objects.create_superuser(
        username="root",
        password="Secure-test-password-42!",
    )

    assert user.role == UserRole.ADMINISTRADOR
    assert user.is_superuser
    assert user.is_staff


@pytest.mark.django_db
def test_create_superuser_rejects_non_administrator_role():
    with pytest.raises(ValueError, match="administrator role"):
        User.objects.create_superuser(
            username="wrong-root",
            password="Secure-test-password-42!",
            role=UserRole.MEDICO,
        )
