from django.conf import settings
from django.db import models


class Supplier(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    image_url = models.URLField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "suppliers"

    def __str__(self) -> str:
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="products"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=200)
    # Marketplace prices are whole Toman, matching the frontend display.
    price = models.PositiveBigIntegerField(help_text="Price in Toman")
    unit = models.CharField(max_length=50)
    image_url = models.URLField(max_length=500, blank=True)
    available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Business(models.Model):
    """A wholesale seller account owned by a platform user."""

    class Type(models.TextChoices):
        CORPORATE = "corporate", "شرکتی"
        LOCAL = "local", "محلی"

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"
        SUSPENDED = "suspended", "تعلیق‌شده"

    class DeliveryMode(models.TextChoices):
        NETWORK = "network", "شبکه پخش"
        SELF = "self", "ارسال توسط فروشنده"
        COURIER = "courier", "ارسال با پیک"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="marketplace_businesses",
    )
    name = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.LOCAL)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.APPROVED
    )
    city = models.CharField(max_length=80)
    service_cities = models.JSONField(default=list, blank=True)
    areas = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    delivery_mode = models.CharField(
        max_length=20, choices=DeliveryMode.choices, default=DeliveryMode.SELF
    )
    phone = models.CharField(max_length=32, blank=True)
    owner_name = models.CharField(max_length=150, blank=True)
    contact_email = models.EmailField(blank=True)
    registration_number = models.CharField(max_length=80, blank=True)
    national_id = models.CharField(max_length=80, blank=True)
    address = models.TextField(blank=True)
    website = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "businesses"

    def __str__(self) -> str:
        return self.name

    @property
    def is_public(self) -> bool:
        return self.is_active and self.status == self.Status.APPROVED


class BusinessProduct(models.Model):
    """A wholesale product offered by one business."""

    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name="products"
    )
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=80, blank=True)
    category = models.CharField(max_length=100)
    unit = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="business-products/", blank=True)
    base_price = models.PositiveBigIntegerField(help_text="Price in Toman")
    moq = models.PositiveIntegerField(default=1)
    stock = models.PositiveIntegerField(default=0)
    shipping_cost = models.PositiveBigIntegerField(default=0)
    free_shipping_from = models.PositiveBigIntegerField(default=0)
    delivery_days = models.PositiveIntegerField(default=2)
    # [{"min": 10, "price": 123000}]
    price_tiers = models.JSONField(default=list, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def unit_price_for(self, quantity: int) -> int:
        tiers = []
        for tier in self.price_tiers or []:
            try:
                minimum = int(tier.get("min"))
                price = int(tier.get("price"))
            except (AttributeError, TypeError, ValueError):
                continue
            if minimum > 0 and price > 0:
                tiers.append((minimum, price))
        eligible = [tier for tier in tiers if quantity >= tier[0]]
        if eligible:
            return max(eligible, key=lambda tier: tier[0])[1]
        return int(self.base_price)


class BusinessDistributor(models.Model):
    """A distributor company linked to a wholesale business."""

    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name="distributors"
    )
    distributor = models.ForeignKey(
        "commerce.Distributor",
        on_delete=models.CASCADE,
        related_name="marketplace_businesses",
    )
    is_active = models.BooleanField(default=True)
    estimated_days = models.PositiveIntegerField(default=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["distributor__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "distributor"],
                name="uq_marketplace_business_distributor",
            )
        ]

    def __str__(self) -> str:
        return f"{self.business} - {self.distributor}"


class WholesaleCart(models.Model):
    buyer = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wholesale_cart",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"cart {self.buyer_id}"


class WholesaleCartItem(models.Model):
    cart = models.ForeignKey(
        WholesaleCart, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        BusinessProduct, on_delete=models.CASCADE, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "product"], name="uq_wholesale_cart_item"
            )
        ]


class WholesaleOrder(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید فروشنده"
        ACCEPTED = "accepted", "تأیید شده"
        PROCESSING = "processing", "در حال آماده‌سازی"
        SHIPPED = "shipped", "ارسال شده"
        DELIVERED = "delivered", "تحویل شده"
        CANCELLED = "cancelled", "لغو شده"

    order_number = models.CharField(max_length=32, blank=True)
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="wholesale_orders",
    )
    business = models.ForeignKey(
        Business, on_delete=models.PROTECT, related_name="orders"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    buyer_name = models.CharField(max_length=150)
    buyer_phone = models.CharField(max_length=32)
    city = models.CharField(max_length=80)
    area = models.CharField(max_length=150, blank=True)
    address = models.TextField()
    note = models.TextField(blank=True)
    subtotal = models.PositiveBigIntegerField(default=0)
    shipping_cost = models.PositiveBigIntegerField(default=0)
    total = models.PositiveBigIntegerField(default=0)
    distributor_name = models.CharField(max_length=180, blank=True)
    distributor_phone = models.CharField(max_length=32, blank=True)
    estimated_delivery = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.order_number or f"order {self.pk}"


class WholesaleOrderItem(models.Model):
    order = models.ForeignKey(
        WholesaleOrder, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        BusinessProduct, on_delete=models.SET_NULL, null=True, blank=True
    )
    product_name = models.CharField(max_length=200)
    unit = models.CharField(max_length=80)
    quantity = models.PositiveIntegerField()
    unit_price = models.PositiveBigIntegerField()
    line_total = models.PositiveBigIntegerField()

    class Meta:
        ordering = ["id"]


class WholesaleReview(models.Model):
    order = models.OneToOneField(
        WholesaleOrder, on_delete=models.CASCADE, related_name="review"
    )
    business = models.ForeignKey(
        Business, on_delete=models.CASCADE, related_name="reviews"
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="wholesale_reviews",
    )
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"review {self.order_id}"


class CoffeeMarketArticle(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PUBLISHED = "published", "منتشرشده"

    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=220, unique=True)
    category = models.CharField(max_length=100, blank=True)
    excerpt = models.CharField(max_length=320)
    content_html = models.TextField()
    cover_image = models.ImageField(upload_to="coffee-market/articles/%Y/%m/", blank=True)
    seo_title = models.CharField(max_length=220, blank=True)
    seo_description = models.CharField(max_length=320, blank=True)
    focus_keyword = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-updated_at", "-id"]

    def __str__(self):
        return self.title

    @property
    def read_time(self):
        from django.utils.html import strip_tags
        words = len(strip_tags(self.content_html or "").split())
        return max(1, (words + 179) // 180)


from apps.upload_cleanup import register_image_cleanup as _register_image_cleanup

_register_image_cleanup(BusinessProduct, ["image"])

