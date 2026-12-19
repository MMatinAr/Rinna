from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    phone = models.CharField(max_length=32, blank=True)
    # Set when sessions are revoked; JWT authentication rejects any token
    # issued at or before this instant (access tokens included).
    tokens_revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # Blank is allowed for staff accounts; a real number may only exist once.
            models.UniqueConstraint(
                fields=["phone"],
                condition=~models.Q(phone=""),
                name="uq_user_phone_nonempty",
            )
        ]

    def __str__(self) -> str:
        return self.get_username()


class Customer(models.Model):
    """Buyer profile of an account; created the first time the user opens a cart."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="customer_profile",
    )
    description = models.TextField(blank=True)
    province = models.CharField(max_length=120, blank=True)
    city = models.CharField(max_length=120, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    default_address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"مشتری {self.user}"
