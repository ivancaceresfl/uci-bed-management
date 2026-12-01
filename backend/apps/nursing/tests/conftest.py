import pytest
from rest_framework.test import APIClient

from apps.accounts.choices import UserRole
from apps.accounts.models import User


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def nursing_user_factory(db):
    def create_user(role, username=None, **extra_fields):
        return User.objects.create_user(
            username=username or f"nursing-{role}",
            password="Secure-test-password-42!",
            role=role,
            **extra_fields,
        )

    return create_user


@pytest.fixture
def nursing_admin(nursing_user_factory):
    return nursing_user_factory(
        UserRole.ADMINISTRADOR,
        username="nursing-admin",
    )


@pytest.fixture
def nurse_user(nursing_user_factory):
    return nursing_user_factory(
        UserRole.ENFERMERIA,
        username="nursing-nurse",
    )
