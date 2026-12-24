import json
import re
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryEmployee,
    RoasteryInventoryMovement,
    RoasteryPartnershipRequest,
    RoasteryProduct,
    RoasteryProductReview,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryPurchaseOrderItem,
    RoasteryShippingMethod,
    RoasteryWishlistItem,
    to_base_unit,
)
from apps.commerce.units import units_compatible

from .services import (
    buyer_visible_products,
    orderable_variants,
    record_roastery_opening_stock,
)

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
IRAN_MOBILE_RE = re.compile(r"^(?:\+98|0098|98|0)?(9\d{9})$")
POSTAL_CODE_RE = re.compile(r"\d{10}")


def normalize_digits(value: str) -> str:
    for index, digit in enumerate(PERSIAN_DIGITS):
        value = value.replace(digit, str(index))
    for index, digit in enumerate(ARABIC_DIGITS):
        value = value.replace(digit, str(index))
    return value


def normalize_iran_mobile(value: str) -> str:
    digits = re.sub(r"[\s()\-]", "", normalize_digits(value))
    match = IRAN_MOBILE_RE.fullmatch(digits)
    if not match:
        raise serializers.ValidationError("شماره موبایل معتبر نیست.")
    return f"0{match.group(1)}"


def normalize_web_url(value: str) -> str:
    value = (value or "").strip()
    if value and "://" not in value:
        value = f"https://{value}"
    return value


class RoasterySerializer(serializers.ModelSerializer):
    # Required for new shops, even though old rows carry an empty default.
    mobile_phone = serializers.CharField(max_length=32)
    instagram_url = serializers.CharField(
        max_length=500, required=False, allow_blank=True
    )
    website_url = serializers.CharField(
        max_length=500, required=False, allow_blank=True
    )

    class Meta:
        model = Roastery
        fields = [
            "id",
            "name",
            "slug",
            "city",
            "province",
            "address_text",
            "landline_phone",
            "mobile_phone",
            "instagram_url",
            "website_url",
            "bio",
            "avatar",
            "status",
            "created_at",
            "updated_at",
        ]
        # Status is a platform decision and the slug is generated, not edited.
        read_only_fields = ["id", "slug", "status", "created_at", "updated_at"]

    def validate_instagram_url(self, value):
        value = normalize_web_url(value)
        if value:
            serializers.URLField(
                max_length=500,
                error_messages={"invalid": "نشانی صفحه اینستاگرام معتبر نیست."},
            ).run_validation(value)
        return value

    def validate_website_url(self, value):
        value = normalize_web_url(value)
        if value:
            serializers.URLField(
                max_length=500,
                error_messages={"invalid": "نشانی وب‌سایت معتبر نیست."},
            ).run_validation(value)
        return value


class RoasteryEmployeeSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = RoasteryEmployee
        fields = ["id", "username", "role", "is_active", "created_at"]
        read_only_fields = ["id", "username", "created_at"]


class RoasteryEmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(
        choices=RoasteryEmployee.Role.choices, default=RoasteryEmployee.Role.EMPLOYEE
    )

    def validate_username(self, value):
        user = get_user_model().objects.filter(username__iexact=value.strip()).first()
        if user is None:
            raise serializers.ValidationError("کاربری با این نام کاربری یافت نشد.")
        if RoasteryEmployee.objects.filter(
            roastery=self.context["roastery"], user=user
        ).exists():
            raise serializers.ValidationError("این کاربر پیش‌تر عضو این رستری است.")
        self.user = user
        return user.username

    def create(self, validated_data):
        return RoasteryEmployee.objects.create(
            roastery=self.context["roastery"],
            user=self.user,
            role=validated_data["role"],
        )

    def to_representation(self, instance):
        return RoasteryEmployeeSerializer(instance).data


class RoasteryProductVariantSerializer(serializers.ModelSerializer):
    catalog_item_name = serializers.CharField(
        source="catalog_item.name", read_only=True, allow_null=True
    )
    catalog_item_unit = serializers.CharField(
        source="catalog_item.base_unit", read_only=True, allow_null=True
    )

    class Meta:
        model = RoasteryProductVariant
        fields = [
            "id",
            "catalog_item",
            "catalog_item_name",
            "catalog_item_unit",
            "quantity",
            "unit",
            "display_quantity",
            "display_unit",
            "price",
            "stock_quantity",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "catalog_item_name",
            "catalog_item_unit",
            "display_quantity",
            "display_unit",
            "created_at",
            "updated_at",
        ]

    def validate_catalog_item(self, value):
        if value is not None and not value.is_active:
            raise serializers.ValidationError("این آیتم کاتالوگ غیرفعال است.")
        return value

    def validate(self, attrs):
        # Nested writes are validated once at the product level (no product
        # yet) and again when each variant is saved with roastery_product set.
        product = self.context.get("roastery_product")
        requested_quantity = attrs.get(
            "quantity", getattr(self.instance, "quantity", None)
        )
        requested_unit = attrs.get("unit", getattr(self.instance, "unit", None))
        quantity, unit = to_base_unit(requested_quantity, requested_unit)
        if product is not None:
            siblings = RoasteryProductVariant.objects.filter(roastery_product=product)
            if self.instance is not None:
                siblings = siblings.exclude(pk=self.instance.pk)
            if siblings.exclude(unit=unit).exists():
                raise serializers.ValidationError(
                    "همهٔ بسته‌های یک محصول باید یک واحد داشته باشند."
                )
            if siblings.filter(quantity=quantity, unit=unit).exists():
                raise serializers.ValidationError(
                    "این اندازه بسته قبلاً برای این محصول ثبت شده است."
                )
        size_provided = "quantity" in attrs or "unit" in attrs
        attrs["quantity"] = quantity
        attrs["unit"] = unit
        if size_provided:
            attrs["display_quantity"] = requested_quantity
            attrs["display_unit"] = requested_unit
        catalog_item = attrs.get("catalog_item", getattr(self.instance, "catalog_item", None))
        if catalog_item is not None and not units_compatible(
            catalog_item.base_unit, unit
        ):
            raise serializers.ValidationError(
                {
                    "catalog_item": (
                        "واحد کاتالوگ باید با واحد پایه بسته رستری هم‌بعد باشد "
                        "(مثل گرم و کیلوگرم یا میلی‌لیتر و لیتر)."
                    )
                }
            )
        return attrs


class RoasteryProductSerializer(serializers.ModelSerializer):
    variants = RoasteryProductVariantSerializer(many=True, required=False)

    class Meta:
        model = RoasteryProduct
        fields = [
            "id",
            "name",
            "product_code",
            "coffee_type",
            "roast_level",
            "roasted_at",
            "description",
            "publication_status",
            "origin_type",
            "tasting_notes",
            "brew_recommendation",
            "origin",
            "processing_method",
            "image",
            "variants",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def to_internal_value(self, data):
        # A multipart body cannot carry nested lists, so the dashboard sends
        # variants as a JSON string there. A blank date means "no date".
        if hasattr(data, "getlist"):
            flattened = {}
            for key in data.keys():
                value = data.get(key)
                if key == "variants" and isinstance(value, str):
                    if not value.strip():
                        value = []
                    else:
                        try:
                            value = json.loads(value)
                        except json.JSONDecodeError:
                            raise serializers.ValidationError(
                                {"variants": "ساختار بسته‌های فروش نامعتبر است."}
                            )
                if key == "roasted_at" and value == "":
                    value = None
                flattened[key] = value
            data = flattened
        return super().to_internal_value(data)

    def _write_variants(self, product, items):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        for item in items:
            data = dict(item)
            # Nested validation already converted the size to base units; put
            # the entered size back so the display unit is kept as typed.
            if data.get("display_quantity") and data.get("display_unit"):
                data["quantity"] = data["display_quantity"]
                data["unit"] = data["display_unit"]
            serializer = RoasteryProductVariantSerializer(
                data=data,
                context={**self.context, "roastery_product": product},
            )
            serializer.is_valid(raise_exception=True)
            variant = serializer.save(roastery_product=product)
            record_roastery_opening_stock(variant=variant, user=user)

    def create(self, validated_data):
        variants = validated_data.pop("variants", None)
        with transaction.atomic():
            product = RoasteryProduct.objects.create(**validated_data)
            self._write_variants(product, variants or [])
        return product

    def update(self, instance, validated_data):
        variants = validated_data.pop("variants", None)
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            if variants is not None:
                self._write_variants(instance, variants)
        return instance

    def validate_product_code(self, value):
        # The unique pair (roastery, product_code) allows many NULL codes but
        # only one empty string, so a blank code has to become NULL.
        return (value or "").strip() or None

    def validate_publication_status(self, value):
        roastery = self.context["roastery"]
        if (
            value == RoasteryProduct.PublicationStatus.PUBLISHED
            and roastery.status != Roastery.Status.ACTIVE
        ):
            raise serializers.ValidationError("تا تأیید رستری، انتشار محصول مجاز نیست.")
        return value

    def validate(self, attrs):
        roastery = self.context["roastery"]
        code = attrs.get("product_code", getattr(self.instance, "product_code", None))
        if code:
            duplicate = RoasteryProduct.objects.filter(
                roastery=roastery, product_code=code
            )
            if self.instance is not None:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError(
                    {"product_code": "این کد محصول قبلاً در این رستری ثبت شده است."}
                )
        return attrs


class RoasteryShippingMethodSerializer(serializers.ModelSerializer):
    method_type = serializers.ChoiceField(
        choices=RoasteryShippingMethod.MethodType.choices
    )

    class Meta:
        model = RoasteryShippingMethod
        fields = [
            "id",
            "name",
            "method_type",
            "description",
            "shipping_cost",
            "estimated_delivery",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        method_type = attrs.get(
            "method_type", getattr(self.instance, "method_type", None)
        )
        shipping_cost = attrs.get(
            "shipping_cost", getattr(self.instance, "shipping_cost", Decimal("0"))
        )
        if (
            method_type == RoasteryShippingMethod.MethodType.PICKUP
            and shipping_cost != Decimal("0")
        ):
            raise serializers.ValidationError(
                {
                    "shipping_cost": "هزینه ارسال برای تحویل حضوری باید صفر باشد."
                }
            )
        return attrs


class PublicRoasterySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Roastery
        fields = ["id", "name", "slug", "city"]


class RatingSummaryField(serializers.SerializerMethodField):
    """Reads the rating annotations the public querysets add."""

    def to_representation(self, value):
        return {"average": value.rating_average, "count": value.rating_count}


class PublicRoasterySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True)
    rating = RatingSummaryField()

    class Meta:
        model = Roastery
        fields = [
            "id",
            "name",
            "slug",
            "city",
            "bio",
            "avatar",
            "product_count",
            "rating",
        ]


class PublicRoasteryDetailSerializer(PublicRoasterySerializer):
    class Meta(PublicRoasterySerializer.Meta):
        fields = PublicRoasterySerializer.Meta.fields + [
            "landline_phone",
            "mobile_phone",
            "instagram_url",
            "website_url",
        ]


class PublicRoasteryProductVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoasteryProductVariant
        fields = ["id", "quantity", "unit", "price", "stock_quantity"]


class PublicRoasteryProductSerializer(serializers.ModelSerializer):
    roastery = PublicRoasterySummarySerializer(read_only=True)
    variants = PublicRoasteryProductVariantSerializer(
        many=True, read_only=True, source="active_variants"
    )
    rating = RatingSummaryField()

    class Meta:
        model = RoasteryProduct
        fields = [
            "id",
            "name",
            "coffee_type",
            "roast_level",
            "roasted_at",
            "description",
            "origin_type",
            "tasting_notes",
            "brew_recommendation",
            "origin",
            "processing_method",
            "image",
            "roastery",
            "variants",
            "rating",
        ]


class PublicRoasteryShippingMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoasteryShippingMethod
        fields = [
            "id",
            "name",
            "method_type",
            "description",
            "shipping_cost",
            "estimated_delivery",
        ]


class RoasteryPartnershipRequestCreateSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(max_length=20)

    class Meta:
        model = RoasteryPartnershipRequest
        fields = ["roastery_name", "manager_full_name", "phone", "city"]

    def validate_roastery_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("نام رستری را کامل وارد کنید.")
        return value

    def validate_manager_full_name(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("نام و نام خانوادگی مدیر را کامل وارد کنید.")
        return value

    def validate_city(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("شهر محل فعالیت را وارد کنید.")
        return value

    def validate_phone(self, value):
        return normalize_iran_mobile(value)

    def validate(self, attrs):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and RoasteryPartnershipRequest.objects.filter(
                applicant=user,
                status=RoasteryPartnershipRequest.Status.PENDING,
            ).exists()
        ):
            raise serializers.ValidationError(
                "شما یک درخواست همکاری رستری در انتظار بررسی دارید؛ "
                "تا تعیین وضعیت آن، درخواست جدید ثبت نمی‌شود."
            )
        return attrs


class RoasteryPartnershipRequestSerializer(serializers.ModelSerializer):
    applicant = serializers.SerializerMethodField()
    reviewed_by = serializers.SerializerMethodField()
    roastery_slug = serializers.SerializerMethodField()

    class Meta:
        model = RoasteryPartnershipRequest
        fields = [
            "id",
            "roastery_name",
            "manager_full_name",
            "phone",
            "city",
            "applicant",
            "status",
            "roastery",
            "roastery_slug",
            "reviewed_by",
            "reviewed_at",
            "decision_reason",
            "created_at",
        ]
        read_only_fields = fields

    def get_applicant(self, obj):
        return obj.applicant.username if obj.applicant else None

    def get_reviewed_by(self, obj):
        return obj.reviewed_by.username if obj.reviewed_by else None

    def get_roastery_slug(self, obj):
        return obj.roastery.slug if obj.roastery else None


class CartItemVariantSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="roastery_product.name", read_only=True)
    package_size = serializers.SerializerMethodField()

    class Meta:
        model = RoasteryProductVariant
        fields = ["id", "product_name", "package_size", "price", "stock_quantity"]

    def get_package_size(self, obj):
        return obj.package_size_display()


class RoasteryCartItemSerializer(serializers.ModelSerializer):
    variant = CartItemVariantSerializer(
        source="roastery_product_variant", read_only=True
    )
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = RoasteryCartItem
        fields = ["id", "variant", "quantity", "unit_price", "line_total"]
        read_only_fields = fields

    def get_line_total(self, obj):
        return f"{obj.unit_price * obj.quantity:.2f}"


class RoasteryCartSerializer(serializers.ModelSerializer):
    roastery = PublicRoasterySummarySerializer(read_only=True)
    items = RoasteryCartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = RoasteryCart
        fields = [
            "id",
            "roastery",
            "cafe",
            "status",
            "items",
            "subtotal",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_subtotal(self, obj):
        total = sum(
            (item.unit_price * item.quantity for item in obj.items.all()),
            Decimal("0.00"),
        )
        return f"{total:.2f}"


class CartItemCreateSerializer(serializers.Serializer):
    roastery_product_variant = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)

    def validate_roastery_product_variant(self, value):
        variant = orderable_variants().filter(pk=value).first()
        if variant is None:
            raise serializers.ValidationError("این بسته برای خرید در دسترس نیست.")
        return variant


class WishlistVariantSerializer(serializers.ModelSerializer):
    package_size = serializers.SerializerMethodField()
    weight_grams = serializers.IntegerField(source="quantity", read_only=True)

    class Meta:
        model = RoasteryProductVariant
        fields = ["id", "package_size", "weight_grams", "price", "stock_quantity"]

    def get_package_size(self, obj):
        return obj.package_size_display()


class RoasteryWishlistItemSerializer(serializers.ModelSerializer):
    product = serializers.SerializerMethodField()

    class Meta:
        model = RoasteryWishlistItem
        fields = ["id", "product", "created_at"]
        read_only_fields = fields

    def get_product(self, obj):
        product = obj.roastery_product
        variants = getattr(product, "active_variants", None)
        if variants is None:
            variants = list(product.variants.filter(is_active=True))
        # The catalog shows the cheapest active package as the product's base price.
        variant = min(variants, key=lambda item: item.price) if variants else None
        return {
            "id": product.id,
            "name": product.name,
            "roastery": PublicRoasterySummarySerializer(product.roastery).data,
            "variant": (
                WishlistVariantSerializer(variant).data if variant is not None else None
            ),
        }


class WishlistItemCreateSerializer(serializers.Serializer):
    roastery_product = serializers.IntegerField(
        error_messages={"invalid": "شناسه محصول معتبر نیست."}
    )

    def validate_roastery_product(self, value):
        product = buyer_visible_products().filter(pk=value).first()
        if product is None:
            raise serializers.ValidationError(
                "این محصول در بازار قهوه در دسترس نیست."
            )
        if not product.variants.filter(is_active=True).exists():
            raise serializers.ValidationError(
                "این محصول هنوز بسته فعالی برای خرید ندارد."
            )
        return product


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class RoasteryPurchaseOrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoasteryPurchaseOrderItem
        fields = [
            "id",
            "roastery_product_variant",
            "product_name",
            "package_size",
            "unit_price",
            "quantity",
            "total_price",
        ]
        read_only_fields = fields


class RoasteryPurchaseOrderSerializer(serializers.ModelSerializer):
    roastery = PublicRoasterySummarySerializer(read_only=True)
    items = RoasteryPurchaseOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = RoasteryPurchaseOrder
        fields = [
            "id",
            "order_number",
            "roastery",
            "customer",
            "cafe",
            "order_status",
            "payment_status",
            "payment_method",
            "shipping_method",
            "shipping_method_name",
            "shipping_method_type",
            "shipping_cost",
            "recipient_name",
            "recipient_phone",
            "province",
            "city",
            "postal_code",
            "delivery_address",
            "notes",
            "subtotal",
            "total_price",
            "purchase_receipt",
            "received_at",
            "items",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RoasteryOrderCreateSerializer(serializers.Serializer):
    cart = serializers.IntegerField()
    shipping_method = serializers.IntegerField()
    recipient_name = serializers.CharField(max_length=180)
    recipient_phone = serializers.CharField(max_length=32)
    province = serializers.CharField(
        max_length=120, required=False, allow_blank=True, default=""
    )
    city = serializers.CharField(
        max_length=120, required=False, allow_blank=True, default=""
    )
    postal_code = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )
    delivery_address = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    payment_method = serializers.ChoiceField(
        choices=RoasteryPurchaseOrder.PaymentMethod.choices,
        required=False,
        default=RoasteryPurchaseOrder.PaymentMethod.CASH_ON_DELIVERY,
        error_messages={"invalid_choice": "روش پرداخت انتخاب‌شده معتبر نیست."},
    )

    def validate_cart(self, value):
        cart = RoasteryCart.objects.filter(
            pk=value,
            customer__user=self.context["request"].user,
            status=RoasteryCart.Status.ACTIVE,
        ).first()
        if cart is None:
            raise serializers.ValidationError("سبد خرید فعالی با این شناسه یافت نشد.")
        return cart

    def validate_shipping_method(self, value):
        method = RoasteryShippingMethod.objects.filter(pk=value).first()
        if method is None:
            raise serializers.ValidationError("روش ارسال انتخاب‌شده معتبر نیست.")
        return method

    def validate_recipient_phone(self, value):
        return normalize_iran_mobile(value)

    def validate_postal_code(self, value):
        value = re.sub(r"[\s\-]", "", normalize_digits(value))
        if value and not POSTAL_CODE_RE.fullmatch(value):
            raise serializers.ValidationError("کد پستی باید ۱۰ رقم باشد.")
        return value

    def validate(self, attrs):
        method = attrs.get("shipping_method")
        if (
            method is not None
            and method.method_type != RoasteryShippingMethod.MethodType.PICKUP
        ):
            errors = {}
            for field, message in (
                ("province", "استان تحویل را وارد کنید."),
                ("city", "شهر تحویل را وارد کنید."),
                ("delivery_address", "نشانی تحویل را وارد کنید."),
            ):
                if not (attrs.get(field) or "").strip():
                    errors[field] = message
            if errors:
                raise serializers.ValidationError(errors)
        return attrs


class CafeRoasteryOrderCreateSerializer(serializers.Serializer):
    """Checkout for a cafe buying from a roastery; defaults come from the cafe profile."""

    cart = serializers.IntegerField()
    shipping_method = serializers.IntegerField()
    recipient_name = serializers.CharField(
        max_length=180, required=False, allow_blank=True, default=""
    )
    recipient_phone = serializers.CharField(
        max_length=32, required=False, allow_blank=True, default=""
    )
    province = serializers.CharField(
        max_length=120, required=False, allow_blank=True, default=""
    )
    city = serializers.CharField(
        max_length=120, required=False, allow_blank=True, default=""
    )
    postal_code = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )
    delivery_address = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    payment_method = serializers.ChoiceField(
        choices=RoasteryPurchaseOrder.PaymentMethod.choices,
        required=False,
        default=RoasteryPurchaseOrder.PaymentMethod.CASH_ON_DELIVERY,
        error_messages={"invalid_choice": "روش پرداخت انتخاب‌شده معتبر نیست."},
    )

    def validate_cart(self, value):
        cart = RoasteryCart.objects.filter(
            pk=value,
            cafe=self.context["cafe"],
            status=RoasteryCart.Status.ACTIVE,
        ).first()
        if cart is None:
            raise serializers.ValidationError("سبد خرید فعالی با این شناسه یافت نشد.")
        return cart

    def validate_shipping_method(self, value):
        method = RoasteryShippingMethod.objects.filter(pk=value).first()
        if method is None:
            raise serializers.ValidationError("روش ارسال انتخاب‌شده معتبر نیست.")
        return method

    def validate_postal_code(self, value):
        value = re.sub(r"[\s\-]", "", normalize_digits(value))
        if value and not POSTAL_CODE_RE.fullmatch(value):
            raise serializers.ValidationError("کد پستی باید ۱۰ رقم باشد.")
        return value

    def validate(self, attrs):
        cafe = self.context["cafe"]
        recipient_name = (attrs.get("recipient_name") or "").strip() or cafe.name.strip()
        recipient_phone = (
            attrs.get("recipient_phone") or ""
        ).strip() or cafe.mobile_phone.strip()
        province = (attrs.get("province") or "").strip() or cafe.province.strip()
        city = (attrs.get("city") or "").strip() or cafe.city.strip()
        delivery_address = (
            attrs.get("delivery_address") or ""
        ).strip() or cafe.address_text.strip()

        errors = {}
        if not recipient_name:
            errors["recipient_name"] = "نام گیرنده را وارد کنید."
        if not recipient_phone:
            errors["recipient_phone"] = "شماره تماس گیرنده را وارد کنید."
        else:
            try:
                recipient_phone = normalize_iran_mobile(recipient_phone)
            except serializers.ValidationError as exc:
                errors["recipient_phone"] = exc.detail[0]
        method = attrs.get("shipping_method")
        is_pickup = (
            method is not None
            and method.method_type == RoasteryShippingMethod.MethodType.PICKUP
        )
        if not is_pickup:
            if not province:
                errors["province"] = (
                    "استان تحویل را وارد کنید یا در پروفایل کافه ثبت کنید."
                )
            if not city:
                errors["city"] = (
                    "شهر تحویل را وارد کنید یا در پروفایل کافه ثبت کنید."
                )
            if not delivery_address:
                errors["delivery_address"] = (
                    "نشانی تحویل را وارد کنید یا در پروفایل کافه ثبت کنید."
                )
        if errors:
            raise serializers.ValidationError(errors)

        attrs["recipient_name"] = recipient_name
        attrs["recipient_phone"] = recipient_phone
        attrs["province"] = province
        attrs["city"] = city
        attrs["delivery_address"] = delivery_address
        return attrs


class RoasteryOrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RoasteryPurchaseOrder.Status.choices)


class RoasteryOrderPaymentStatusSerializer(serializers.Serializer):
    payment_status = serializers.ChoiceField(
        choices=RoasteryPurchaseOrder.PaymentStatus.choices
    )


class RoasteryProductReviewSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = RoasteryProductReview
        fields = [
            "id",
            "author",
            "rating",
            "comment",
            "status",
            "reply",
            "replied_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RoasteryManagedReviewSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source="user.username", read_only=True)
    product_id = serializers.IntegerField(
        source="roastery_product_id", read_only=True
    )
    product_name = serializers.CharField(
        source="roastery_product.name", read_only=True
    )

    class Meta:
        model = RoasteryProductReview
        fields = [
            "id",
            "product_id",
            "product_name",
            "author",
            "rating",
            "comment",
            "status",
            "reply",
            "replied_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RoasteryReviewReplySerializer(serializers.Serializer):
    reply = serializers.CharField(
        allow_blank=False,
        error_messages={"blank": "متن پاسخ را وارد کنید."},
    )


class RoasteryProductReviewWriteSerializer(serializers.Serializer):
    rating = serializers.IntegerField(
        min_value=1,
        max_value=5,
        error_messages={
            "min_value": "امتیاز باید عددی بین ۱ تا ۵ باشد.",
            "max_value": "امتیاز باید عددی بین ۱ تا ۵ باشد.",
            "invalid": "امتیاز باید عدد صحیح باشد.",
        },
    )
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class RoasteryInventoryMovementSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source="variant.roastery_product.name", read_only=True
    )
    package_size = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = RoasteryInventoryMovement
        fields = [
            "id",
            "variant",
            "product_name",
            "package_size",
            "movement_type",
            "quantity_delta",
            "stock_after",
            "order",
            "reference",
            "note",
            "created_by",
            "created_by_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_package_size(self, obj):
        return obj.variant.package_size_display()

    def get_created_by_name(self, obj):
        user = obj.created_by
        if user is None:
            return ""
        return user.get_full_name() or user.get_username()


class RoasteryStockAdjustSerializer(serializers.Serializer):
    delta = serializers.IntegerField(
        error_messages={"invalid": "مقدار اصلاح موجودی باید عدد صحیح باشد."}
    )
    note = serializers.CharField(max_length=240, allow_blank=True, default="")
