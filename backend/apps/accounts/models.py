from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower


class CustomUser(AbstractUser):
    email = models.EmailField(
        "ایمیل",
        max_length=254,
        blank=True,
        help_text="اختیاری؛ اگر وارد شود باید یکتا باشد.",
    )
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
            ),
            # Email is optional; when present it is stored trimmed and
            # lowercase, and may only exist once regardless of letter case.
            models.UniqueConstraint(
                Lower("email"),
                condition=~models.Q(email=""),
                name="uq_user_email_nonempty",
                violation_error_message="این رایانامه قبلا ثبت شده است.",
            ),
        ]

    def clean(self):
        super().clean()
        email = (self.email or "").strip().lower()
        if email:
            queryset = CustomUser.objects.filter(email__iexact=email)
            if self.pk:
                queryset = queryset.exclude(pk=self.pk)
            if queryset.exists():
                raise ValidationError({"email": "این رایانامه قبلا ثبت شده است."})

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)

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
    birth_date = models.DateField(null=True, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("-90")),
            MaxValueValidator(Decimal("90")),
        ],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("-180")),
            MaxValueValidator(Decimal("180")),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True)
                | models.Q(latitude__gte=-90, latitude__lte=90),
                name="chk_customer_latitude_range",
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__isnull=True)
                | models.Q(longitude__gte=-180, longitude__lte=180),
                name="chk_customer_longitude_range",
            ),
        ]

    def __str__(self) -> str:
        return f"مشتری {self.user}"
