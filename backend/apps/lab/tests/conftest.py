import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user_factory(db):
    def create_user(role, username=None, **extra_fields):
        return User.objects.create_user(
            username=username or f"lab-{role}",
            password="Secure-test-password-42!",
            role=role,
            **extra_fields,
        )

    return create_user


@pytest.fixture
def admin_user(user_factory):
    from apps.accounts.choices import UserRole

    return user_factory(UserRole.ADMINISTRADOR, username="lab-admin")
