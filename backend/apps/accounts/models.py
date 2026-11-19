from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.accounts.choices import UserRole
from apps.accounts.managers import UserManager
from apps.core.models import BaseModel


class User(AbstractUser, BaseModel):
    role = models.CharField(max_length=20, choices=UserRole.choices)

    objects = UserManager()

    REQUIRED_FIELDS = []
