from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Platform user.

    Roles, cafe membership and manufacturer/distributor tenancy are added in
    later milestones; starting with a custom user model keeps those migrations
    non-destructive.
    """

    phone = models.CharField(max_length=15, blank=True)

    def __str__(self) -> str:
        return self.get_username()
