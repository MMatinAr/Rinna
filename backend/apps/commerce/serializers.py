from rest_framework import serializers
from .models import CatalogItem, Distributor, DistributorEmployee, DistributorOrder, DistributorOrderEvent, DistributorOrderItem, DistributorProduct, DistributorPriceHistory


class CatalogItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogItem
        fields = ["id", "name", "sku", "barcode", "kind", "category", "base_unit", "description", "image", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class DistributorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Distributor
        fields = ["id", "name", "slug", "city", "province", "address", "phone", "status"]
        read_only_fields = ["id", "slug", "status"]


class DistributorProductSerializer(serializers.ModelSerializer):
    catalog_item_detail = CatalogItemSerializer(source="catalog_item", read_only=True)
    available_quantity = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)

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
        if catalog_item is not None and catalog_item.base_unit not in {"gram", "milliliter", "piece"}:
            raise serializers.ValidationError({"catalog_item": "واحد پایه کاتالوگ معتبر نیست."})
        return attrs


class DistributorPriceHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.get_full_name", read_only=True)

    class Meta:
        model = DistributorPriceHistory
        fields = ["id", "previous_price", "new_price", "effective_at", "changed_by_name", "note"]
        read_only_fields = fields


class DistributorOrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = DistributorOrderItem
        fields = ["id", "product", "product_name", "sku", "package_label", "unit_price", "quantity", "line_total"]
        read_only_fields = fields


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

    class Meta:
        model = DistributorOrder
        fields = ["id", "order_number", "cafe", "cafe_name", "distributor", "distributor_name", "status", "payment_status", "subtotal", "shipping_fee", "total", "purchase_receipt", "received_at", "requested_delivery_date", "delivery_address", "notes", "items", "events", "accepted_at", "shipped_at", "delivered_at", "cancelled_at", "created_at"]
        read_only_fields = fields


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
                quantity = serializers.DecimalField(max_digits=14, decimal_places=3, min_value=0.001).run_validation(row["quantity"])
            except (KeyError, TypeError, ValueError, serializers.ValidationError):
                raise serializers.ValidationError("هر ردیف باید product_id و quantity معتبر داشته باشد.")
            cleaned.append({"product_id": product_id, "quantity": quantity})
        if len({x["product_id"] for x in cleaned}) != len(cleaned):
            raise serializers.ValidationError("هر محصول فقط یک‌بار در سفارش وارد شود.")
        return cleaned
