from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def validate_roast_date_not_in_future(value):
    if value > timezone.localdate():
        raise ValidationError("تاریخ رست نمی‌تواند بعد از امروز باشد.")


class Roastery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        ACTIVE = "active", "فعال"
        REJECTED = "rejected", "ردشده"
        SUSPENDED = "suspended", "تعلیق‌شده"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_roastery",
    )
    name = models.CharField(max_length=180)
    city = models.CharField(max_length=120, blank=True)
    landline_phone = models.CharField(max_length=32, blank=True)
    mobile_phone = models.CharField(max_length=32, blank=True)
    bio = models.TextField(blank=True)
    slug = models.SlugField(max_length=180, unique=True, allow_unicode=True)
    avatar = models.ImageField(upload_to="roastery-avatars/", blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class RoasteryEmployee(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "مدیر"
        EMPLOYEE = "employee", "کارمند"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="employees"
    )
    # A user may work for exactly one roastery, so the user side is one-to-one.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="roastery_membership",
    )
    role = models.CharField(
        max_length=20, choices=Role.choices, default=Role.EMPLOYEE
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["roastery", "user"],
                name="uq_roastery_employee_membership",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} @ {self.roastery}"


class RoasteryProduct(models.Model):
    class RoastLevel(models.TextChoices):
        LIGHT = "light", "روشن"
        MEDIUM = "medium", "متوسط"
        MEDIUM_DARK = "medium_dark", "متوسط رو به تیره"
        DARK = "dark", "تیره"

    class PublicationStatus(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PUBLISHED = "published", "منتشرشده"
        ARCHIVED = "archived", "بایگانی‌شده"

    class OriginType(models.TextChoices):
        SINGLE_ORIGIN = "single_origin", "تک‌خاستگاه"
        BLEND = "blend", "ترکیبی"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=180)
    # NULL keeps several code-less products legal inside the unique pair.
    product_code = models.CharField(max_length=80, null=True, blank=True)
    coffee_type = models.CharField(max_length=100, blank=True)
    roast_level = models.CharField(max_length=20, choices=RoastLevel.choices, blank=True)
    roasted_at = models.DateField(
        null=True,
        blank=True,
        validators=[validate_roast_date_not_in_future],
    )
    description = models.TextField(blank=True)
    publication_status = models.CharField(
        max_length=20,
        choices=PublicationStatus.choices,
        default=PublicationStatus.DRAFT,
    )
    origin_type = models.CharField(
        max_length=20,
        choices=OriginType.choices,
        blank=True,
        help_text="تک‌خاستگاه یا ترکیبی از دانه‌های چند خاستگاه یا گونه.",
    )
    tasting_notes = models.TextField(blank=True)
    brew_recommendation = models.TextField(blank=True)
    origin = models.CharField(
        max_length=180,
        blank=True,
        help_text="محل جغرافیایی برداشت دانه؛ مثلاً کشور یا منطقه.",
    )
    processing_method = models.CharField(max_length=180, blank=True)
    image = models.ImageField(upload_to="roastery-products/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["roastery", "product_code"],
                name="uq_roastery_product_code",
            ),
            models.CheckConstraint(
                condition=models.Q(product_code__isnull=True)
                | ~models.Q(product_code=""),
                name="chk_roastery_product_code_not_blank",
            ),
        ]
        indexes = [
            models.Index(
                fields=["roastery", "publication_status"],
                name="idx_roastery_pub_status",
            ),
        ]

    def save(self, *args, **kwargs):
        self.product_code = (self.product_code or "").strip() or None
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class RoasteryProductVariant(models.Model):
    class Unit(models.TextChoices):
        GRAM = "gram", "گرم"
        KILOGRAM = "kilogram", "کیلوگرم"
        MILLILITER = "milliliter", "میلی‌لیتر"
        LITER = "liter", "لیتر"

    roastery_product = models.ForeignKey(
        RoasteryProduct, on_delete=models.PROTECT, related_name="variants"
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit = models.CharField(max_length=20, choices=Unit.choices, default=Unit.GRAM)
    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["unit", "quantity"]
        constraints = [
            models.UniqueConstraint(
                fields=["roastery_product", "quantity", "unit"],
                name="uq_product_package_size",
            ),
            models.CheckConstraint(
                # save() converts kilogram and liter, so only base units reach the database.
                condition=models.Q(unit__in=["gram", "milliliter"]),
                name="chk_roastery_variant_base_unit",
            ),
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="chk_roastery_variant_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(stock_quantity__gte=0),
                name="chk_roastery_variant_stock_nonnegative",
            ),
        ]

    def save(self, *args, **kwargs):
        self.quantity, self.unit = to_base_unit(self.quantity, self.unit)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.roastery_product} — {self.quantity} {self.get_unit_display()}"


def to_base_unit(quantity, unit):
    """Kilogram and liter are accepted as input but stored in grams and milliliters,
    so one package size cannot be saved twice under two units."""
    if unit == RoasteryProductVariant.Unit.KILOGRAM:
        return quantity * 1000, RoasteryProductVariant.Unit.GRAM
    if unit == RoasteryProductVariant.Unit.LITER:
        return quantity * 1000, RoasteryProductVariant.Unit.MILLILITER
    return quantity, unit


class RoasteryShippingMethod(models.Model):
    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="shipping_methods"
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    shipping_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    estimated_delivery = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(shipping_cost__gte=0),
                name="chk_roastery_shipping_cost_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return self.name
