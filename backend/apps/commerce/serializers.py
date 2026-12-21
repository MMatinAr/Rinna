from decimal import Decimal

from rest_framework import serializers
from .models import CatalogItem, Distributor, DistributorEmployee, DistributorInvoice, DistributorOrder, DistributorOrderEvent, DistributorOrderItem, DistributorPayment, DistributorProduct, DistributorPriceHistory, DistributorReturn, DistributorReturnItem
from .services import distributor_order_financials


class CatalogItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogItem
        fields = ["id", "name", "sku", "barcode", "kind", "category", "base_unit", "description", "image", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]
        # Uniqueness is checked in validate() so soft-deleted duplicates get a
        # clear "reactivate the inactive item" message instead of DRF's default.
        validators = []

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("نام کالای مرجع را وارد کنید.")
        return value

    def validate_barcode(self, value):
        return (value or "").strip()

    def validate_sku(self, value):
        return (value or "").strip()

    def validate(self, attrs):
        instance = self.instance
        name = attrs.get("name", instance.name if instance else "")
        base_unit = attrs.get(
            "base_unit", instance.base_unit if instance else CatalogItem.BaseUnit.PIECE
        )
        normalized_name = " ".join(name.casefold().split())
        duplicate_name = CatalogItem.objects.filter(
            normalized_name=normalized_name, base_unit=base_unit
        )
        if instance is not None:
            duplicate_name = duplicate_name.exclude(pk=instance.pk)
        duplicate_name = duplicate_name.first()
        if duplicate_name is not None:
            if duplicate_name.is_active:
                message = "کالایی با این نام و واحد پایه از قبل وجود دارد."
            else:
                message = (
                    "کالای غیرفعالی با این نام و واحد پایه وجود دارد؛ "
                    "برای استفادهٔ دوباره همان کالا را با PATCH و is_active=true فعال کنید."
                )
            raise serializers.ValidationError({"name": message})
        barcode = attrs.get("barcode", instance.barcode if instance else "")
        if barcode:
            duplicate_barcode = CatalogItem.objects.filter(barcode=barcode)
            if instance is not None:
                duplicate_barcode = duplicate_barcode.exclude(pk=instance.pk)
            duplicate_barcode = duplicate_barcode.first()
            if duplicate_barcode is not None:
                if duplicate_barcode.is_active:
                    message = "این بارکد برای کالای مرجع دیگری ثبت شده است."
                else:
                    message = (
                        "این بارکد متعلق به کالای مرجع غیرفعالی است؛ "
                        "برای استفادهٔ دوباره همان کالا را فعال کنید."
                    )
                raise serializers.ValidationError({"barcode": message})
        if (
            instance is not None
            and "base_unit" in attrs
            and attrs["base_unit"] != instance.base_unit
        ):
            in_use = (
                instance.cafe_ingredients.exists()
                or instance.distributor_listings.exists()
                or instance.roastery_variants.exists()
            )
            if in_use:
                raise serializers.ValidationError(
                    {
                        "base_unit": "واحد پایه کالایی که در جایی استفاده شده قابل تغییر نیست."
                    }
                )
        return attrs


class DistributorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Distributor
        fields = ["id", "name", "slug", "city", "province", "address", "phone", "status"]
        read_only_fields = ["id", "slug", "status"]


class DistributorProductSerializer(serializers.ModelSerializer):
    catalog_item_detail = CatalogItemSerializer(source="catalog_item", read_only=True)
    available_quantity = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)
    base_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3,
        min_value=Decimal("0.001"), default=Decimal("1"),
        error_messages={"min_value": "مقدار پایه باید بزرگ‌تر از صفر باشد."},
    )
    price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=0,
        error_messages={"min_value": "قیمت نمی‌تواند منفی باشد."},
    )
    stock_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=0, default=Decimal("0"),
        error_messages={"min_value": "موجودی نمی‌تواند منفی باشد."},
    )
    low_stock_threshold = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=0, default=Decimal("0"),
        error_messages={"min_value": "حد هشدار موجودی نمی‌تواند منفی باشد."},
    )
    minimum_order_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3,
        min_value=Decimal("0.001"), default=Decimal("1"),
        error_messages={"min_value": "حداقل مقدار سفارش باید بزرگ‌تر از صفر باشد."},
    )

    class Meta:
        model = DistributorProduct
        fields = ["id", "catalog_item", "catalog_item_detail", "sku", "package_label", "base_quantity", "price", "stock_quantity", "reserved_quantity", "available_quantity", "low_stock_threshold", "minimum_order_quantity", "is_active", "updated_at"]
        read_only_fields = ["id", "reserved_quantity", "available_quantity", "updated_at"]

    def validate_catalog_item(self, value):
        if not value.is_active:
            raise serializers.ValidationError("این آیتم کاتالوگ غیرفعال است.")
        return value

    def validate(self, attrs):
        catalog_item = attrs.get("catalog_item", getattr(self.instance, "catalog_item", None))
        if catalog_item is not None and catalog_item.base_unit not in CatalogItem.BaseUnit.values:
            raise serializers.ValidationError({"catalog_item": "واحد پایه کاتالوگ معتبر نیست."})
        return attrs


class DistributorPriceHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.get_full_name", read_only=True)

    class Meta:
        model = DistributorPriceHistory
        fields = ["id", "previous_price", "new_price", "effective_at", "changed_by_name", "note"]
        read_only_fields = fields


class DistributorOrderItemSerializer(serializers.ModelSerializer):
    shortfall_quantity = serializers.SerializerMethodField()

    class Meta:
        model = DistributorOrderItem
        fields = [
            "id", "product", "product_name", "sku", "package_label",
            "unit_price", "quantity", "line_total", "received_quantity",
            "rejected_quantity", "shortfall_quantity", "discrepancy_note",
        ]
        read_only_fields = fields

    def get_shortfall_quantity(self, obj):
        if obj.received_quantity is None:
            return None
        return obj.quantity - obj.received_quantity - obj.rejected_quantity


class DistributorOrderEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True)

    class Meta:
        model = DistributorOrderEvent
        fields = ["id", "from_status", "to_status", "actor_name", "note", "created_at"]
        read_only_fields = fields


class DistributorOrderSerializer(serializers.ModelSerializer):
    items = DistributorOrderItemSerializer(many=True, read_only=True)
    events = DistributorOrderEventSerializer(many=True, read_only=True)
    cafe_name = serializers.CharField(source="cafe.name", read_only=True)
    distributor_name = serializers.CharField(source="distributor.name", read_only=True)
    has_discrepancy = serializers.SerializerMethodField()

    class Meta:
        model = DistributorOrder
        fields = ["id", "order_number", "cafe", "cafe_name", "distributor", "distributor_name", "status", "payment_status", "subtotal", "shipping_fee", "total", "purchase_receipt", "received_at", "has_discrepancy", "requested_delivery_date", "delivery_address", "notes", "items", "events", "accepted_at", "shipped_at", "delivered_at", "cancelled_at", "created_at"]
        read_only_fields = fields

    def get_has_discrepancy(self, obj):
        return any(
            item.received_quantity is not None
            and (
                item.rejected_quantity > 0
                or item.quantity - item.received_quantity - item.rejected_quantity > 0
            )
            for item in obj.items.all()
        )


class DistributorOrderReceiptLineSerializer(serializers.Serializer):
    item_id = serializers.IntegerField(min_value=1)
    received_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=0
    )
    rejected_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=0, required=False, default=0
    )
    discrepancy_note = serializers.CharField(
        max_length=240, required=False, allow_blank=True, default=""
    )


class DistributorOrderReceiptSerializer(serializers.Serializer):
    items = DistributorOrderReceiptLineSerializer(many=True, allow_empty=False)

    def validate_items(self, value):
        ids = [row["item_id"] for row in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("هر ردیف سفارش فقط یک بار ثبت شود.")
        return value


class DistributorReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="order_item.product_name", read_only=True)
    package_label = serializers.CharField(source="order_item.package_label", read_only=True)

    class Meta:
        model = DistributorReturnItem
        fields = ["id", "order_item", "product_name", "package_label", "quantity", "unit_price", "line_total"]
        read_only_fields = fields


class DistributorReturnSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    cafe_name = serializers.CharField(source="cafe.name", read_only=True)
    distributor_name = serializers.CharField(source="distributor.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    requested_by_name = serializers.SerializerMethodField()
    requested_at = serializers.DateTimeField(source="created_at", read_only=True)
    reviewed_by_name = serializers.SerializerMethodField()
    items = DistributorReturnItemSerializer(many=True, read_only=True)

    class Meta:
        model = DistributorReturn
        fields = [
            "id", "order", "order_number", "cafe", "cafe_name",
            "distributor", "distributor_name", "status", "status_display",
            "reason", "requested_by_name", "requested_at", "reviewed_by_name",
            "reviewed_at", "review_note", "items", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_requested_by_name(self, obj):
        return obj.requested_by.get_username() if obj.requested_by_id else None

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.get_username() if obj.reviewed_by_id else None


class DistributorReturnCreateItemSerializer(serializers.Serializer):
    order_item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=Decimal("0.001")
    )


class DistributorReturnCreateSerializer(serializers.Serializer):
    items = DistributorReturnCreateItemSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_items(self, value):
        ids = [row["order_item_id"] for row in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("هر ردیف سفارش فقط یک بار ثبت شود.")
        return value


class DistributorReturnReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[
            DistributorReturn.Status.APPROVED,
            DistributorReturn.Status.REJECTED,
        ],
        error_messages={
            "invalid_choice": "تصمیم باید approved یا rejected باشد."
        },
    )
    note = serializers.CharField(required=False, allow_blank=True, default="")


class DistributorOrderCreateSerializer(serializers.Serializer):
    distributor_id = serializers.IntegerField(min_value=1)
    items = serializers.ListField(child=serializers.DictField(), allow_empty=False)
    delivery_address = serializers.CharField(required=False, allow_blank=True)
    requested_delivery_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    shipping_fee = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0, required=False, default=0)

    def validate_items(self, value):
        cleaned = []
        for row in value:
            try:
                product_id = int(row["product_id"])
                quantity = serializers.DecimalField(max_digits=14, decimal_places=3, min_value=Decimal("0.001")).run_validation(row["quantity"])
            except (KeyError, TypeError, ValueError, serializers.ValidationError):
                raise serializers.ValidationError("هر ردیف باید product_id و quantity معتبر داشته باشد.")
            cleaned.append({"product_id": product_id, "quantity": quantity})
        if len({x["product_id"] for x in cleaned}) != len(cleaned):
            raise serializers.ValidationError("هر محصول فقط یک‌بار در سفارش وارد شود.")
        return cleaned


class DistributorPaymentSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    cafe_name = serializers.CharField(source="cafe.name", read_only=True)
    distributor_name = serializers.CharField(source="distributor.name", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = DistributorPayment
        fields = [
            "id",
            "order",
            "order_number",
            "distributor",
            "distributor_name",
            "cafe",
            "cafe_name",
            "amount",
            "method",
            "method_display",
            "reference",
            "note",
            "paid_at",
            "recorded_by",
            "recorded_by_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_recorded_by_name(self, obj):
        user = obj.recorded_by
        return user.get_full_name() or user.get_username()


class DistributorPaymentCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
        error_messages={
            "min_value": "مبلغ پرداخت باید بیشتر از صفر باشد.",
            "max_digits": "مبلغ پرداخت بیش از حد بزرگ است.",
            "invalid": "مبلغ پرداخت معتبر نیست.",
        },
    )
    method = serializers.ChoiceField(
        choices=DistributorPayment.Method.choices,
        required=False,
        default=DistributorPayment.Method.CASH,
        error_messages={"invalid_choice": "روش پرداخت انتخاب‌شده معتبر نیست."},
    )
    reference = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default=""
    )
    note = serializers.CharField(
        max_length=240, required=False, allow_blank=True, default=""
    )
    paid_at = serializers.DateTimeField(required=False, allow_null=True)


class DistributorInvoiceIssueSerializer(serializers.Serializer):
    note = serializers.CharField(
        max_length=240, required=False, allow_blank=True, default=""
    )


class DistributorInvoiceSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)
    payment_status = serializers.CharField(
        source="order.payment_status", read_only=True
    )
    cafe_name = serializers.CharField(source="cafe.name", read_only=True)
    distributor_name = serializers.CharField(source="distributor.name", read_only=True)
    issued_by_name = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    shipping_fee = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    return_credit = serializers.SerializerMethodField()
    net_total = serializers.SerializerMethodField()
    paid_amount = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()
    credit_amount = serializers.SerializerMethodField()

    class Meta:
        model = DistributorInvoice
        fields = [
            "id",
            "invoice_number",
            "order",
            "order_number",
            "order_status",
            "payment_status",
            "distributor",
            "distributor_name",
            "cafe",
            "cafe_name",
            "issued_by",
            "issued_by_name",
            "issued_at",
            "note",
            "created_at",
            "subtotal",
            "shipping_fee",
            "total",
            "return_credit",
            "net_total",
            "paid_amount",
            "balance",
            "credit_amount",
            "items",
            "payments",
        ]
        read_only_fields = fields

    def _financials(self, obj):
        cached = getattr(obj, "_invoice_financials", None)
        if cached is None:
            order = obj.order
            cached = distributor_order_financials(order)
            cached["subtotal"] = order.subtotal
            cached["shipping_fee"] = order.shipping_fee
            cached["total"] = order.total
            obj._invoice_financials = cached
        return cached

    def get_issued_by_name(self, obj):
        user = obj.issued_by
        return user.get_full_name() or user.get_username()

    def get_items(self, obj):
        items = obj.order.items.all()
        return DistributorOrderItemSerializer(items, many=True).data

    def get_payments(self, obj):
        payments = obj.order.payments.all()
        return DistributorPaymentSerializer(payments, many=True).data

    def get_subtotal(self, obj):
        return self._financials(obj)["subtotal"]

    def get_shipping_fee(self, obj):
        return self._financials(obj)["shipping_fee"]

    def get_total(self, obj):
        return self._financials(obj)["total"]

    def get_return_credit(self, obj):
        return self._financials(obj)["return_credit"]

    def get_net_total(self, obj):
        return self._financials(obj)["net_total"]

    def get_paid_amount(self, obj):
        return self._financials(obj)["paid_amount"]

    def get_balance(self, obj):
        return self._financials(obj)["balance"]

    def get_credit_amount(self, obj):
        return self._financials(obj)["credit_amount"]
