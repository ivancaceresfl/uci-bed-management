import pytest
from django.core.cache import cache

from apps.accounts.models import User


@pytest.fixture(autouse=True)
def clear_cache_between_tests():
    cache.clear()
    yield
    cache.clear()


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
