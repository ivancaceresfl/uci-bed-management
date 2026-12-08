import pytest

from apps.accounts.models import User


@pytest.fixture
def notification_user_factory(db):
    def create_user(role, username=None, **extra_fields):
        username = username or f"notifications-{role}"
        return User.objects.create_user(
            username=username,
            password="Secure-test-password-42!",
            role=role,
            **extra_fields,
        )

    return create_user
