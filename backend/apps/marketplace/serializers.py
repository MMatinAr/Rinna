from rest_framework import serializers

from .models import Product, Supplier


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "name", "description", "image_url"]


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source="category.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "category",
            "supplier_name",
            "price",
            "unit",
            "image_url",
            "available",
        ]


from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    Business,
    BusinessDistributor,
    BusinessProduct,
    WholesaleCart,
    WholesaleCartItem,
    WholesaleOrder,
    WholesaleOrderItem,
    WholesaleReview,
)

User = get_user_model()


def _string_list(value, label):
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise serializers.ValidationError(f"{label} باید فهرستی از متن باشد.")
    result = []
    for item in value:
        text = str(item).strip()
        if text:
            result.append(text)
    return result


class BusinessProfileUpdateMixin:
    def validate_service_cities(self, value):
        return _string_list(value, "شهرهای تحت پوشش")

    def validate_areas(self, value):
        return _string_list(value, "مناطق")


class BusinessSerializer(BusinessProfileUpdateMixin, serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(read_only=True)
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    active = serializers.BooleanField(source="is_active", required=False)
    distributor_ids = serializers.SerializerMethodField()
    rating_average = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    products_count = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            "id",
            "owner",
            "owner_username",
            "name",
            "type",
            "status",
            "city",
            "service_cities",
            "areas",
            "description",
            "delivery_mode",
            "phone",
            "owner_name",
            "contact_email",
            "registration_number",
            "national_id",
            "address",
            "website",
            "active",
            "distributor_ids",
            "rating_average",
            "rating_count",
            "reviews",
            "products_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def _reviews(self, obj):
        prefetched = getattr(obj, "_prefetched_objects_cache", {})
        if "reviews" in prefetched:
            return list(obj.reviews.all())
        return list(obj.reviews.all())

    def get_distributor_ids(self, obj):
        return [
            link.distributor_id
            for link in obj.distributors.all()
            if link.is_active and link.distributor.status == "active"
        ]

    def get_rating_average(self, obj):
        reviews = self._reviews(obj)
        if not reviews:
            return None
        return round(sum(review.rating for review in reviews) / len(reviews), 2)

    def get_rating_count(self, obj):
        return len(self._reviews(obj))

    def get_reviews(self, obj):
        reviews = self._reviews(obj)[:20]
        return [
            {
                "id": review.id,
                "rating": review.rating,
                "comment": review.comment,
                "created_at": review.created_at,
            }
            for review in reviews
        ]

    def get_products_count(self, obj):
        return sum(
            1
            for product in obj.products.all()
            if product.is_active
        )


class BusinessOwnerUpdateSerializer(BusinessProfileUpdateMixin, serializers.ModelSerializer):
    class Meta:
        model = Business
        fields = [
            "name",
            "type",
            "city",
            "service_cities",
            "areas",
            "description",
            "delivery_mode",
            "phone",
            "owner_name",
            "contact_email",
            "registration_number",
            "national_id",
            "address",
            "website",
        ]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام کسب‌وکار الزامی است.")
        return value

    def validate_city(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("شهر الزامی است.")
        return value


class DefaultActiveBooleanField(serializers.BooleanField):
    """Unchecked checkboxes are absent from multipart forms; a new product is active."""

    default_empty_html = True


class BusinessProductSerializer(serializers.ModelSerializer):
    business = serializers.PrimaryKeyRelatedField(queryset=Business.objects.all())
    image_url = serializers.SerializerMethodField()
    business_name = serializers.CharField(source="business.name", read_only=True)
    business_type = serializers.CharField(source="business.type", read_only=True)
    business_city = serializers.CharField(source="business.city", read_only=True)
    business_service_cities = serializers.JSONField(
        source="business.service_cities", read_only=True
    )
    business_areas = serializers.JSONField(source="business.areas", read_only=True)
    business_delivery_mode = serializers.CharField(
        source="business.delivery_mode", read_only=True
    )
    business_active = serializers.SerializerMethodField()
    business_distributor_ids = serializers.SerializerMethodField()
    active = DefaultActiveBooleanField(source="is_active", required=False)

    class Meta:
        model = BusinessProduct
        fields = [
            "id",
            "business",
            "business_name",
            "business_type",
            "business_city",
            "business_service_cities",
            "business_areas",
            "business_delivery_mode",
            "business_active",
            "business_distributor_ids",
            "name",
            "sku",
            "category",
            "unit",
            "description",
            "image",
            "image_url",
            "base_price",
            "moq",
            "stock",
            "shipping_cost",
            "free_shipping_from",
            "delivery_days",
            "price_tiers",
            "valid_until",
            "active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_business_active(self, obj):
        return obj.business.is_public

    def get_business_distributor_ids(self, obj):
        return [
            link.distributor_id
            for link in obj.business.distributors.all()
            if link.is_active and link.distributor.status == "active"
        ]

    def get_image_url(self, obj):
        if not obj.image:
            return ""
        request = self.context.get("request")
        return request.build_absolute_uri(obj.image.url) if request else obj.image.url

    def to_internal_value(self, data):
        # Multipart forms send an empty string for an unset optional date.
        if hasattr(data, "get") and data.get("valid_until") == "":
            data = data.copy()
            data["valid_until"] = None
        return super().to_internal_value(data)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام محصول الزامی است.")
        return value

    def validate_category(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("دسته‌بندی الزامی است.")
        return value

    def validate_unit(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("واحد فروش الزامی است.")
        return value

    def validate_base_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("قیمت پایه باید بزرگ‌تر از صفر باشد.")
        return value

    def validate_price_tiers(self, value):
        if value in (None, ""):
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError("قیمت پلکانی باید فهرستی از پله‌ها باشد.")
        cleaned = []
        for row in value:
            if not isinstance(row, dict):
                raise serializers.ValidationError("ساختار قیمت پلکانی معتبر نیست.")
            try:
                minimum = int(row.get("min"))
                price = int(row.get("price"))
            except (TypeError, ValueError):
                raise serializers.ValidationError("مقدار پله‌های قیمتی باید عددی باشد.")
            if minimum < 1 or price < 1:
                raise serializers.ValidationError("مقدار پله‌های قیمتی باید مثبت باشد.")
            cleaned.append({"min": minimum, "price": price})
        cleaned.sort(key=lambda row: row["min"])
        return cleaned


class BusinessDistributorSerializer(serializers.ModelSerializer):
    distributor_name = serializers.CharField(source="distributor.name", read_only=True)
    distributor_city = serializers.CharField(source="distributor.city", read_only=True)
    distributor_phone = serializers.CharField(source="distributor.phone", read_only=True)
    distributor_status = serializers.CharField(source="distributor.status", read_only=True)

    class Meta:
        model = BusinessDistributor
        fields = [
            "id",
            "business",
            "distributor",
            "distributor_name",
            "distributor_city",
            "distributor_phone",
            "distributor_status",
            "is_active",
            "estimated_days",
            "created_at",
        ]
        read_only_fields = ["business", "distributor", "created_at"]


class WholesaleCartItemSerializer(serializers.ModelSerializer):
    product = BusinessProductSerializer(read_only=True)
    unit_price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = WholesaleCartItem
        fields = ["id", "product", "quantity", "unit_price", "line_total", "created_at"]

    def get_unit_price(self, obj):
        return obj.product.unit_price_for(obj.quantity)

    def get_line_total(self, obj):
        return self.get_unit_price(obj) * obj.quantity


class WholesaleCartSerializer(serializers.ModelSerializer):
    items = WholesaleCartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()
    count = serializers.SerializerMethodField()

    class Meta:
        model = WholesaleCart
        fields = ["id", "items", "subtotal", "count", "updated_at"]

    def get_subtotal(self, obj):
        return sum(
            item.product.unit_price_for(item.quantity) * item.quantity
            for item in obj.items.all()
        )

    def get_count(self, obj):
        return sum(item.quantity for item in obj.items.all())


class CartItemInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=BusinessProduct.objects.select_related("business").all()
    )
    quantity = serializers.IntegerField(min_value=1)


class CartItemQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class WholesaleOrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = WholesaleOrderItem
        fields = [
            "id",
            "product",
            "product_name",
            "unit",
            "quantity",
            "unit_price",
            "line_total",
        ]


class WholesaleReviewSerializer(serializers.ModelSerializer):
    buyer_label = serializers.SerializerMethodField()

    class Meta:
        model = WholesaleReview
        fields = ["id", "order", "business", "rating", "comment", "buyer_label", "created_at"]

    def get_buyer_label(self, obj):
        return "خریدار تأییدشده"


class WholesaleReviewAdminSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)

    class Meta:
        model = WholesaleReview
        fields = [
            "id",
            "order",
            "order_number",
            "business",
            "business_name",
            "buyer_username",
            "rating",
            "comment",
            "created_at",
        ]


class WholesaleOrderSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)
    business_type = serializers.CharField(source="business.type", read_only=True)
    business_city = serializers.CharField(source="business.city", read_only=True)
    business_delivery_mode = serializers.CharField(
        source="business.delivery_mode", read_only=True
    )
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    items = WholesaleOrderItemSerializer(many=True, read_only=True)
    review = WholesaleReviewSerializer(read_only=True)
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = WholesaleOrder
        fields = [
            "id",
            "order_number",
            "status",
            "status_label",
            "buyer",
            "buyer_name",
            "buyer_phone",
            "business",
            "business_name",
            "business_type",
            "business_city",
            "business_delivery_mode",
            "city",
            "area",
            "address",
            "note",
            "subtotal",
            "shipping_cost",
            "total",
            "distributor_name",
            "distributor_phone",
            "estimated_delivery",
            "items",
            "review",
            "can_cancel",
            "created_at",
            "updated_at",
        ]

    def get_can_cancel(self, obj):
        return obj.status in (
            WholesaleOrder.Status.PENDING,
            WholesaleOrder.Status.ACCEPTED,
        )


class WholesaleOrderCreateSerializer(serializers.Serializer):
    business = serializers.PrimaryKeyRelatedField(
        queryset=Business.objects.select_related("owner").all()
    )
    buyer_name = serializers.CharField(max_length=150, allow_blank=True)
    buyer_phone = serializers.CharField(max_length=32, allow_blank=True)
    city = serializers.CharField(max_length=80, allow_blank=True)
    area = serializers.CharField(max_length=150, allow_blank=True, required=False)
    address = serializers.CharField(allow_blank=True)
    note = serializers.CharField(allow_blank=True, required=False)


class WholesaleReviewCreateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(allow_blank=True)


class AdminOrderStatusSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["cancel", "restore"])


from apps.commerce.models import Distributor


class PublicDistributorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Distributor
        fields = ["id", "name", "city", "province", "phone", "status"]


class AdminDistributorSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Distributor
        fields = [
            "id",
            "owner",
            "owner_username",
            "name",
            "slug",
            "city",
            "province",
            "address",
            "phone",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["slug", "created_at", "updated_at"]


from django.utils import timezone
from .models import CoffeeMarketArticle
from .article_sanitizer import sanitize_article_html


class CoffeeMarketArticleSerializer(serializers.ModelSerializer):
    cover_image_url = serializers.SerializerMethodField()
    clear_cover_image = serializers.BooleanField(write_only=True, required=False, default=False)
    read_time = serializers.IntegerField(read_only=True)

    class Meta:
        model = CoffeeMarketArticle
        fields = [
            "id", "title", "slug", "category", "excerpt", "content_html",
            "cover_image", "cover_image_url", "clear_cover_image", "seo_title", "seo_description",
            "focus_keyword", "status", "published_at", "created_at", "updated_at",
            "read_time",
        ]
        read_only_fields = ["id", "cover_image_url", "published_at", "created_at", "updated_at", "read_time"]

    def get_cover_image_url(self, obj):
        request = self.context.get("request")
        if not obj.cover_image:
            return ""
        return request.build_absolute_uri(obj.cover_image.url) if request else obj.cover_image.url

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("عنوان مقاله الزامی است.")
        return value

    def validate_excerpt(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("خلاصه مقاله برای معرفی و SEO الزامی است.")
        return value

    def validate_content_html(self, value):
        cleaned = sanitize_article_html(value)
        if not cleaned.strip():
            raise serializers.ValidationError("متن مقاله خالی است.")
        return cleaned

    def validate_slug(self, value):
        value = value.strip().lower()
        if not value:
            raise serializers.ValidationError("نشانی مقاله (slug) الزامی است.")
        return value

    def create(self, validated_data):
        validated_data.pop("clear_cover_image", False)
        if validated_data.get("status") == CoffeeMarketArticle.Status.PUBLISHED:
            validated_data["published_at"] = timezone.now()
        return super().create(validated_data)

    def update(self, instance, validated_data):
        clear_cover = validated_data.pop("clear_cover_image", False)
        if clear_cover and instance.cover_image:
            instance.cover_image.delete(save=False)
            instance.cover_image = ""
        next_status = validated_data.get("status", instance.status)
        if next_status == CoffeeMarketArticle.Status.PUBLISHED and instance.published_at is None:
            validated_data["published_at"] = timezone.now()
        return super().update(instance, validated_data)


class PublicCoffeeMarketArticleSerializer(serializers.ModelSerializer):
    cover_image_url = serializers.SerializerMethodField()
    read_time = serializers.IntegerField(read_only=True)

    class Meta:
        model = CoffeeMarketArticle
        fields = ["title", "slug", "category", "excerpt", "content_html", "cover_image_url", "seo_title", "seo_description", "focus_keyword", "published_at", "read_time"]

    def get_cover_image_url(self, obj):
        request = self.context.get("request")
        if not obj.cover_image:
            return ""
        return request.build_absolute_uri(obj.cover_image.url) if request else obj.cover_image.url
