from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.text import slugify


class CatalogItem(models.Model):
    class Kind(models.TextChoices):
        INGREDIENT = "ingredient", "ماده اولیه"
        PACKAGED = "packaged", "کالای بسته‌بندی"
        EQUIPMENT = "equipment", "تجهیزات"
        OTHER = "other", "سایر"

    class BaseUnit(models.TextChoices):
        GRAM = "gram", "گرم"
        KILOGRAM = "kilogram", "کیلوگرم"
        MILLILITER = "milliliter", "میلی‌لیتر"
        LITER = "liter", "لیتر"
        PIECE = "piece", "عدد"

    name = models.CharField(max_length=180)
    normalized_name = models.CharField(max_length=180, db_index=True, blank=True)
    sku = models.CharField(max_length=80, blank=True, db_index=True)
    barcode = models.CharField(max_length=80, blank=True, db_index=True)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.OTHER)
    category = models.CharField(max_length=100, blank=True)
    base_unit = models.CharField(max_length=24, choices=BaseUnit.choices, default=BaseUnit.PIECE)
    description = models.TextField(blank=True)
    image = models.URLField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["normalized_name", "base_unit"], name="uq_catalog_name_unit"),
            models.UniqueConstraint(fields=["barcode"], condition=~Q(barcode=""), name="uq_catalog_barcode"),
        ]

    def save(self, *args, **kwargs):
        self.normalized_name = " ".join(self.name.casefold().split())
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Distributor(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        ACTIVE = "active", "فعال"
        SUSPENDED = "suspended", "تعلیق‌شده"
        REJECTED = "rejected", "ردشده"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_distributors")
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=180, unique=True, allow_unicode=True)
    city = models.CharField(max_length=120, blank=True)
    province = models.CharField(max_length=120, blank=True)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=32, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)[:180]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class DistributorEmployee(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "مالک"
        SALES = "sales", "فروش"
        WAREHOUSE = "warehouse", "انبار"
        DELIVERY = "delivery", "ارسال"

    distributor = models.ForeignKey(Distributor, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="distributor_memberships")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SALES)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["distributor", "user"], name="uq_distributor_member")]


class DistributorProduct(models.Model):
    distributor = models.ForeignKey(Distributor, on_delete=models.PROTECT, related_name="products")
    catalog_item = models.ForeignKey(CatalogItem, on_delete=models.PROTECT, related_name="distributor_listings")
    sku = models.CharField(max_length=80)
    package_label = models.CharField(max_length=100, blank=True)
    base_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1"))
    price = models.DecimalField(max_digits=14, decimal_places=2)
    stock_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    reserved_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    low_stock_threshold = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    minimum_order_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1"))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["catalog_item__name"]
        constraints = [
            models.UniqueConstraint(fields=["distributor", "sku"], name="uq_distributor_product_sku"),
            models.CheckConstraint(condition=Q(base_quantity__gt=0) & Q(price__gte=0) & Q(stock_quantity__gte=0) & Q(reserved_quantity__gte=0) & Q(low_stock_threshold__gte=0) & Q(minimum_order_quantity__gt=0), name="chk_distributor_product_amounts"),
            models.CheckConstraint(condition=Q(reserved_quantity__lte=F("stock_quantity")), name="chk_distributor_reserved_le_stock"),
        ]

    @property
    def available_quantity(self):
        return self.stock_quantity - self.reserved_quantity


class DistributorPriceHistory(models.Model):
    product = models.ForeignKey(DistributorProduct, on_delete=models.PROTECT, related_name="price_history")
    previous_price = models.DecimalField(max_digits=14, decimal_places=2)
    new_price = models.DecimalField(max_digits=14, decimal_places=2)
    effective_at = models.DateTimeField(default=timezone.now)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_at", "-id"]
        constraints = [models.CheckConstraint(condition=Q(previous_price__gte=0) & Q(new_price__gte=0), name="chk_distributor_price_history_nonnegative")]


class DistributorOrder(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        ACCEPTED = "accepted", "تأییدشده"
        PROCESSING = "processing", "در حال آماده‌سازی"
        SHIPPED = "shipped", "ارسال‌شده"
        DELIVERED = "delivered", "تحویل‌شده"
        CANCELLED = "cancelled", "لغوشده"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "پرداخت‌نشده"
        PARTIAL = "partial", "پرداخت ناقص"
        PAID = "paid", "پرداخت‌شده"

    distributor = models.ForeignKey(Distributor, on_delete=models.PROTECT, related_name="orders")
    cafe = models.ForeignKey("cafes.Cafe", on_delete=models.PROTECT, related_name="distributor_orders")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_distributor_orders")
    order_number = models.CharField(max_length=40)
    idempotency_key = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    shipping_fee = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    requested_delivery_date = models.DateField(null=True, blank=True)
    delivery_address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    purchase_receipt = models.OneToOneField("cafes.PurchaseReceipt", on_delete=models.PROTECT, null=True, blank=True, related_name="distributor_order")
    received_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="received_distributor_orders")
    accepted_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["distributor", "order_number"], name="uq_distributor_order_number"),
            models.UniqueConstraint(fields=["cafe", "idempotency_key"], condition=~Q(idempotency_key=""), name="uq_cafe_distributor_order_idempotency"),
            models.CheckConstraint(condition=Q(subtotal__gte=0) & Q(shipping_fee__gte=0) & Q(total__gte=0), name="chk_distributor_order_totals"),
        ]


class DistributorOrderItem(models.Model):
    order = models.ForeignKey(DistributorOrder, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(DistributorProduct, on_delete=models.PROTECT, related_name="order_items")
    product_name = models.CharField(max_length=180)
    sku = models.CharField(max_length=80)
    package_label = models.CharField(max_length=100, blank=True)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)
    received_quantity = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True
    )
    rejected_quantity = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal("0")
    )
    discrepancy_note = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "product"], name="uq_distributor_order_product"),
            models.CheckConstraint(condition=Q(unit_price__gte=0) & Q(quantity__gt=0) & Q(line_total__gte=0), name="chk_distributor_order_item_amounts"),
            models.CheckConstraint(
                condition=(
                    Q(rejected_quantity__gte=0)
                    & (
                        Q(received_quantity__isnull=True)
                        | (
                            Q(received_quantity__gte=0)
                            & Q(received_quantity__lte=F("quantity") - F("rejected_quantity"))
                        )
                    )
                ),
                name="chk_distributor_order_item_received_within_ordered",
            ),
        ]


class DistributorReturn(models.Model):
    """A cafe request to return delivered distributor items; distributor reviews it."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"

    order = models.ForeignKey(
        DistributorOrder, on_delete=models.PROTECT, related_name="returns"
    )
    cafe = models.ForeignKey("cafes.Cafe", on_delete=models.PROTECT, related_name="distributor_returns")
    distributor = models.ForeignKey(Distributor, on_delete=models.PROTECT, related_name="returns")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reason = models.TextField(blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_distributor_returns"
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="reviewed_distributor_returns",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(status="pending")
                    | Q(reviewed_at__isnull=False, reviewed_by__isnull=False)
                ),
                name="chk_distributor_return_review_audit",
            ),
        ]

    def __str__(self):
        return f"مرجوعی #{self.pk} سفارش {self.order.order_number}"


class DistributorReturnItem(models.Model):
    return_request = models.ForeignKey(
        DistributorReturn, on_delete=models.CASCADE, related_name="items"
    )
    order_item = models.ForeignKey(
        DistributorOrderItem, on_delete=models.PROTECT, related_name="return_items"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["return_request", "order_item"],
                name="uq_distributor_return_item",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0) & Q(unit_price__gte=0) & Q(line_total__gte=0),
                name="chk_distributor_return_item_amounts",
            ),
        ]

    def __str__(self):
        return f"مرجوعی #{self.return_request_id} - {self.order_item.product_name}"


class DistributorOrderEvent(models.Model):
    order = models.ForeignKey(DistributorOrder, on_delete=models.PROTECT, related_name="events")
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class DistributorInventoryMovement(models.Model):
    class Type(models.TextChoices):
        OPENING = "opening", "موجودی اولیه"
        ADJUSTMENT = "adjustment", "اصلاح موجودی"
        RESERVATION = "reservation", "رزرو سفارش"
        RELEASE = "release", "آزادسازی رزرو"
        SHIPMENT = "shipment", "ارسال سفارش"
        RETURN = "return", "مرجوعی"

    product = models.ForeignKey(DistributorProduct, on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=Type.choices)
    stock_delta = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    reserved_delta = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0"))
    stock_after = models.DecimalField(max_digits=14, decimal_places=3)
    reserved_after = models.DecimalField(max_digits=14, decimal_places=3)
    reference = models.CharField(max_length=80, blank=True)
    note = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=~(Q(stock_delta=0) & Q(reserved_delta=0)), name="chk_distributor_movement_nonzero"),
        ]


class DistributorInvoice(models.Model):
    """An issued invoice for one distributor order; figures are computed live."""

    order = models.OneToOneField(
        DistributorOrder, on_delete=models.PROTECT, related_name="invoice"
    )
    distributor = models.ForeignKey(
        Distributor, on_delete=models.PROTECT, related_name="invoices"
    )
    cafe = models.ForeignKey(
        "cafes.Cafe", on_delete=models.PROTECT, related_name="distributor_invoices"
    )
    invoice_number = models.CharField(max_length=40)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="issued_distributor_invoices",
    )
    issued_at = models.DateTimeField(default=timezone.now)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-issued_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["distributor", "invoice_number"],
                name="uq_distributor_invoice_number",
            ),
        ]

    def __str__(self):
        return self.invoice_number


class DistributorPayment(models.Model):
    """A payment recorded against a distributor order."""

    class Method(models.TextChoices):
        CASH = "cash", "نقدی"
        CARD = "card", "کارت‌خوان"
        TRANSFER = "transfer", "حواله/کارت‌به‌کارت"
        CHEQUE = "cheque", "چک"
        OTHER = "other", "سایر"

    order = models.ForeignKey(
        DistributorOrder, on_delete=models.PROTECT, related_name="payments"
    )
    distributor = models.ForeignKey(
        Distributor, on_delete=models.PROTECT, related_name="payments"
    )
    cafe = models.ForeignKey(
        "cafes.Cafe", on_delete=models.PROTECT, related_name="distributor_payments"
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.CASH)
    reference = models.CharField(max_length=80, blank=True)
    note = models.CharField(max_length=240, blank=True)
    paid_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_distributor_payments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-paid_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="chk_distributor_payment_positive"),
        ]

    def __str__(self):
        return f"پرداخت #{self.pk} سفارش {self.order_id}"
