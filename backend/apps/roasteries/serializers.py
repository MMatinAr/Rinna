from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    Roastery,
    RoasteryEmployee,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryShippingMethod,
    to_base_unit,
)


class RoasterySerializer(serializers.ModelSerializer):
    class Meta:
        model = Roastery
        fields = [
            "id",
            "name",
            "slug",
            "city",
            "landline_phone",
            "mobile_phone",
            "bio",
            "avatar",
            "status",
            "created_at",
            "updated_at",
        ]
        # Status is a platform decision, not an owner edit.
        read_only_fields = ["id", "status", "created_at", "updated_at"]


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
        if RoasteryEmployee.objects.filter(user=user).exists():
            raise serializers.ValidationError("این کاربر پیش‌تر کارمند یک رستری است.")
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
    class Meta:
        model = RoasteryProductVariant
        fields = [
            "id",
            "quantity",
            "unit",
            "price",
            "stock_quantity",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        product = self.context["roastery_product"]
        quantity = attrs.get("quantity", getattr(self.instance, "quantity", None))
        unit = attrs.get("unit", getattr(self.instance, "unit", None))
        quantity, unit = to_base_unit(quantity, unit)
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
        attrs["quantity"] = quantity
        attrs["unit"] = unit
        return attrs


class RoasteryProductSerializer(serializers.ModelSerializer):
    variants = RoasteryProductVariantSerializer(many=True, read_only=True)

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
        read_only_fields = ["id", "variants", "created_at", "updated_at"]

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
    class Meta:
        model = RoasteryShippingMethod
        fields = [
            "id",
            "name",
            "description",
            "shipping_cost",
            "estimated_delivery",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
