from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.roasteries.serializers import normalize_iran_mobile

from .models import Cafe, CafeEmployee, CafePartnershipRequest, CafeTable


class CafeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cafe
        fields = [
            "id",
            "name",
            "description",
            "logo",
            "brand_color",
            "slug",
            "address_text",
            "city",
            "is_active",
            "created_at",
            "updated_at",
        ]
        # Activation is a platform decision, not a manager edit.
        read_only_fields = ["id", "is_active", "created_at", "updated_at"]


class CafeEmployeeSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = CafeEmployee
        fields = ["id", "username", "role", "is_active", "created_at"]
        read_only_fields = ["id", "username", "created_at"]


class CafeEmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(
        choices=CafeEmployee.Role.choices, default=CafeEmployee.Role.EMPLOYEE
    )

    def validate_username(self, value):
        user = get_user_model().objects.filter(username__iexact=value.strip()).first()
        if user is None:
            raise serializers.ValidationError("کاربری با این نام کاربری یافت نشد.")
        if CafeEmployee.objects.filter(cafe=self.context["cafe"], user=user).exists():
            raise serializers.ValidationError("این کاربر پیش‌تر عضو این کافه است.")
        self.user = user
        return user.username

    def create(self, validated_data):
        return CafeEmployee.objects.create(
            cafe=self.context["cafe"],
            user=self.user,
            role=validated_data["role"],
        )

    def to_representation(self, instance):
        return CafeEmployeeSerializer(instance).data


class CafeTableSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafeTable
        fields = [
            "id",
            "name",
            "table_number",
            "capacity",
            "qr_token",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "qr_token", "created_at", "updated_at"]

    def validate(self, attrs):
        # The cafe is not a serializer field, so the unique pair has to be
        # checked here instead of by a generated validator.
        cafe = self.context["cafe"]
        number = attrs.get("table_number", getattr(self.instance, "table_number", None))
        duplicates = CafeTable.objects.filter(cafe=cafe, table_number=number)
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                {"table_number": "این شماره میز قبلاً در این کافه ثبت شده است."}
            )
        return attrs


class CafePartnershipRequestCreateSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(max_length=20)

    class Meta:
        model = CafePartnershipRequest
        fields = ["cafe_name", "manager_full_name", "phone", "city"]

    def validate_cafe_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("نام کافه را کامل وارد کنید.")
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


class CafePartnershipRequestSerializer(serializers.ModelSerializer):
    reviewed_by = serializers.SerializerMethodField()

    class Meta:
        model = CafePartnershipRequest
        fields = [
            "id",
            "cafe_name",
            "manager_full_name",
            "phone",
            "city",
            "status",
            "cafe",
            "reviewed_by",
            "reviewed_at",
            "decision_reason",
            "created_at",
        ]
        read_only_fields = fields

    def get_reviewed_by(self, obj):
        return obj.reviewed_by.username if obj.reviewed_by else None


class CafePartnershipRequestApproveSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class CafePartnershipRequestRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
