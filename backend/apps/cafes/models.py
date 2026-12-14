from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

HEX_COLOR_VALIDATOR = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="رنگ باید به شکل #RRGGBB باشد.",
)


class Cafe(models.Model):
    """One cafe branch; it has no owner and is managed through its memberships."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        ACTIVE = "active", "فعال"
        REJECTED = "rejected", "ردشده"
        SUSPENDED = "suspended", "تعلیق‌شده"

    name = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="cafe-logos/", blank=True)
    brand_color = models.CharField(
        max_length=7, blank=True, validators=[HEX_COLOR_VALIDATOR]
    )
    slug = models.SlugField(max_length=180, unique=True, allow_unicode=True)
    address_text = models.TextField(blank=True)
    city = models.CharField(max_length=120, blank=True)
    province = models.CharField(max_length=120, blank=True)
    landline_phone = models.CharField(max_length=32, blank=True)
    mobile_phone = models.CharField(max_length=32, default="")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class CafeEmployee(models.Model):
    class Role(models.TextChoices):
        CASHIER = "cashier", "صندوق‌دار"
        MANAGER = "manager", "مدیر"
        EMPLOYEE = "employee", "کارمند"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="employees")
    # A user may work for several cafes, so the user side is many-to-one.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cafe_memberships",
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
                fields=["cafe", "user"],
                name="uq_cafe_employee_membership",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} @ {self.cafe}"


class CafeTable(models.Model):
    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="tables")
    name = models.CharField(max_length=120, blank=True)
    table_number = models.CharField(max_length=30)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    qr_token = models.UUIDField(default=uuid4, unique=True, editable=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "table_number"],
                name="uq_cafe_table_number",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — میز {self.table_number}"


class CafePartnershipRequest(models.Model):
    """A cafe's application to join; no cafe exists until it is approved."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"

    cafe_name = models.CharField(max_length=180)
    manager_full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    city = models.CharField(max_length=120)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    cafe = models.ForeignKey(
        Cafe,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="partnership_requests",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_cafe_partnership_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                # A decision always carries its reviewer, its time and, for an
                # approval, the cafe it created.
                condition=(
                    models.Q(
                        status="pending",
                        cafe__isnull=True,
                        reviewed_by__isnull=True,
                        reviewed_at__isnull=True,
                    )
                    | models.Q(
                        status="rejected",
                        cafe__isnull=True,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                    | models.Q(
                        status="approved",
                        cafe__isnull=False,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                ),
                name="chk_cafe_partnership_request_decision_state",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "created_at"],
                name="idx_cafe_partnership_status",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cafe_name} — {self.get_status_display()}"


class ProductCategory(models.Model):
    """A menu section of one cafe."""

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="categories")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "name"],
                name="uq_cafe_category_name",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — {self.name}"


class CafeProduct(models.Model):
    """A sellable menu item; it differs from an inventory ingredient."""

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PUBLISHED = "published", "منتشرشده"
        UNAVAILABLE = "unavailable", "موقتاً ناموجود"
        ARCHIVED = "archived", "بایگانی‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="products")
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="products",
    )
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="cafe-products/", blank=True)
    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    status = models.CharField(
        max_length=40, choices=Status.choices, default=Status.DRAFT
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="chk_cafe_product_price_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — {self.name}"


class Addon(models.Model):
    """An optional extra a customer may add to a menu product."""

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="addons")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0"))],
    )
    status = models.CharField(
        max_length=40, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="chk_cafe_addon_price_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — {self.name}"


class CafeProductAddon(models.Model):
    """Which addons may be chosen with which menu product."""

    cafe_product = models.ForeignKey(
        CafeProduct, on_delete=models.CASCADE, related_name="addon_links"
    )
    addon = models.ForeignKey(
        Addon, on_delete=models.CASCADE, related_name="product_links"
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe_product", "addon"],
                name="uq_cafe_product_addon",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe_product} + {self.addon}"
