from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.text import slugify


class Manufacturer(models.Model):
    """A manufacturer tenant scoped by its owner and memberships."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_manufacturers",
    )
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=180, unique=True, allow_unicode=True, blank=True)
    city = models.CharField(max_length=120, blank=True)
    province = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=True) or "manufacturer"
            candidate = base[:180]
            counter = 1
            while Manufacturer.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                suffix = f"-{counter}"
                candidate = f"{base[: 180 - len(suffix)]}{suffix}"
                counter += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class ManufacturerMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "مالک"
        STAFF = "staff", "کارمند"

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.CASCADE, related_name="members"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="manufacturer_memberships",
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STAFF)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "user"], name="uq_manufacturer_member"
            )
        ]

    def __str__(self) -> str:
        return f"{self.manufacturer} - {self.user}"


class ManufacturerDistributor(models.Model):
    """A distributor company authorised in one manufacturer's network."""

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.CASCADE, related_name="distributor_links"
    )
    distributor = models.ForeignKey(
        "commerce.Distributor",
        on_delete=models.PROTECT,
        related_name="manufacturer_links",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["distributor__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "distributor"],
                name="uq_manufacturer_distributor",
            )
        ]

    def __str__(self) -> str:
        return f"{self.manufacturer} - {self.distributor}"


class ManufacturerRegion(models.Model):
    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.CASCADE, related_name="regions"
    )
    name = models.CharField(max_length=150)
    city = models.CharField(max_length=120, blank=True)
    province = models.CharField(max_length=120, blank=True)
    distributors = models.ManyToManyField(
        "commerce.Distributor",
        related_name="manufacturer_regions",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["province", "city", "name"]

    def __str__(self) -> str:
        return self.name


class ManufacturerCatalogProduct(models.Model):
    class Currency(models.TextChoices):
        IRR = "IRR", "ریال"
        IRT = "IRT", "تومان"

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"
        NEEDS_REVIEW = "needs_review", "نیازمند بررسی"

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.CASCADE, related_name="catalog_products"
    )
    name = models.CharField(max_length=200)
    barcode = models.CharField(max_length=64, blank=True)
    category = models.ForeignKey(
        "marketplace.Category",
        on_delete=models.PROTECT,
        related_name="manufacturer_products",
    )
    packaging = models.CharField(max_length=150)
    base_price = models.PositiveBigIntegerField(
        default=0, help_text="Official base price in the currency field (default Toman)"
    )
    currency = models.CharField(
        max_length=3, choices=Currency.choices, default=Currency.IRT
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "barcode"],
                condition=~Q(barcode=""),
                name="uq_manufacturer_product_barcode",
            )
        ]

    def __str__(self) -> str:
        return self.name


class ManufacturerPriceList(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "زمان‌بندی‌شده"
        ACTIVE = "active", "فعال"
        ARCHIVED = "archived", "آرشیوشده"

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.CASCADE, related_name="price_lists"
    )
    version = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.SCHEDULED
    )
    effective_from = models.DateField()
    effective_until = models.DateField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "version"],
                name="uq_manufacturer_price_list_version",
            ),
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True)
                | Q(effective_until__gte=F("effective_from")),
                name="chk_manufacturer_price_list_dates",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.manufacturer} v{self.version}"


class ManufacturerPriceListItem(models.Model):
    price_list = models.ForeignKey(
        ManufacturerPriceList, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        ManufacturerCatalogProduct,
        on_delete=models.PROTECT,
        related_name="price_list_items",
    )
    base_price = models.PositiveBigIntegerField()
    currency = models.CharField(
        max_length=3,
        choices=ManufacturerCatalogProduct.Currency.choices,
        default=ManufacturerCatalogProduct.Currency.IRT,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["price_list", "product"],
                name="uq_manufacturer_price_list_item",
            )
        ]

    def __str__(self) -> str:
        return f"{self.price_list} - {self.product}"


class Invitation(models.Model):
    class TargetType(models.TextChoices):
        DISTRIBUTOR = "distributor", "پخش‌کننده"
        BUSINESS_OWNER = "business-owner", "صاحب کسب‌وکار"

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.CASCADE, related_name="invitations"
    )
    target_type = models.CharField(max_length=30, choices=TargetType.choices)
    target_id = models.CharField(max_length=120)
    target_name = models.CharField(max_length=180, blank=True)
    role = models.CharField(max_length=40, blank=True)
    token_hash = models.CharField(max_length=64, unique=True)
    max_uses = models.PositiveIntegerField(default=1)
    use_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_manufacturer_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def status(self) -> str:
        if self.revoked_at is not None:
            return "revoked"
        if self.used_at is not None or self.use_count >= self.max_uses:
            return "used"
        if self.expires_at <= timezone.now():
            return "expired"
        return "pending"

    def __str__(self) -> str:
        return f"{self.target_type}:{self.target_id}"
