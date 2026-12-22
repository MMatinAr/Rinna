from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.accounts.models import Customer


def validate_roast_date_not_in_future(value):
    if value > timezone.localdate():
        raise ValidationError("تاریخ رست نمی‌تواند بعد از امروز باشد.")


class Roastery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        ACTIVE = "active", "فعال"
        REJECTED = "rejected", "ردشده"
        SUSPENDED = "suspended", "تعلیق‌شده"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_roasteries",
    )
    name = models.CharField(max_length=180)
    city = models.CharField(max_length=120, blank=True)
    province = models.CharField(max_length=120, blank=True)
    address_text = models.TextField(blank=True)
    landline_phone = models.CharField(max_length=32, blank=True)
    mobile_phone = models.CharField(max_length=32, default="")
    instagram_url = models.URLField(
        "صفحه اینستاگرام", max_length=500, blank=True, default=""
    )
    website_url = models.URLField(
        "وب‌سایت", max_length=500, blank=True, default=""
    )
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
    # A user may own or work for several roasteries, so the user side is many-to-one.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="roastery_memberships",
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

    class CoffeeType(models.TextChoices):
        ARABICA = "arabica", "عربیکا"
        ROBUSTA = "robusta", "روبوستا"
        BLEND = "blend", "ترکیبی (عربیکا و روبوستا)"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=180)
    # NULL keeps several code-less products legal inside the unique pair.
    product_code = models.CharField(max_length=80, null=True, blank=True)
    coffee_type = models.CharField(
        max_length=20,
        choices=CoffeeType.choices,
        blank=True,
        help_text="نوع دانهٔ قهوه؛ عربیکا، روبوستا یا ترکیبی.",
    )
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
    catalog_item = models.ForeignKey("commerce.CatalogItem", on_delete=models.PROTECT, null=True, blank=True, related_name="roastery_variants")
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit = models.CharField(max_length=20, choices=Unit.choices, default=Unit.GRAM)
    # The package size as the owner entered it (e.g. 1 kilogram) so display
    # keeps the chosen unit while stock and pricing use the base unit.
    display_quantity = models.PositiveIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1)]
    )
    display_unit = models.CharField(max_length=20, choices=Unit.choices, blank=True)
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
        raw_quantity, raw_unit = self.quantity, self.unit
        self.quantity, self.unit = to_base_unit(raw_quantity, raw_unit)
        update_fields = kwargs.get("update_fields")
        size_changed = self._state.adding or update_fields is None or bool(
            {"quantity", "unit"} & set(update_fields or ())
        )
        large_units = (self.Unit.KILOGRAM, self.Unit.LITER)
        if raw_unit in large_units:
            self.display_quantity, self.display_unit = raw_quantity, raw_unit
        elif (
            self.display_quantity
            and self.display_unit in large_units
            and to_base_unit(self.display_quantity, self.display_unit)
            == (self.quantity, self.unit)
        ):
            # Keep an explicitly preserved unit such as the "1 kilogram"
            # entered through the API instead of rewriting it to grams.
            pass
        elif size_changed or not self.display_quantity or not self.display_unit:
            self.display_quantity, self.display_unit = raw_quantity, raw_unit
        if update_fields is not None and {"quantity", "unit"} & set(update_fields):
            kwargs["update_fields"] = set(update_fields) | {
                "display_quantity",
                "display_unit",
            }
        super().save(*args, **kwargs)

    def package_size_display(self) -> str:
        quantity = self.display_quantity or self.quantity
        unit = self.display_unit or self.unit
        return f"{quantity} {self.Unit(unit).label}"

    def __str__(self) -> str:
        return f"{self.roastery_product} — {self.package_size_display()}"


def to_base_unit(quantity, unit):
    """Kilogram and liter are accepted as input but stored in grams and milliliters,
    so one package size cannot be saved twice under two units."""
    if unit == RoasteryProductVariant.Unit.KILOGRAM:
        return quantity * 1000, RoasteryProductVariant.Unit.GRAM
    if unit == RoasteryProductVariant.Unit.LITER:
        return quantity * 1000, RoasteryProductVariant.Unit.MILLILITER
    return quantity, unit


class RoasteryShippingMethod(models.Model):
    class MethodType(models.TextChoices):
        COURIER = "courier", "پیک"
        POST = "post", "پست"
        PICKUP = "pickup", "تحویل حضوری"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="shipping_methods"
    )
    name = models.CharField(max_length=120)
    method_type = models.CharField(
        max_length=20, choices=MethodType.choices, default=MethodType.COURIER
    )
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


class RoasteryPartnershipRequest(models.Model):
    """A roastery's application to join; no tenant exists until it is approved."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"

    roastery_name = models.CharField(max_length=180)
    manager_full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    city = models.CharField(max_length=120)
    # Nullable only for requests created before sign-in was required.
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_partnership_requests",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    roastery = models.ForeignKey(
        Roastery,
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
        related_name="reviewed_partnership_requests",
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
                # approval, the roastery it created.
                condition=(
                    models.Q(
                        status="pending",
                        roastery__isnull=True,
                        reviewed_by__isnull=True,
                        reviewed_at__isnull=True,
                    )
                    | models.Q(
                        status="rejected",
                        roastery__isnull=True,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                    | models.Q(
                        status="approved",
                        roastery__isnull=False,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                ),
                name="chk_partnership_request_decision_state",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "created_at"],
                name="idx_partnership_status_created",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.roastery_name} — {self.get_status_display()}"


class RoasteryCart(models.Model):
    """One active cart per roastery and buyer (personal customer or cafe)."""

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        CONVERTED = "converted", "تبدیل‌شده به سفارش"
        ABANDONED = "abandoned", "رهاشده"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="carts"
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_carts",
    )
    cafe = models.ForeignKey(
        "cafes.Cafe",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_carts",
    )
    created_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_roastery_carts",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["roastery", "customer"],
                condition=models.Q(status="active", customer__isnull=False),
                name="uq_active_cart_per_roastery_customer",
            ),
            models.UniqueConstraint(
                fields=["roastery", "cafe"],
                condition=models.Q(status="active", cafe__isnull=False),
                name="uq_active_cart_roastery_cafe",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(customer__isnull=False, cafe__isnull=True)
                    | models.Q(customer__isnull=True, cafe__isnull=False)
                ),
                name="chk_rcart_buyer_xor",
            ),
        ]

    def __str__(self) -> str:
        buyer = self.cafe or self.customer
        return f"سبد {self.roastery} — {buyer}"


class RoasteryCartItem(models.Model):
    cart = models.ForeignKey(
        RoasteryCart, on_delete=models.CASCADE, related_name="items"
    )
    roastery_product_variant = models.ForeignKey(
        RoasteryProductVariant, on_delete=models.PROTECT, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # The price when the item was added; the order re-validates it at checkout.
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "roastery_product_variant"],
                name="uq_roastery_cart_variant",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_roastery_cart_item_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0),
                name="chk_roastery_cart_item_price_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.roastery_product_variant} × {self.quantity}"


class RoasteryWishlistItem(models.Model):
    """A published product saved by a buyer (personal customer or cafe)."""

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="roastery_wishlist_items",
    )
    cafe = models.ForeignKey(
        "cafes.Cafe",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="roastery_wishlist_items",
    )
    roastery_product = models.ForeignKey(
        RoasteryProduct, on_delete=models.CASCADE, related_name="wishlist_items"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "roastery_product"],
                condition=models.Q(customer__isnull=False),
                name="uq_wishlist_per_customer_product",
            ),
            models.UniqueConstraint(
                fields=["cafe", "roastery_product"],
                condition=models.Q(cafe__isnull=False),
                name="uq_wishlist_per_cafe_product",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(customer__isnull=False, cafe__isnull=True)
                    | models.Q(customer__isnull=True, cafe__isnull=False)
                ),
                name="chk_wishlist_buyer_xor",
            ),
        ]

    def __str__(self) -> str:
        buyer = self.cafe or self.customer
        return f"علاقه‌مندی {self.roastery_product} — {buyer}"


class RoasteryPurchaseOrder(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "registered", "ثبت‌شده"
        PROCESSING = "processing", "در حال آماده‌سازی"
        SHIPPED = "shipped", "ارسال‌شده"
        DELIVERED = "delivered", "تحویل‌شده"
        CANCELLED = "cancelled", "لغوشده"

    class PaymentMethod(models.TextChoices):
        CASH_ON_DELIVERY = "cash-on-delivery", "پرداخت در محل"
        ONLINE = "online", "پرداخت آنلاین"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "پرداخت‌نشده"
        PAID = "paid", "پرداخت‌شده"
        REFUNDED = "refunded", "بازپرداخت‌شده"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="purchase_orders"
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_purchase_orders",
    )
    cafe = models.ForeignKey(
        "cafes.Cafe",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_purchase_orders",
    )
    created_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_roastery_purchase_orders",
    )
    order_number = models.CharField(max_length=60)
    shipping_method = models.ForeignKey(
        RoasteryShippingMethod, on_delete=models.PROTECT, related_name="purchase_orders"
    )
    shipping_method_name = models.CharField(max_length=120, blank=True)
    shipping_method_type = models.CharField(
        max_length=20, choices=RoasteryShippingMethod.MethodType.choices, blank=True
    )
    shipping_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    recipient_name = models.CharField(max_length=180, blank=True)
    recipient_phone = models.CharField(max_length=32, blank=True)
    province = models.CharField(max_length=120)
    city = models.CharField(max_length=120)
    postal_code = models.CharField(max_length=20, blank=True)
    delivery_address = models.TextField()
    order_status = models.CharField(
        max_length=40, choices=Status.choices, default=Status.REGISTERED
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    payment_method = models.CharField(
        max_length=40,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH_ON_DELIVERY,
    )
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    notes = models.TextField(blank=True)
    inventory_deducted_at = models.DateTimeField(null=True, blank=True)
    inventory_returned_at = models.DateTimeField(null=True, blank=True)
    purchase_receipt = models.OneToOneField(
        "cafes.PurchaseReceipt",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_order",
    )
    received_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="received_roastery_orders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["roastery", "order_number"],
                name="uq_roastery_order_number",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(shipping_cost__gte=0)
                    & models.Q(subtotal__gte=0)
                    & models.Q(total_price__gte=0)
                ),
                name="chk_roastery_order_amounts_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(customer__isnull=False, cafe__isnull=True)
                    | models.Q(customer__isnull=True, cafe__isnull=False)
                ),
                name="chk_rorder_buyer_xor",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.order_number} — {self.roastery}"


class RoasteryPurchaseOrderItem(models.Model):
    order = models.ForeignKey(
        RoasteryPurchaseOrder, on_delete=models.CASCADE, related_name="items"
    )
    roastery_product_variant = models.ForeignKey(
        RoasteryProductVariant, on_delete=models.PROTECT, related_name="order_items"
    )
    product_name = models.CharField(max_length=180)
    package_size = models.CharField(max_length=80)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_roastery_order_item_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0) & models.Q(total_price__gte=0),
                name="chk_roastery_order_item_amounts_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product_name} — {self.package_size} × {self.quantity}"


class RoasteryProductReview(models.Model):
    """One buyer's rating and comment on a product they received."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"

    # A review describes its product, so it cannot outlive it.
    roastery_product = models.ForeignKey(
        RoasteryProduct, on_delete=models.CASCADE, related_name="reviews"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="roastery_product_reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    reply = models.TextField(blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["roastery_product", "user"],
                name="uq_product_review_user",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1) & models.Q(rating__lte=5),
                name="chk_roastery_review_rating_range",
            ),
            models.CheckConstraint(
                condition=models.Q(reply="", replied_at__isnull=True)
                | (~models.Q(reply="") & models.Q(replied_at__isnull=False)),
                name="chk_roastery_review_reply_state",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.roastery_product} — {self.rating} از ۵"


class RoasteryInventoryMovement(models.Model):
    """Immutable ledger of every stock change on a roastery package variant."""

    class Type(models.TextChoices):
        OPENING = "opening", "موجودی اولیه"
        ADJUSTMENT = "adjustment", "اصلاح موجودی"
        SALE = "sale", "فروش سفارش"
        CANCEL_RETURN = "cancel_return", "برگشت لغو سفارش"

    roastery = models.ForeignKey(
        Roastery, on_delete=models.PROTECT, related_name="inventory_movements"
    )
    variant = models.ForeignKey(
        RoasteryProductVariant, on_delete=models.PROTECT, related_name="movements"
    )
    movement_type = models.CharField(max_length=20, choices=Type.choices)
    quantity_delta = models.IntegerField()
    stock_after = models.PositiveIntegerField()
    order = models.ForeignKey(
        RoasteryPurchaseOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inventory_movements",
    )
    reference = models.CharField(max_length=80, blank=True)
    note = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="roastery_inventory_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(quantity_delta=0),
                name="chk_roastery_movement_nonzero",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.variant} — {self.get_movement_type_display()} ({self.quantity_delta})"


from apps.upload_cleanup import register_image_cleanup as _register_image_cleanup

_register_image_cleanup(Roastery, ["avatar"])
_register_image_cleanup(RoasteryProduct, ["image"])

