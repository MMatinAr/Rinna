from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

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
    # Sales tax rate (percent) included in product prices; 0 means no tax.
    tax_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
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
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tax_rate__gte=0, tax_rate__lte=100),
                name="chk_cafe_tax_rate_range",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class DigitalMenuSettings(models.Model):
    class Theme(models.TextChoices):
        MINIMAL = "minimal", "مینیمال"
        CLASSIC = "classic", "کلاسیک"
        MODERN = "modern", "مدرن"
        EDITORIAL = "editorial", "مجله‌ای"

    class Appearance(models.TextChoices):
        LIGHT = "light", "روشن"
        DARK = "dark", "تاریک"
        SYSTEM = "system", "هماهنگ با دستگاه"

    class QrMode(models.TextChoices):
        SINGLE = "single", "QR عمومی کافه"
        PER_TABLE = "per_table", "QR اختصاصی هر میز"

    class QrColorMode(models.TextChoices):
        BLACK = "black", "مشکی"
        BRAND = "brand", "رنگ سازمانی"
        CUSTOM = "custom", "رنگ دلخواه"

    class QrBackgroundMode(models.TextChoices):
        TRANSPARENT = "transparent", "شفاف"
        BLACK = "black", "مشکی"
        WHITE = "white", "سفید"
        BRAND = "brand", "رنگ سازمانی"
        CUSTOM = "custom", "رنگ دلخواه"

    cafe = models.OneToOneField(
        Cafe, on_delete=models.CASCADE, related_name="digital_menu_settings"
    )
    active_publication = models.ForeignKey(
        "DigitalMenuPublication",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_for_settings",
    )
    theme = models.CharField(max_length=20, choices=Theme.choices, default=Theme.MINIMAL)
    appearance = models.CharField(max_length=20, choices=Appearance.choices, default=Appearance.LIGHT)
    show_images = models.BooleanField(default=False)
    show_prices = models.BooleanField(default=True)
    show_unavailable = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)
    ordering_enabled = models.BooleanField(default=False)
    qr_mode = models.CharField(max_length=20, choices=QrMode.choices, default=QrMode.SINGLE)
    require_table_number = models.BooleanField(default=True)
    qr_color_mode = models.CharField(max_length=20, choices=QrColorMode.choices, default=QrColorMode.BRAND)
    qr_custom_color = models.CharField(max_length=7, default="#202020", validators=[HEX_COLOR_VALIDATOR])
    qr_background_mode = models.CharField(max_length=20, choices=QrBackgroundMode.choices, default=QrBackgroundMode.WHITE)
    qr_custom_background = models.CharField(max_length=7, default="#ffffff", validators=[HEX_COLOR_VALIDATOR])
    complementary_color = models.CharField(max_length=7, default="#c9a66b", validators=[HEX_COLOR_VALIDATOR])
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"تنظیمات منوی دیجیتال {self.cafe}"



class DigitalMenuPublication(models.Model):
    """An immutable snapshot of one cafe's published digital menu."""

    cafe = models.ForeignKey(
        Cafe, on_delete=models.CASCADE, related_name="digital_menu_publications"
    )
    version = models.PositiveIntegerField()
    published_at = models.DateTimeField(default=timezone.now)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_digital_menus",
    )
    note = models.TextField(blank=True)
    snapshot = models.JSONField(default=dict, blank=True)
    scan_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "version"],
                name="uq_digital_menu_publication_version",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — v{self.version}"


class CafeEmployee(models.Model):
    class Role(models.TextChoices):
        CASHIER = "cashier", "صندوق‌دار"
        MANAGER = "manager", "مدیر"
        EMPLOYEE = "employee", "کارمند"
        ACCOUNTANT = "accountant", "حسابدار"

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


class CafeEmployeeInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پذیرش"
        ACCEPTED = "accepted", "پذیرفته‌شده"
        REVOKED = "revoked", "لغوشده"
        EXPIRED = "expired", "منقضی‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="employee_invitations")
    membership = models.ForeignKey(CafeEmployee, on_delete=models.CASCADE, related_name="invitations")
    token_hash = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="created_cafe_employee_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["membership"], condition=Q(status="pending"),
                name="uq_pending_invitation_per_membership",
            ),
        ]

    def __str__(self):
        return f"دعوت {self.membership} — {self.get_status_display()}"


class CafeEmployeeActivity(models.Model):
    class Action(models.TextChoices):
        INVITED = "invited", "دعوت شد"
        INVITATION_RESENT = "invitation_resent", "ارسال مجدد دعوت"
        INVITATION_ACCEPTED = "invitation_accepted", "پذیرش دعوت"
        ROLE_CHANGED = "role_changed", "تغییر نقش"
        DEACTIVATED = "deactivated", "غیرفعال شد"
        REACTIVATED = "reactivated", "فعال شد"
        REMOVED = "removed", "حذف دسترسی"
        SESSIONS_REVOKED = "sessions_revoked", "ابطال نشست‌ها"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="employee_activities")
    membership = models.ForeignKey(CafeEmployee, on_delete=models.PROTECT, related_name="activities")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="cafe_employee_activities",
    )
    action = models.CharField(max_length=30, choices=Action.choices)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.membership} — {self.get_action_display()}"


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
    # Nullable only for requests created before sign-in was required.
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cafe_partnership_requests",
    )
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
    sort_order = models.IntegerField(default=0)
    # Incremented on every recipe change so invoice lines can snapshot it.
    recipe_version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "id"]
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
    # Incremented on every recipe change so invoice lines can snapshot it.
    recipe_version = models.PositiveIntegerField(default=1)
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


class CompanionGroup(models.Model):
    """A group of addons with a selection cap for companion choices."""

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="companion_groups"
    )
    name = models.CharField(max_length=150)
    min_select = models.PositiveSmallIntegerField(default=0)
    max_select = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "name"],
                name="uq_companion_group_name_per_cafe",
            ),
            models.CheckConstraint(
                condition=models.Q(max_select__gte=1),
                name="chk_companion_group_max_select_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(min_select__lte=models.F("max_select")),
                name="chk_companion_group_min_lte_max",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — {self.name}"


class CompanionGroupOption(models.Model):
    """An addon that can be chosen as an option of a companion group."""

    group = models.ForeignKey(
        CompanionGroup, on_delete=models.CASCADE, related_name="options"
    )
    addon = models.ForeignKey(
        Addon, on_delete=models.CASCADE, related_name="companion_group_options"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["group", "addon"],
                name="uq_companion_group_option",
            )
        ]

    def __str__(self) -> str:
        return f"{self.group} + {self.addon}"


class CafeProductCompanionGroup(models.Model):
    """Which companion groups apply to which menu product."""

    cafe_product = models.ForeignKey(
        CafeProduct, on_delete=models.CASCADE, related_name="companion_group_links"
    )
    group = models.ForeignKey(
        CompanionGroup, on_delete=models.CASCADE, related_name="product_links"
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe_product", "group"],
                name="uq_cafe_product_companion_group",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe_product} + {self.group}"


class CafeCart(models.Model):
    """One guest cart; each phone starts its own and keeps the session token."""

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        CONVERTED = "converted", "تبدیل‌شده به سفارش"
        ABANDONED = "abandoned", "رها‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="carts")
    table = models.ForeignKey(
        CafeTable, on_delete=models.PROTECT, related_name="carts"
    )
    session_token = models.UUIDField(default=uuid4, unique=True, editable=False)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"سبد کافه {self.cafe.name}"


class CafeCartItem(models.Model):
    """One line of a guest cart; a product with its chosen addons."""

    cart = models.ForeignKey(
        CafeCart, on_delete=models.CASCADE, related_name="items"
    )
    cafe_product = models.ForeignKey(
        CafeProduct, on_delete=models.PROTECT, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField()
    # Price of one unit together with its addons at the time it was added.
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_cafe_cart_item_quantity_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cafe_product} × {self.quantity}"


class CafeCartItemAddon(models.Model):
    """An addon chosen for one cart line, at the price of that moment."""

    cart_item = models.ForeignKey(
        CafeCartItem, on_delete=models.CASCADE, related_name="addons"
    )
    addon = models.ForeignKey(
        Addon, on_delete=models.PROTECT, related_name="cart_item_addons"
    )
    price = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cart_item", "addon"],
                name="uq_cafe_cart_item_addon",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cart_item} + {self.addon}"


class CafeOrder(models.Model):
    """A guest order of one table; each order stands on its own."""

    class Status(models.TextChoices):
        PENDING_APPROVAL = "pending_approval", "در انتظار تأیید صندوق"
        REGISTERED = "registered", "تأییدشده"
        PREPARING = "preparing", "در حال آماده‌سازی"
        SERVED = "served", "سروشده"
        CANCELLED = "cancelled", "لغوشده"
        REJECTED = "rejected", "ردشده"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "پرداخت‌نشده"
        PAID = "paid", "پرداخت‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="orders")
    shift = models.ForeignKey(
        "CafeShift",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="orders",
    )
    table = models.ForeignKey(
        CafeTable,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="orders",
    )
    # Copied from the cart so the guest can follow the order later.
    session_token = models.UUIDField(db_index=True)
    order_number = models.CharField(max_length=60)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING_APPROVAL
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    notes = models.TextField(blank=True)
    inventory_deducted_at = models.DateTimeField(null=True, blank=True)
    inventory_returned_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "order_number"],
                name="uq_cafe_order_number",
            ),
            models.CheckConstraint(
                condition=models.Q(subtotal__gte=0, total_price__gte=0),
                name="chk_cafe_order_totals_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.order_number} — {self.get_status_display()}"


class CafeOrderItem(models.Model):
    """One line of an order; name and price are snapshots."""

    order = models.ForeignKey(
        CafeOrder, on_delete=models.CASCADE, related_name="items"
    )
    cafe_product = models.ForeignKey(
        CafeProduct, on_delete=models.PROTECT, related_name="order_items"
    )
    product_title = models.CharField(max_length=180)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    quantity = models.PositiveIntegerField()
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_cafe_order_item_quantity_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product_title} × {self.quantity}"


class CafeInvoice(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "در انتظار پرداخت"
        PAID = "paid", "پرداخت‌شده"
        CANCELLED = "cancelled", "لغوشده"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "نقدی"
        CARD = "card", "کارت‌خوان"
        CARD_TO_CARD = "card_to_card", "کارت‌به‌کارت"
        ONLINE = "online", "آنلاین"

    class DiscountType(models.TextChoices):
        NONE = "none", "بدون تخفیف"
        PERCENT = "percent", "درصدی"
        AMOUNT = "amount", "مبلغ ثابت"

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name="invoices")
    # Manual POS invoices have no linked guest order; guest orders keep one invoice.
    order = models.OneToOneField(
        CafeOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoice",
    )
    shift = models.ForeignKey(
        "CafeShift",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoices",
    )
    invoice_number = models.CharField(max_length=32, unique=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.PENDING_PAYMENT
    )
    payment_method = models.CharField(
        max_length=24, choices=PaymentMethod.choices, default=PaymentMethod.CASH
    )
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_type = models.CharField(
        max_length=16, choices=DiscountType.choices, default=DiscountType.NONE
    )
    discount_value = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    # Server-calculated discount and tax are stored as snapshots of the sale.
    discount_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    tax_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    total_price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_cafe_invoices",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_cafe_invoices",
    )
    cancel_reason = models.TextField(blank=True)
    inventory_deducted_at = models.DateTimeField(null=True, blank=True)
    inventory_returned_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(subtotal__gte=0)
                    & models.Q(total_price__gte=0)
                    & models.Q(discount_value__gte=0)
                    & models.Q(discount_total__gte=0)
                    & models.Q(tax_total__gte=0)
                ),
                name="chk_cafe_invoice_totals_nonneg",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(discount_type="percent")
                    | models.Q(discount_value__lte=100)
                ),
                name="chk_cafe_invoice_discount_percent_range",
            ),
        ]

    def __str__(self) -> str:
        return self.invoice_number


class CafeInvoiceItem(models.Model):
    """One snapshot line of a POS invoice, either from an order or manual sale."""

    invoice = models.ForeignKey(
        CafeInvoice, on_delete=models.CASCADE, related_name="items"
    )
    order_item = models.OneToOneField(
        CafeOrderItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoice_item",
    )
    cafe_product = models.ForeignKey(
        CafeProduct, on_delete=models.PROTECT, related_name="invoice_items"
    )
    product_title = models.CharField(max_length=180)
    # Sale-time unit price including addons; later menu edits never change it.
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    quantity = models.PositiveIntegerField()
    refunded_quantity = models.PositiveIntegerField(default=0)
    # Recipe version of the product at the moment the line was snapshotted.
    recipe_version = models.PositiveIntegerField(default=1)
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_cafe_invoice_item_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gte=0),
                name="chk_cafe_invoice_item_total_nonneg",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(refunded_quantity__gte=0)
                    & models.Q(refunded_quantity__lte=models.F("quantity"))
                ),
                name="chk_cafe_invoice_item_refunded_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product_title} × {self.quantity}"


class CafeInvoiceItemAddon(models.Model):
    """An addon snapshot on one invoice line."""

    invoice_item = models.ForeignKey(
        CafeInvoiceItem, on_delete=models.CASCADE, related_name="addons"
    )
    addon = models.ForeignKey(
        Addon, on_delete=models.PROTECT, related_name="invoice_item_addons"
    )
    addon_title = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=14, decimal_places=2)
    # Recipe version of the addon at the moment the line was snapshotted.
    recipe_version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice_item", "addon"],
                name="uq_cafe_invoice_item_addon",
            )
        ]

    def __str__(self) -> str:
        return f"{self.invoice_item} + {self.addon_title}"


class CafeInvoiceItemIngredient(models.Model):
    """Recipe consumption snapshot for one invoice line at stock-deduction time."""

    invoice_item = models.ForeignKey(
        CafeInvoiceItem, on_delete=models.CASCADE, related_name="ingredient_snapshots"
    )
    ingredient = models.ForeignKey(
        "Ingredient", on_delete=models.PROTECT, related_name="invoice_item_snapshots"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    # Weighted-average cost of the ingredient at stock-deduction time, frozen
    # so later purchase receipts never change historical COGS.
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice_item", "ingredient"],
                name="uq_cafe_invoice_item_ingredient",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_cafe_invoice_item_ingredient_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="chk_cafe_invoice_item_ingredient_unit_cost_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.invoice_item} ← {self.ingredient} ({self.quantity})"


class CafeInvoiceRefund(models.Model):
    """A full or partial refund document; the original invoice stays untouched."""

    invoice = models.ForeignKey(
        CafeInvoice, on_delete=models.PROTECT, related_name="refunds"
    )
    shift = models.ForeignKey(
        "CafeShift",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="refunds",
    )
    payment_method = models.CharField(
        max_length=24,
        choices=CafeInvoice.PaymentMethod.choices,
        default=CafeInvoice.PaymentMethod.CASH,
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cafe_invoice_refunds",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="chk_cafe_invoice_refund_amount_nonneg",
            )
        ]

    def __str__(self) -> str:
        return f"مرجوعی {self.invoice.invoice_number} — {self.amount}"


class CafeInvoiceRefundItem(models.Model):
    """Refunded quantity and net amount of one invoice line."""

    refund = models.ForeignKey(
        CafeInvoiceRefund, on_delete=models.CASCADE, related_name="items"
    )
    invoice_item = models.ForeignKey(
        CafeInvoiceItem, on_delete=models.PROTECT, related_name="refund_items"
    )
    quantity = models.PositiveIntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_cafe_invoice_refund_item_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="chk_cafe_invoice_refund_item_amount_nonneg",
            ),
        ]


class CafeIdempotencyRecord(models.Model):
    """Stored successful response for an optional Idempotency-Key per cafe."""

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="idempotency_records"
    )
    key = models.CharField(max_length=128)
    action = models.CharField(max_length=64)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cafe_idempotency_records",
    )
    response_status = models.PositiveSmallIntegerField(default=0)
    response_data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "key"],
                name="uq_cafe_idempotency_key",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe}:{self.key}"


class CafeShift(models.Model):
    """A cashier's work shift; closed/finalized shifts are immutable."""

    class Status(models.TextChoices):
        OPEN = "open", "باز"
        CLOSED = "closed", "بسته‌شده"
        FINALIZED = "finalized", "تأیید نهایی‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="shifts")
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cafe_shifts",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN
    )
    register_label = models.CharField(max_length=120, blank=True)
    opening_cash = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    started_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="closed_cafe_shifts",
    )
    counted_cash = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    expected_cash = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    cash_variance = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    card_batch_total = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    card_reference = models.CharField(max_length=120, blank=True)
    transfer_total = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    declaration = models.TextField(blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="finalized_cafe_shifts",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "cashier"],
                condition=models.Q(status="open"),
                name="uq_open_shift_per_cafe_cashier",
            ),
            models.CheckConstraint(
                condition=models.Q(opening_cash__gte=0),
                name="chk_cafe_shift_opening_cash_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"شیفت {self.cashier} — {self.get_status_display()}"


class ExpenseCategory(models.Model):
    """A category for one cafe's operating expenses."""

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="expense_categories"
    )
    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "name"],
                name="uq_expense_category_name_per_cafe",
            )
        ]

    def __str__(self) -> str:
        return self.name


class Expense(models.Model):
    """An operating expense; voided rows stay as a reversing record."""

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        VOIDED = "voided", "ابطال‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="expenses")
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="expenses",
    )
    title = models.CharField(max_length=180)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    spent_at = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_cafe_expenses",
    )
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="voided_cafe_expenses",
    )
    voided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-spent_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="chk_expense_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="voided")
                    | models.Q(voided_at__isnull=False, voided_by__isnull=False)
                ),
                name="chk_expense_void_audit",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} — {self.amount}"


class CafeOrderItemAddon(models.Model):
    """An addon snapshot on one order line."""

    order_item = models.ForeignKey(
        CafeOrderItem, on_delete=models.CASCADE, related_name="addons"
    )
    addon = models.ForeignKey(
        Addon, on_delete=models.PROTECT, related_name="order_item_addons"
    )
    addon_title = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["order_item", "addon"],
                name="uq_cafe_order_item_addon",
            )
        ]

    def __str__(self) -> str:
        return f"{self.order_item} + {self.addon_title}"


class Ingredient(models.Model):
    """A raw material tracked in a cafe's inventory in one fixed base unit."""

    class Unit(models.TextChoices):
        GRAM = "gram", "گرم"
        KILOGRAM = "kilogram", "کیلوگرم"
        MILLILITER = "milliliter", "میلی‌لیتر"
        LITER = "liter", "لیتر"
        PIECE = "piece", "عدد"

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="ingredients"
    )
    name = models.CharField(max_length=150)
    catalog_item = models.ForeignKey("commerce.CatalogItem", on_delete=models.PROTECT, null=True, blank=True, related_name="cafe_ingredients")
    unit = models.CharField(max_length=20, choices=Unit.choices)
    # Allowed to go negative so kitchen preparation is never blocked; low-stock alerts flag it.
    current_stock = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal("0.000")
    )
    low_stock_threshold = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal("0.000")
    )
    # Weighted average of all active purchase receipt lines for this ingredient.
    average_cost = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "name"],
                name="uq_ingredient_name_per_cafe",
            ),
            models.CheckConstraint(
                condition=models.Q(low_stock_threshold__gte=0),
                name="chk_ingredient_low_stock_nonneg",
            ),
            models.CheckConstraint(
                condition=models.Q(average_cost__gte=0),
                name="chk_ingredient_average_cost_nonneg",
            ),
        ]

    @property
    def is_low_stock(self) -> bool:
        return self.current_stock <= self.low_stock_threshold

    def __str__(self) -> str:
        return f"{self.name} ({self.get_unit_display()})"


class ProductRecipeItem(models.Model):
    """Ingredient quantity consumed per unit of a menu product."""

    cafe_product = models.ForeignKey(
        CafeProduct, on_delete=models.CASCADE, related_name="recipe_items"
    )
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.PROTECT, related_name="product_recipe_items"
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe_product", "ingredient"],
                name="uq_product_recipe_ingredient",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_product_recipe_quantity_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cafe_product} ← {self.ingredient} ({self.quantity})"


class AddonRecipeItem(models.Model):
    """Ingredient quantity consumed per unit of a menu addon."""

    addon = models.ForeignKey(
        Addon, on_delete=models.CASCADE, related_name="recipe_items"
    )
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.PROTECT, related_name="addon_recipe_items"
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["addon", "ingredient"],
                name="uq_addon_recipe_ingredient",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="chk_addon_recipe_quantity_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.addon} ← {self.ingredient} ({self.quantity})"


class InventoryTransaction(models.Model):
    """Immutable inventory ledger entry for one ingredient of a cafe."""

    class TransactionType(models.TextChoices):
        PURCHASE = "purchase", "ورود خرید"
        PURCHASE_RETURN = "purchase_return", "بازگشت رسید خرید"
        ORDER_DEDUCTION = "order_deduction", "کسر خودکار سفارش"
        ORDER_RETURN = "order_return", "بازگشت لغو سفارش"
        INVOICE_DEDUCTION = "invoice_deduction", "کسر فروش صندوق"
        REFUND_RETURN = "refund_return", "بازگشت مرجوعی"
        ADJUSTMENT = "adjustment", "اصلاح دستی موجودی"
        WASTE = "waste", "ضایعات"

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="inventory_transactions"
    )
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.PROTECT, related_name="transactions"
    )
    transaction_type = models.CharField(
        max_length=30, choices=TransactionType.choices
    )
    quantity_delta = models.DecimalField(max_digits=14, decimal_places=3)
    balance_after = models.DecimalField(max_digits=14, decimal_places=3)
    order = models.ForeignKey(
        CafeOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inventory_transactions",
    )
    invoice = models.ForeignKey(
        CafeInvoice,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inventory_transactions",
    )
    invoice_item = models.ForeignKey(
        CafeInvoiceItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inventory_transactions",
    )
    refund = models.ForeignKey(
        CafeInvoiceRefund,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inventory_transactions",
    )
    purchase_receipt = models.ForeignKey(
        "PurchaseReceipt",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inventory_transactions",
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cafe_inventory_transactions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(quantity_delta=Decimal("0")),
                name="chk_inv_tx_quantity_nonzero",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.ingredient} ({self.get_transaction_type_display()}: {self.quantity_delta})"


class Supplier(models.Model):
    """A supplier from whom a cafe buys raw materials."""

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="suppliers"
    )
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32, blank=True)
    contact_name = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "name"],
                name="uq_supplier_name_per_cafe",
            )
        ]

    def __str__(self) -> str:
        return self.name


class PurchaseReceipt(models.Model):
    """An atomic stock-receiving document with weighted-average costing."""

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        VOIDED = "voided", "ابطال‌شده"

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="purchase_receipts"
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_receipts",
    )
    receipt_number = models.CharField(max_length=32, unique=True)
    purchased_at = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_purchase_receipts",
    )
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="voided_purchase_receipts",
    )
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-purchased_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_amount__gte=0),
                name="chk_purchase_receipt_total_nonneg",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="voided")
                    | models.Q(voided_at__isnull=False, voided_by__isnull=False)
                ),
                name="chk_purchase_receipt_void_audit",
            ),
        ]

    def __str__(self) -> str:
        return self.receipt_number


class PurchaseReceiptItem(models.Model):
    """One snapshot line of a purchase receipt."""

    receipt = models.ForeignKey(
        PurchaseReceipt, on_delete=models.CASCADE, related_name="items"
    )
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.PROTECT, related_name="purchase_receipt_items"
    )
    ingredient_name = models.CharField(max_length=150)
    unit = models.CharField(max_length=20, choices=Ingredient.Unit.choices)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    rejected_quantity = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal("0")
    )
    discrepancy_note = models.CharField(max_length=240, blank=True)
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    line_total = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["receipt", "ingredient"],
                name="uq_purchase_receipt_ingredient",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0),
                name="chk_purchase_receipt_item_quantity_nonneg",
            ),
            models.CheckConstraint(
                condition=models.Q(rejected_quantity__gte=0),
                name="chk_purchase_receipt_item_rejected_nonneg",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="chk_purchase_receipt_item_unit_cost_nonneg",
            ),
            models.CheckConstraint(
                condition=models.Q(line_total__gte=0),
                name="chk_purchase_receipt_item_total_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.receipt_id} - {self.ingredient_name} ({self.quantity})"


class MenuPriceProposal(models.Model):
    """Price review suggestion for a menu item after an ingredient cost change."""

    class TargetType(models.TextChoices):
        PRODUCT = "product", "محصول"
        ADDON = "addon", "افزودنی"

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        REVIEWED = "reviewed", "بررسی‌شده"
        DISMISSED = "dismissed", "ردشده"

    cafe = models.ForeignKey(
        Cafe, on_delete=models.PROTECT, related_name="menu_price_proposals"
    )
    target_type = models.CharField(max_length=20, choices=TargetType.choices)
    cafe_product = models.ForeignKey(
        CafeProduct,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="price_proposals",
    )
    addon = models.ForeignKey(
        Addon,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="price_proposals",
    )
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.PROTECT, related_name="price_proposals"
    )
    purchase_receipt = models.ForeignKey(
        PurchaseReceipt,
        on_delete=models.PROTECT,
        related_name="price_proposals",
    )
    old_unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    new_unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    old_recipe_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    new_recipe_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    current_price = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    suggested_price = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_menu_price_proposals",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["cafe", "status"], name="idx_menu_price_prop_status")
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(target_type="product", cafe_product__isnull=False, addon__isnull=True)
                    | Q(target_type="addon", cafe_product__isnull=True, addon__isnull=False)
                ),
                name="chk_menu_price_proposal_target",
            ),
            models.CheckConstraint(
                condition=(
                    Q(old_unit_cost__gte=0)
                    & Q(new_unit_cost__gte=0)
                    & Q(old_recipe_cost__gte=0)
                    & Q(new_recipe_cost__gte=0)
                    & Q(current_price__gte=0)
                    & Q(suggested_price__gte=0)
                ),
                name="chk_menu_price_proposal_amounts",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="pending", reviewed_by__isnull=True, reviewed_at__isnull=True)
                    | Q(
                        status__in=["reviewed", "dismissed"],
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                    )
                ),
                name="chk_menu_price_proposal_review_audit",
            ),
            models.UniqueConstraint(
                fields=["cafe", "cafe_product", "ingredient"],
                condition=Q(status="pending", cafe_product__isnull=False),
                name="uq_pending_product_price_proposal",
            ),
            models.UniqueConstraint(
                fields=["cafe", "addon", "ingredient"],
                condition=Q(status="pending", addon__isnull=False),
                name="uq_pending_addon_price_proposal",
            ),
        ]

    def __str__(self) -> str:
        return f"پیشنهاد قیمت {self.ingredient} — {self.get_status_display()}"


class CafePaymentMethod(models.Model):
    """Enable or disable one of the fixed payment methods for a cafe."""

    cafe = models.ForeignKey(
        Cafe, on_delete=models.CASCADE, related_name="payment_methods"
    )
    code = models.CharField(max_length=24, choices=CafeInvoice.PaymentMethod.choices)
    is_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cafe", "code"], name="uq_cafe_payment_method"
            )
        ]

    def __str__(self) -> str:
        return f"{self.cafe} — {self.get_code_display()}"


class CafeOperationalSettings(models.Model):
    """Per-cafe operational policies used by sales and inventory flows."""

    cafe = models.OneToOneField(
        Cafe, on_delete=models.CASCADE, related_name="operational_settings"
    )
    timezone = models.CharField(max_length=64, default="Asia/Tehran")
    allow_negative_stock = models.BooleanField(default=True)
    allow_discounts = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"تنظیمات عملیاتی {self.cafe}"


class RecipeImportJob(models.Model):
    """Staged recipe workbook import; rows are reviewed before they are committed."""

    class Status(models.TextChoices):
        NEEDS_REVIEW = "needs_review", "نیازمند بازبینی"
        VALIDATED = "validated", "اعتبارسنجی‌شده"
        COMMITTED = "committed", "ثبت‌شده"

    cafe = models.ForeignKey(
        Cafe, on_delete=models.CASCADE, related_name="recipe_import_jobs"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recipe_import_jobs",
    )
    original_filename = models.CharField(max_length=255)
    sheet_name = models.CharField(max_length=120, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.NEEDS_REVIEW
    )
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    review_rows = models.PositiveIntegerField(default=0)
    skipped_rows = models.PositiveIntegerField(default=0)
    result = models.JSONField(default=dict, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    committed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["cafe", "status"], name="idx_recipe_import_cafe_status"
            )
        ]

    def __str__(self) -> str:
        return f"ورود رسپی #{self.pk} ({self.original_filename})"


class RecipeImportRow(models.Model):
    """One extracted recipe line; unresolved lines stay for human review."""

    class Status(models.TextChoices):
        VALID = "valid", "معتبر"
        NEEDS_REVIEW = "needs_review", "نیازمند بازبینی"
        DUPLICATE = "duplicate", "تکراری"
        IGNORED = "ignored", "نادیده‌گرفته‌شده"

    job = models.ForeignKey(
        RecipeImportJob, on_delete=models.CASCADE, related_name="rows"
    )
    row_number = models.PositiveIntegerField()
    product_name = models.CharField(max_length=180, blank=True)
    ingredient_name = models.CharField(max_length=180, blank=True)
    quantity = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    yield_quantity = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    yield_unit = models.CharField(max_length=40, blank=True)
    product = models.ForeignKey(
        CafeProduct,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.NEEDS_REVIEW
    )
    errors = models.JSONField(default=list, blank=True)
    # Errors found while reading the cell value (non-numeric, too many decimals);
    # kept apart from lookup errors so PATCH can replace the typed value cleanly.
    input_errors = models.JSONField(default=list, blank=True)
    is_ignored = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["row_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["job", "row_number"],
                name="uq_recipe_import_row_number",
            ),
        ]

    def __str__(self) -> str:
        return f"ردیف {self.row_number}: {self.product_name} ← {self.ingredient_name}"


from apps.upload_cleanup import register_image_cleanup as _register_image_cleanup

_register_image_cleanup(Cafe, ["logo"])
_register_image_cleanup(CafeProduct, ["image"])

