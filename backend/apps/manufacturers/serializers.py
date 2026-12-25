from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.commerce.models import Distributor, DistributorOrder
from apps.marketplace.models import Business, Category

from .models import (
    Invitation,
    ManufacturerCatalogProduct,
    ManufacturerDistributor,
    ManufacturerPriceList,
    ManufacturerRegion,
)


class ManufacturerCatalogProductSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source="category.name", read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source="category", write_only=True
    )

    class Meta:
        model = ManufacturerCatalogProduct
        fields = [
            "id",
            "name",
            "barcode",
            "category",
            "category_id",
            "packaging",
            "base_price",
            "currency",
            "status",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]
        extra_kwargs = {
            "barcode": {"required": False, "allow_blank": True},
            "base_price": {"required": False},
            "currency": {"required": False},
            "status": {"required": False},
        }

    def validate_name(self, value):
        value = " ".join((value or "").split())
        if not value:
            raise serializers.ValidationError("نام محصول نمی‌تواند خالی باشد.")
        return value

    def validate_barcode(self, value):
        return (value or "").strip()

    def validate_packaging(self, value):
        value = " ".join((value or "").split())
        if not value:
            raise serializers.ValidationError("واحد بسته‌بندی نمی‌تواند خالی باشد.")
        return value

    def validate(self, attrs):
        manufacturer = self.context["manufacturer"]
        barcode = attrs.get("barcode", self.instance.barcode if self.instance else "")
        if barcode:
            duplicate = ManufacturerCatalogProduct.objects.filter(
                manufacturer=manufacturer, barcode=barcode
            )
            if self.instance is not None:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError(
                    {"barcode": "این بارکد قبلاً در کاتالوگ این تولیدکننده ثبت شده است."}
                )
        return attrs

    def create(self, validated_data):
        validated_data["manufacturer"] = self.context["manufacturer"]
        return super().create(validated_data)


class ManufacturerPriceListSerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()

    class Meta:
        model = ManufacturerPriceList
        fields = [
            "id",
            "version",
            "status",
            "effective_from",
            "effective_until",
            "product_count",
            "published_at",
        ]

    def get_product_count(self, obj):
        return len(obj.items.all())


class PublishPriceListSerializer(serializers.Serializer):
    effective_from = serializers.DateField()
    effective_until = serializers.DateField(required=False, allow_null=True)
    product_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, allow_empty=True
    )

    def validate(self, attrs):
        effective_from = attrs["effective_from"]
        effective_until = attrs.get("effective_until")
        if effective_until is not None and effective_until < effective_from:
            raise serializers.ValidationError(
                {"effective_until": "تاریخ پایان اعتبار نمی‌تواند قبل از شروع اعتبار باشد."}
            )
        if effective_until is not None and effective_until < timezone.localdate():
            raise serializers.ValidationError(
                {"effective_until": "بازه اعتبار انتخاب‌شده منقضی شده است."}
            )
        return attrs


def distributor_status(link: ManufacturerDistributor) -> str:
    if not link.is_active:
        return ManufacturerCatalogProduct.Status.INACTIVE
    distributor = link.distributor
    if distributor.status in {Distributor.Status.SUSPENDED, Distributor.Status.REJECTED}:
        return "inactive"
    if distributor.status == Distributor.Status.PENDING:
        return "needs_review"
    return "active"


def active_network_distributor_ids(manufacturer):
    return ManufacturerDistributor.objects.filter(
        manufacturer=manufacturer,
        is_active=True,
        distributor__status=Distributor.Status.ACTIVE,
    ).values_list("distributor_id", flat=True)


class ManufacturerDistributorSerializer(serializers.ModelSerializer):
    distributor_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(source="distributor.name", read_only=True)
    covered_areas = serializers.SerializerMethodField()
    monthly_orders = serializers.SerializerMethodField()
    on_time_delivery_rate = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = ManufacturerDistributor
        fields = [
            "id",
            "distributor_id",
            "name",
            "covered_areas",
            "monthly_orders",
            "on_time_delivery_rate",
            "status",
        ]

    def get_covered_areas(self, obj):
        manufacturer = self.context["manufacturer"]
        areas = list(
            ManufacturerRegion.objects.filter(
                manufacturer=manufacturer, distributors=obj.distributor
            )
            .order_by("name")
            .values_list("name", flat=True)
        )
        if not areas and obj.distributor.city:
            areas = [obj.distributor.city]
        return areas

    def get_monthly_orders(self, obj):
        since = timezone.now() - timedelta(days=30)
        return DistributorOrder.objects.filter(
            distributor=obj.distributor, created_at__gte=since
        ).count()

    def get_on_time_delivery_rate(self, obj):
        return 0.0

    def get_status(self, obj):
        return distributor_status(obj)


class ManufacturerRegionSerializer(serializers.ModelSerializer):
    distributors = serializers.SerializerMethodField()
    has_coverage = serializers.SerializerMethodField()

    class Meta:
        model = ManufacturerRegion
        fields = ["id", "name", "city", "province", "distributors", "has_coverage"]

    def get_distributors(self, obj):
        manufacturer = self.context["manufacturer"]
        active_ids = set(active_network_distributor_ids(manufacturer))
        rows = obj.distributors.filter(id__in=active_ids).order_by("name")
        return [{"id": item.id, "name": item.name} for item in rows]

    def get_has_coverage(self, obj):
        manufacturer = self.context["manufacturer"]
        return obj.distributors.filter(
            id__in=active_network_distributor_ids(manufacturer)
        ).exists()


class InvitationSerializer(serializers.ModelSerializer):
    status = serializers.CharField(read_only=True)

    class Meta:
        model = Invitation
        fields = [
            "id",
            "target_type",
            "target_id",
            "target_name",
            "role",
            "status",
            "max_uses",
            "use_count",
            "expires_at",
            "used_at",
            "revoked_at",
            "created_at",
        ]


class InvitationCreateSerializer(serializers.Serializer):
    target_type = serializers.ChoiceField(choices=Invitation.TargetType.choices)
    target_id = serializers.CharField(max_length=120)
    target_name = serializers.CharField(
        max_length=180, required=False, allow_blank=True
    )
    role = serializers.CharField(max_length=40, required=False, allow_blank=True)
    max_uses = serializers.IntegerField(
        required=False, min_value=1, max_value=1, default=1
    )

    def validate_target_id(self, value):
        return (value or "").strip()

    def validate(self, attrs):
        manufacturer = self.context["manufacturer"]
        target_type = attrs["target_type"]
        target_id = attrs["target_id"]
        if not target_id:
            raise serializers.ValidationError({"target_id": "شناسه هدف نمی‌تواند خالی باشد."})
        if target_type == Invitation.TargetType.DISTRIBUTOR:
            try:
                distributor_id = int(target_id)
            except (TypeError, ValueError):
                raise serializers.ValidationError(
                    {"target_id": "شناسه پخش‌کننده باید عددی باشد."}
                )
            link = (
                ManufacturerDistributor.objects.select_related("distributor")
                .filter(
                    manufacturer=manufacturer,
                    is_active=True,
                    distributor_id=distributor_id,
                )
                .first()
            )
            if link is None:
                raise serializers.ValidationError(
                    {"target_id": "این پخش‌کننده در شبکه فعال این تولیدکننده نیست."}
                )
            if not attrs.get("target_name"):
                attrs["target_name"] = link.distributor.name
            if not attrs.get("role"):
                attrs["role"] = "sales"
        else:
            business = (
                Business.objects.filter(pk=int(target_id)).first()
                if target_id.isdigit()
                else None
            )
            if business is None:
                raise serializers.ValidationError(
                    {"target_id": "کسب‌وکار انتخاب‌شده پیدا نشد."}
                )
            if not attrs.get("role"):
                attrs["role"] = "business_owner"
            if not attrs.get("target_name"):
                attrs["target_name"] = business.name
        return attrs
