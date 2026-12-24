from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.commerce.units import units_compatible
from apps.roasteries.serializers import normalize_iran_mobile

from .models import (
    Addon,
    AddonRecipeItem,
    Cafe,
    CafeCart,
    CafeCartItem,
    CafeCartItemAddon,
    CafeEmployee,
    CafeEmployeeActivity,
    CafeInvoice,
    CafeInvoiceItem,
    CafeInvoiceItemAddon,
    CafeInvoiceRefund,
    CafeInvoiceRefundItem,
    CafeProductCompanionGroup,
    CafeShift,
    CompanionGroup,
    CompanionGroupOption,
    DigitalMenuSettings,
    Expense,
    ExpenseCategory,
    CafeOrder,
    CafeOrderItem,
    CafeOrderItemAddon,
    CafePartnershipRequest,
    CafeProduct,
    CafeProductAddon,
    CafeTable,
    Ingredient,
    InventoryTransaction,
    MenuPriceProposal,
    CafeOperationalSettings,
    CafePaymentMethod,
    HEX_COLOR_VALIDATOR,
    ProductCategory,
    ProductRecipeItem,
    PurchaseReceipt,
    PurchaseReceiptItem,
    RecipeImportJob,
    RecipeImportRow,
    Supplier,
)

from .services import (
    QR_MIN_CONTRAST_RATIO,
    QR_CUSTOM_COLOR_MAX_LUMINANCE,
    add_existing_cafe_employee,
    build_employee_invitation_link,
    hex_color_luminance,
    qr_contrast_ratio,
    invite_cafe_employee_by_phone,
    shift_payment_summary,
    table_qr_url,
)


class DigitalMenuSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DigitalMenuSettings
        fields = [
            "theme", "appearance", "show_images", "show_prices",
            "show_unavailable", "is_published", "ordering_enabled",
            "qr_mode", "require_table_number", "qr_color_mode",
            "qr_custom_color", "qr_background_mode", "qr_custom_background",
            "complementary_color", "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate(self, attrs):
        mode = attrs.get("qr_color_mode", getattr(self.instance, "qr_color_mode", "brand"))
        color = attrs.get("qr_custom_color", getattr(self.instance, "qr_custom_color", "#202020"))
        if mode == DigitalMenuSettings.QrColorMode.CUSTOM:
            if not color:
                raise serializers.ValidationError({"qr_custom_color": "برای رنگ دلخواه، کد HEX لازم است."})
        background_mode = attrs.get("qr_background_mode", getattr(self.instance, "qr_background_mode", "white"))
        background = attrs.get("qr_custom_background", getattr(self.instance, "qr_custom_background", "#ffffff"))
        if background_mode == DigitalMenuSettings.QrBackgroundMode.CUSTOM and not background:
            raise serializers.ValidationError({"qr_custom_background": "برای پس‌زمینه دلخواه، کد HEX لازم است."})
        if mode == DigitalMenuSettings.QrColorMode.CUSTOM:
            if background_mode == DigitalMenuSettings.QrBackgroundMode.TRANSPARENT:
                readable = hex_color_luminance(color) <= QR_CUSTOM_COLOR_MAX_LUMINANCE
            else:
                brand_color = getattr(getattr(self.instance, "cafe", None), "brand_color", "") or "#ffffff"
                if background_mode == DigitalMenuSettings.QrBackgroundMode.BLACK:
                    effective_background = "#171717"
                elif background_mode == DigitalMenuSettings.QrBackgroundMode.BRAND:
                    effective_background = brand_color
                elif background_mode == DigitalMenuSettings.QrBackgroundMode.CUSTOM:
                    effective_background = background
                else:
                    effective_background = "#ffffff"
                readable = qr_contrast_ratio(color, effective_background) >= QR_MIN_CONTRAST_RATIO
            if not readable:
                raise serializers.ValidationError({
                    "qr_custom_color": "این رنگ با پس‌زمینه انتخاب‌شده کنتراست کافی برای اسکن QR ندارد."
                })
        return attrs


class PublicDigitalMenuSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DigitalMenuSettings
        fields = [
            "theme", "appearance", "show_images", "show_prices",
            "show_unavailable", "ordering_enabled", "qr_mode",
            "require_table_number", "complementary_color",
        ]


class PublicCafeOrderItemCreateSerializer(serializers.Serializer):
    cafe_product = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=99)
    addon_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )


class PublicCafeOrderCreateSerializer(serializers.Serializer):
    table_number = serializers.CharField(max_length=30, required=False, allow_blank=True)
    table_token = serializers.UUIDField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    items = PublicCafeOrderItemCreateSerializer(many=True, allow_empty=False)

    def validate(self, attrs):
        if attrs.get("table_token") and attrs.get("table_number"):
            raise serializers.ValidationError("هم‌زمان شماره میز و توکن QR ارسال نکنید.")
        return attrs


class CafeSerializer(serializers.ModelSerializer):
    # Required for new shops, even though old rows carry an empty default.
    mobile_phone = serializers.CharField(max_length=32)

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
            "province",
            "landline_phone",
            "mobile_phone",
            "status",
            "tax_rate",
            "created_at",
            "updated_at",
        ]
        # Status is a platform decision and the slug is generated, not edited.
        read_only_fields = ["id", "slug", "status", "created_at", "updated_at"]


class CafeEmployeeSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    invitation_status = serializers.SerializerMethodField()

    class Meta:
        model = CafeEmployee
        fields = ["id", "username", "phone", "role", "is_active", "invitation_status", "created_at"]
        read_only_fields = ["id", "username", "phone", "invitation_status", "created_at"]

    def get_invitation_status(self, obj):
        return (
            obj.invitations.order_by("-created_at")
            .values_list("status", flat=True)
            .first()
        )


class CafeEmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    role = serializers.ChoiceField(
        choices=CafeEmployee.Role.choices, default=CafeEmployee.Role.EMPLOYEE
    )

    def validate(self, attrs):
        username = (attrs.get("username") or "").strip()
        phone = (attrs.get("phone") or "").strip()
        if not username and not phone:
            raise serializers.ValidationError(
                {"username": "نام کاربری یا شماره موبایل را وارد کنید."}
            )
        if username and phone:
            raise serializers.ValidationError(
                {"phone": "فقط یکی از نام کاربری یا شماره موبایل را وارد کنید."}
            )
        attrs["username"] = username
        attrs["phone"] = phone
        return attrs

    def validate_username(self, value):
        value = value.strip()
        if not value:
            return ""
        user = get_user_model().objects.filter(username__iexact=value).first()
        if user is None:
            raise serializers.ValidationError("کاربری با این نام کاربری یافت نشد.")
        if CafeEmployee.objects.filter(cafe=self.context["cafe"], user=user).exists():
            raise serializers.ValidationError("این کاربر پیش‌تر عضو این کافه است.")
        self.user = user
        return user.username

    def validate_phone(self, value):
        value = value.strip()
        if not value:
            return ""
        return normalize_iran_mobile(value)

    def create(self, validated_data):
        cafe = self.context["cafe"]
        actor = self.context["request"].user
        role = validated_data["role"]
        if validated_data.get("phone"):
            membership, invitation, token = invite_cafe_employee_by_phone(
                cafe=cafe, actor=actor, phone=validated_data["phone"], role=role
            )
            self.invitation_token = token
            self.invitation_link = build_employee_invitation_link(token)
            self.invitation_expires_at = invitation.expires_at
            return membership
        return add_existing_cafe_employee(
            cafe=cafe, user=self.user, role=role, actor=actor
        )

    def to_representation(self, instance):
        data = CafeEmployeeSerializer(instance).data
        token = getattr(self, "invitation_token", None)
        if token:
            expires_at = getattr(self, "invitation_expires_at", None)
            data["invitation_token"] = token
            data["invitation_link"] = build_employee_invitation_link(token)
            data["invitation_expires_at"] = (
                expires_at.isoformat() if expires_at else None
            )
        return data


class CafeEmployeeUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=CafeEmployee.Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)


class CafeEmployeeInviteAcceptSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)
    username = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    email = serializers.EmailField(
        max_length=254,
        required=False,
        allow_blank=True,
        error_messages={
            "invalid": "قالب رایانامه معتبر نیست.",
            "max_length": "رایانامه نمی‌تواند بیشتر از ۲۵۴ نویسه باشد.",
        },
    )
    password = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        write_only=True,
        trim_whitespace=False,
    )
    password_confirm = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        write_only=True,
        trim_whitespace=False,
    )

    def validate_username(self, value):
        return value.strip()

    def validate_email(self, value):
        return (value or "").strip().lower()

    def validate(self, attrs):
        password = attrs.get("password") or None
        password_confirm = attrs.pop("password_confirm", None)
        if password_confirm not in (None, "") and password_confirm != password:
            raise serializers.ValidationError(
                {"password_confirm": "تکرار گذرواژه یکسان نیست."}
            )
        attrs["password"] = password
        return attrs


class CafeEmployeeActivitySerializer(serializers.ModelSerializer):
    employee_username = serializers.CharField(
        source="membership.user.username", read_only=True
    )
    actor_username = serializers.SerializerMethodField()

    class Meta:
        model = CafeEmployeeActivity
        fields = [
            "id",
            "membership",
            "employee_username",
            "actor_username",
            "action",
            "details",
            "created_at",
        ]
        read_only_fields = fields

    def get_actor_username(self, obj):
        return obj.actor.get_username() if obj.actor_id else None


class CafeTableSerializer(serializers.ModelSerializer):
    qr_url = serializers.SerializerMethodField()

    class Meta:
        model = CafeTable
        fields = [
            "id",
            "name",
            "table_number",
            "capacity",
            "qr_token",
            "qr_url",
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

    def get_qr_url(self, obj):
        return table_qr_url(obj)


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

    def validate(self, attrs):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and CafePartnershipRequest.objects.filter(
                applicant=user,
                status=CafePartnershipRequest.Status.PENDING,
            ).exists()
        ):
            raise serializers.ValidationError(
                "شما یک درخواست همکاری کافه در انتظار بررسی دارید؛ "
                "تا تعیین وضعیت آن، درخواست جدید ثبت نمی‌شود."
            )
        return attrs


class CafePartnershipRequestSerializer(serializers.ModelSerializer):
    applicant = serializers.SerializerMethodField()
    reviewed_by = serializers.SerializerMethodField()
    cafe_slug = serializers.SerializerMethodField()

    class Meta:
        model = CafePartnershipRequest
        fields = [
            "id",
            "cafe_name",
            "manager_full_name",
            "phone",
            "city",
            "applicant",
            "status",
            "cafe",
            "cafe_slug",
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

    def get_cafe_slug(self, obj):
        return obj.cafe.slug if obj.cafe else None


class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = [
            "id",
            "name",
            "description",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        # The cafe is not a serializer field, so the unique pair has to be
        # checked here instead of by a generated validator.
        cafe = self.context["cafe"]
        name = attrs.get("name", getattr(self.instance, "name", None))
        duplicates = ProductCategory.objects.filter(cafe=cafe, name=name)
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                {"name": "این نام دسته‌بندی قبلاً در این کافه ثبت شده است."}
            )
        return attrs


class CafeProductAddonSerializer(serializers.ModelSerializer):
    addon_name = serializers.CharField(source="addon.name", read_only=True)
    addon_price = serializers.DecimalField(
        source="addon.price", max_digits=14, decimal_places=2, read_only=True
    )
    addon_status = serializers.CharField(source="addon.status", read_only=True)

    class Meta:
        model = CafeProductAddon
        fields = ["id", "addon", "addon_name", "addon_price", "addon_status"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        product = self.context["cafe_product"]
        addon = attrs["addon"]
        if addon.cafe_id != product.cafe_id:
            raise serializers.ValidationError(
                {"addon": "این افزودنی متعلق به این کافه نیست."}
            )
        if CafeProductAddon.objects.filter(cafe_product=product, addon=addon).exists():
            raise serializers.ValidationError(
                {"addon": "این افزودنی قبلاً به این محصول وصل شده است."}
            )
        return attrs


class CompanionGroupOptionSerializer(serializers.ModelSerializer):
    addon_name = serializers.CharField(source="addon.name", read_only=True)
    addon_price = serializers.DecimalField(
        source="addon.price", max_digits=14, decimal_places=2, read_only=True
    )
    addon_status = serializers.CharField(source="addon.status", read_only=True)

    class Meta:
        model = CompanionGroupOption
        fields = ["id", "addon", "addon_name", "addon_price", "addon_status"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        group = self.context["companion_group"]
        addon = attrs["addon"]
        if not group.is_active:
            raise serializers.ValidationError(
                {"group": "این گروه همراه‌غذا غیرفعال است."}
            )
        if addon.status != Addon.Status.ACTIVE:
            raise serializers.ValidationError(
                {"addon": "این افزودنی غیرفعال است."}
            )
        if addon.cafe_id != group.cafe_id:
            raise serializers.ValidationError(
                {"addon": "این افزودنی متعلق به این کافه نیست."}
            )
        if CompanionGroupOption.objects.filter(group=group, addon=addon).exists():
            raise serializers.ValidationError(
                {"addon": "این افزودنی قبلاً گزینه این گروه شده است."}
            )
        return attrs


class CompanionGroupSerializer(serializers.ModelSerializer):
    min_select = serializers.IntegerField(
        min_value=0,
        required=False,
        default=0,
        error_messages={"min_value": "حداقل انتخاب نمی‌تواند منفی باشد."},
    )
    max_select = serializers.IntegerField(
        min_value=1,
        required=False,
        default=1,
        error_messages={"min_value": "حداکثر انتخاب باید حداقل ۱ باشد."},
    )
    options = CompanionGroupOptionSerializer(many=True, read_only=True)

    class Meta:
        model = CompanionGroup
        fields = [
            "id",
            "name",
            "min_select",
            "max_select",
            "is_active",
            "options",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "options", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام گروه همراه‌غذا را وارد کنید.")
        cafe = self.context.get("cafe")
        if cafe is not None:
            qs = CompanionGroup.objects.filter(cafe=cafe, name=value)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    "گروهی با این نام در این کافه ثبت شده است."
                )
        return value

    def validate(self, attrs):
        min_select = attrs.get(
            "min_select",
            self.instance.min_select if self.instance is not None else 0,
        )
        max_select = attrs.get(
            "max_select",
            self.instance.max_select if self.instance is not None else 1,
        )
        if min_select > max_select:
            raise serializers.ValidationError(
                {"min_select": "حداقل انتخاب نمی‌تواند از حداکثر بیشتر باشد."}
            )
        return attrs


class CafeProductCompanionGroupSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source="group.name", read_only=True)
    min_select = serializers.IntegerField(source="group.min_select", read_only=True)
    max_select = serializers.IntegerField(source="group.max_select", read_only=True)
    is_active = serializers.BooleanField(source="group.is_active", read_only=True)

    class Meta:
        model = CafeProductCompanionGroup
        fields = [
            "id",
            "group",
            "group_name",
            "min_select",
            "max_select",
            "is_active",
        ]
        read_only_fields = ["id", "group_name", "min_select", "max_select", "is_active"]

    def validate(self, attrs):
        product = self.context["cafe_product"]
        group = attrs["group"]
        if group.cafe_id != product.cafe_id:
            raise serializers.ValidationError(
                {"group": "این گروه همراه‌غذا متعلق به این کافه نیست."}
            )
        if not group.is_active:
            raise serializers.ValidationError(
                {"group": "این گروه همراه‌غذا غیرفعال است."}
            )
        if CafeProductCompanionGroup.objects.filter(
            cafe_product=product, group=group
        ).exists():
            raise serializers.ValidationError(
                {"group": "این گروه قبلاً به این محصول وصل شده است."}
            )
        return attrs


class CafeProductSerializer(serializers.ModelSerializer):
    clear_image = serializers.BooleanField(write_only=True, required=False, default=False)
    price = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=0,
        error_messages={"min_value": "قیمت نمی‌تواند منفی باشد."},
    )
    category_name = serializers.SerializerMethodField()
    addons = CafeProductAddonSerializer(
        source="addon_links", many=True, read_only=True
    )
    companion_groups = CafeProductCompanionGroupSerializer(
        source="companion_group_links", many=True, read_only=True
    )

    class Meta:
        model = CafeProduct
        fields = [
            "id",
            "category",
            "category_name",
            "name",
            "description",
            "image",
            "clear_image",
            "price",
            "status",
            "sort_order",
            "recipe_version",
            "addons",
            "companion_groups",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "recipe_version", "created_at", "updated_at"]

    def get_category_name(self, obj):
        return obj.category.name if obj.category else None

    def validate_category(self, value):
        if value.cafe_id != self.context["cafe"].id:
            raise serializers.ValidationError("این دسته‌بندی متعلق به این کافه نیست.")
        return value

    def create(self, validated_data):
        validated_data.pop("clear_image", False)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        clear_image = validated_data.pop("clear_image", False)
        if clear_image:
            if instance.image:
                instance.image.delete(save=False)
            instance.image = ""
        return super().update(instance, validated_data)


class BulkProductUpdateSerializer(serializers.Serializer):
    product_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=500,
        error_messages={"max_length": "حداکثر ۵۰۰ محصول در هر درخواست مجاز است."},
    )
    status = serializers.ChoiceField(
        choices=CafeProduct.Status.choices, required=False
    )
    category = serializers.IntegerField(
        min_value=1, allow_null=True, required=False
    )
    price_change_type = serializers.ChoiceField(
        choices=["percent", "amount"], required=False
    )
    price_change_value = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        allow_null=True,
    )

    def validate_product_ids(self, value):
        return list(dict.fromkeys(value))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if (
            "status" not in attrs
            and "category" not in attrs
            and "price_change_type" not in attrs
        ):
            raise serializers.ValidationError(
                "حداقل یکی از موارد وضعیت، دسته‌بندی یا تغییر قیمت را انتخاب کنید."
            )
        price_type = attrs.get("price_change_type")
        if price_type is not None and attrs.get("price_change_value") is None:
            raise serializers.ValidationError(
                {"price_change_value": "مقدار تغییر قیمت را وارد کنید."}
            )
        if price_type is None and attrs.get("price_change_value") is not None:
            raise serializers.ValidationError(
                {"price_change_type": "نوع تغییر قیمت (percent یا amount) را انتخاب کنید."}
            )
        return attrs


class AddonSerializer(serializers.ModelSerializer):
    price = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=0,
        default=Decimal("0"),
        error_messages={"min_value": "قیمت نمی‌تواند منفی باشد."},
    )

    class Meta:
        model = Addon
        fields = [
            "id",
            "name",
            "description",
            "price",
            "status",
            "recipe_version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "recipe_version", "created_at", "updated_at"]


class PublicMenuAddonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Addon
        fields = ["id", "name", "description", "price"]


class PublicMenuProductSerializer(serializers.ModelSerializer):
    is_orderable = serializers.SerializerMethodField()
    addons = serializers.SerializerMethodField()
    companion_groups = serializers.SerializerMethodField()

    class Meta:
        model = CafeProduct
        fields = [
            "id",
            "name",
            "description",
            "image",
            "price",
            "status",
            "sort_order",
            "is_orderable",
            "addons",
            "companion_groups",
        ]

    def get_is_orderable(self, obj):
        return obj.status == CafeProduct.Status.PUBLISHED

    def get_addons(self, obj):
        # public_menu() prefetches only active add-ons into this list.
        return PublicMenuAddonSerializer(
            [link.addon for link in obj.menu_addons], many=True
        ).data

    def get_companion_groups(self, obj):
        allowed_ids = {link.addon_id for link in obj.menu_addons}
        groups = []
        for link in getattr(obj, "menu_companion_groups", []):
            group = link.group
            options = [
                option.addon
                for option in getattr(group, "active_options", [])
                if option.addon_id in allowed_ids
            ]
            if not options:
                continue
            # Bounds never exceed the options this product actually offers.
            option_count = len(options)
            groups.append(
                {
                    "id": group.pk,
                    "name": group.name,
                    "min_select": min(group.min_select, option_count),
                    "max_select": min(group.max_select, option_count),
                    "addons": PublicMenuAddonSerializer(options, many=True).data,
                }
            )
        return groups


class PublicMenuCategorySerializer(serializers.ModelSerializer):
    products = PublicMenuProductSerializer(source="menu_products", many=True)

    class Meta:
        model = ProductCategory
        fields = ["id", "name", "description", "sort_order", "products"]


class PublicMenuCafeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cafe
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "logo",
            "brand_color",
            "address_text",
            "city",
        ]


class PublicTableSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafeTable
        fields = ["id", "name", "table_number", "capacity"]


class PublicCafeMenuSerializer(serializers.Serializer):
    cafe = PublicMenuCafeSerializer()
    settings = PublicDigitalMenuSettingsSerializer()
    categories = PublicMenuCategorySerializer(many=True)
    uncategorized_products = PublicMenuProductSerializer(many=True)


class CafeCartItemAddonSerializer(serializers.ModelSerializer):
    addon_title = serializers.CharField(source="addon.name", read_only=True)

    class Meta:
        model = CafeCartItemAddon
        fields = ["id", "addon", "addon_title", "price"]


class CafeCartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="cafe_product.name", read_only=True)
    addons = CafeCartItemAddonSerializer(many=True, read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = CafeCartItem
        fields = [
            "id",
            "cafe_product",
            "product_name",
            "quantity",
            "unit_price",
            "total_price",
            "addons",
        ]

    def get_total_price(self, obj):
        return obj.unit_price * obj.quantity


class CafeCartSerializer(serializers.ModelSerializer):
    table = PublicTableSerializer(read_only=True)

    class Meta:
        model = CafeCart
        fields = [
            "session_token",
            "status",
            "table",
            "items",
            "subtotal",
        ]

    items = CafeCartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()

    def get_subtotal(self, obj):
        return sum(
            (item.unit_price * item.quantity for item in obj.items.all()),
            Decimal("0.00"),
        )


class CartAddItemSerializer(serializers.Serializer):
    session_token = serializers.UUIDField()
    cafe_product = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=99)
    addon_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )


class CartItemQuantitySerializer(serializers.Serializer):
    session_token = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=99)


class CartItemRemoveSerializer(serializers.Serializer):
    session_token = serializers.UUIDField()


class OrderSessionTokenSerializer(serializers.Serializer):
    session_token = serializers.UUIDField(
        error_messages={
            "required": "توکن نشست لازم است.",
            "null": "توکن نشست لازم است.",
            "invalid": "توکن نشست معتبر نیست.",
        }
    )


class PlaceOrderSerializer(serializers.Serializer):
    session_token = serializers.UUIDField()
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class CafeOrderItemAddonSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafeOrderItemAddon
        fields = ["id", "addon", "addon_title", "price"]


class CafeOrderItemSerializer(serializers.ModelSerializer):
    addons = CafeOrderItemAddonSerializer(many=True, read_only=True)

    class Meta:
        model = CafeOrderItem
        fields = [
            "id",
            "cafe_product",
            "product_title",
            "unit_price",
            "quantity",
            "total_price",
            "notes",
            "addons",
        ]


class CafeOrderSerializer(serializers.ModelSerializer):
    table = PublicTableSerializer(read_only=True)
    items = CafeOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = CafeOrder
        fields = [
            "id",
            "order_number",
            "shift",
            "table",
            "status",
            "payment_status",
            "subtotal",
            "total_price",
            "notes",
            "inventory_deducted_at",
            "inventory_returned_at",
            "items",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CafeInvoiceItemAddonSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafeInvoiceItemAddon
        fields = ["id", "addon", "addon_title", "price", "recipe_version"]


class CafeInvoiceItemSerializer(serializers.ModelSerializer):
    addons = CafeInvoiceItemAddonSerializer(many=True, read_only=True)

    class Meta:
        model = CafeInvoiceItem
        fields = [
            "id",
            "order_item",
            "cafe_product",
            "product_title",
            "unit_price",
            "quantity",
            "refunded_quantity",
            "recipe_version",
            "total_price",
            "notes",
            "addons",
        ]
        read_only_fields = fields


class CafeInvoiceRefundItemSerializer(serializers.ModelSerializer):
    product_title = serializers.CharField(
        source="invoice_item.product_title", read_only=True
    )

    class Meta:
        model = CafeInvoiceRefundItem
        fields = ["id", "invoice_item", "product_title", "quantity", "amount"]
        read_only_fields = fields


class CafeInvoiceRefundSerializer(serializers.ModelSerializer):
    items = CafeInvoiceRefundItemSerializer(many=True, read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = CafeInvoiceRefund
        fields = [
            "id",
            "invoice",
            "shift",
            "payment_method",
            "amount",
            "reason",
            "created_by",
            "created_by_name",
            "created_at",
            "items",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj):
        return obj.created_by.get_username() if obj.created_by_id else None


class CafeInvoiceSerializer(serializers.ModelSerializer):
    order = CafeOrderSerializer(read_only=True)
    items = CafeInvoiceItemSerializer(many=True, read_only=True)
    refunds = CafeInvoiceRefundSerializer(many=True, read_only=True)
    created_by_name = serializers.SerializerMethodField()
    cancelled_by_name = serializers.SerializerMethodField()
    refunded_total = serializers.SerializerMethodField()

    class Meta:
        model = CafeInvoice
        fields = [
            "id",
            "invoice_number",
            "status",
            "payment_method",
            "shift",
            "subtotal",
            "discount_type",
            "discount_value",
            "discount_total",
            "tax_total",
            "total_price",
            "refunded_total",
            "notes",
            "created_by",
            "created_by_name",
            "cancelled_at",
            "cancelled_by",
            "cancelled_by_name",
            "cancel_reason",
            "inventory_deducted_at",
            "inventory_returned_at",
            "item_count",
            "created_at",
            "paid_at",
            "updated_at",
            "order",
            "items",
            "refunds",
        ]
        read_only_fields = fields

    item_count = serializers.SerializerMethodField()

    def get_created_by_name(self, obj):
        return obj.created_by.get_username() if obj.created_by_id else None

    def get_cancelled_by_name(self, obj):
        return obj.cancelled_by.get_username() if obj.cancelled_by_id else None

    def get_refunded_total(self, obj):
        return sum((refund.amount for refund in obj.refunds.all()), Decimal("0.00"))

    def get_item_count(self, obj):
        return len(list(obj.items.all()))


class CafeInvoiceCreateSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    discount_type = serializers.ChoiceField(
        choices=CafeInvoice.DiscountType.choices,
        required=False,
        default=CafeInvoice.DiscountType.NONE,
    )
    discount_value = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=Decimal("0.00")
    )

    def validate_discount_value(self, value):
        if value < 0:
            raise serializers.ValidationError("مقدار تخفیف نمی‌تواند منفی باشد.")
        if value > Decimal("1000000000"):
            raise serializers.ValidationError("مقدار تخفیف خارج از محدوده است.")
        return value

    def validate(self, attrs):
        discount_type = attrs.get("discount_type", CafeInvoice.DiscountType.NONE)
        discount_value = attrs.get("discount_value", Decimal("0.00"))
        if discount_type == CafeInvoice.DiscountType.PERCENT and discount_value > Decimal("100"):
            raise serializers.ValidationError(
                {"discount_value": "درصد تخفیف باید بین ۰ تا ۱۰۰ باشد."}
            )
        if discount_type == CafeInvoice.DiscountType.NONE and discount_value != 0:
            raise serializers.ValidationError(
                {"discount_value": "برای بدون تخفیف، مقدار تخفیف باید صفر باشد."}
            )
        return attrs


class CafeInvoiceUpdateSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)
    discount_type = serializers.ChoiceField(
        choices=CafeInvoice.DiscountType.choices, required=False
    )
    discount_value = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False
    )

    def validate_discount_value(self, value):
        if value < 0:
            raise serializers.ValidationError("مقدار تخفیف نمی‌تواند منفی باشد.")
        return value

    def validate(self, attrs):
        discount_type = attrs.get("discount_type")
        discount_value = attrs.get("discount_value")
        if (
            discount_type == CafeInvoice.DiscountType.PERCENT
            and discount_value is not None
            and discount_value > Decimal("100")
        ):
            raise serializers.ValidationError(
                {"discount_value": "درصد تخفیف باید بین ۰ تا ۱۰۰ باشد."}
            )
        if (
            discount_type == CafeInvoice.DiscountType.NONE
            and discount_value is not None
            and discount_value != 0
        ):
            raise serializers.ValidationError(
                {"discount_value": "برای بدون تخفیف، مقدار تخفیف باید صفر باشد."}
            )
        return attrs


class CafeInvoiceItemCreateSerializer(serializers.Serializer):
    cafe_product = serializers.IntegerField(
        min_value=1, error_messages={"invalid": "شناسه محصول معتبر نیست."}
    )
    quantity = serializers.IntegerField(
        min_value=1, max_value=99,
        error_messages={
            "min_value": "تعداد باید حداقل ۱ باشد.",
            "max_value": "حداکثر تعداد هر قلم ۹۹ است.",
        },
    )
    addon_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class CafeInvoiceItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(
        required=False, min_value=1, max_value=99,
        error_messages={
            "min_value": "تعداد باید حداقل ۱ باشد.",
            "max_value": "حداکثر تعداد هر قلم ۹۹ است.",
        },
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class CafeInvoicePaymentSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(
        choices=CafeInvoice.PaymentMethod.choices, required=False
    )


class CafeInvoiceVoidSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class CafeInvoiceRefundItemInputSerializer(serializers.Serializer):
    invoice_item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(
        min_value=1,
        error_messages={"min_value": "تعداد مرجوعی باید حداقل ۱ باشد."},
    )


class CafeInvoiceRefundCreateSerializer(serializers.Serializer):
    items = CafeInvoiceRefundItemInputSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    payment_method = serializers.ChoiceField(
        choices=CafeInvoice.PaymentMethod.choices, required=False
    )


class CafeOrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=CafeOrder.Status.choices)


class CafeOrderPaymentSerializer(serializers.Serializer):
    paid = serializers.BooleanField()
    payment_method = serializers.ChoiceField(
        choices=CafeInvoice.PaymentMethod.choices, required=False
    )


class CafeShiftSerializer(serializers.ModelSerializer):
    cashier_name = serializers.CharField(source="cashier.get_username", read_only=True)
    closed_by_name = serializers.SerializerMethodField()
    finalized_by_name = serializers.SerializerMethodField()
    payment_summary = serializers.SerializerMethodField()

    class Meta:
        model = CafeShift
        fields = [
            "id",
            "cashier",
            "cashier_name",
            "status",
            "register_label",
            "opening_cash",
            "started_at",
            "closed_at",
            "closed_by",
            "closed_by_name",
            "counted_cash",
            "expected_cash",
            "cash_variance",
            "card_batch_total",
            "card_reference",
            "transfer_total",
            "notes",
            "declaration",
            "finalized_at",
            "finalized_by",
            "finalized_by_name",
            "payment_summary",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_closed_by_name(self, obj):
        return obj.closed_by.get_username() if obj.closed_by_id else None

    def get_finalized_by_name(self, obj):
        return obj.finalized_by.get_username() if obj.finalized_by_id else None

    def get_payment_summary(self, obj):
        return shift_payment_summary(obj)


class CafeShiftCreateSerializer(serializers.Serializer):
    opening_cash = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=Decimal("0.00")
    )
    register_label = serializers.CharField(
        max_length=120, required=False, allow_blank=True, default=""
    )

    def validate_opening_cash(self, value):
        if value < 0:
            raise serializers.ValidationError("موجودی اولیهٔ نقدی نمی‌تواند منفی باشد.")
        return value


class CafeShiftCloseSerializer(serializers.Serializer):
    counted_cash = serializers.DecimalField(max_digits=14, decimal_places=2)
    card_batch_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    card_reference = serializers.CharField(
        max_length=120, required=False, allow_blank=True, default=""
    )
    transfer_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    declaration = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_counted_cash(self, value):
        if value < 0:
            raise serializers.ValidationError("مبلغ شمارش‌شده نمی‌تواند منفی باشد.")
        return value

    def validate_card_batch_total(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("جمع کارت‌خوان نمی‌تواند منفی باشد.")
        return value

    def validate_transfer_total(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("جمع کارت‌به‌کارت نمی‌تواند منفی باشد.")
        return value


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = ["id", "name", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "is_active", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام دسته هزینه را وارد کنید.")
        cafe = self.context.get("cafe")
        if cafe is not None:
            qs = ExpenseCategory.objects.filter(cafe=cafe, name__iexact=value)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    "دسته‌ای با این نام در این کافه ثبت شده است."
                )
        return value


class ExpenseSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    voided_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = [
            "id",
            "category",
            "category_name",
            "title",
            "amount",
            "spent_at",
            "notes",
            "status",
            "created_by",
            "created_by_name",
            "voided_by",
            "voided_by_name",
            "voided_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "category_name",
            "status",
            "created_by",
            "created_by_name",
            "voided_by",
            "voided_by_name",
            "voided_at",
            "created_at",
            "updated_at",
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.get_username() if obj.created_by_id else None

    def get_voided_by_name(self, obj):
        return obj.voided_by.get_username() if obj.voided_by_id else None

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("عنوان هزینه را وارد کنید.")
        return value

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("مبلغ هزینه باید بزرگ‌تر از صفر باشد.")
        return value

    def validate_category(self, value):
        if value is None:
            return value
        cafe = self.context.get("cafe")
        if cafe is not None and value.cafe_id != cafe.pk:
            raise serializers.ValidationError("این دسته هزینه متعلق به این کافه نیست.")
        if not value.is_active:
            raise serializers.ValidationError("این دسته هزینه غیرفعال است.")
        return value

    def validate(self, attrs):
        if self.instance is not None and self.instance.status == Expense.Status.VOIDED:
            raise serializers.ValidationError("هزینهٔ ابطال‌شده قابل ویرایش نیست.")
        return attrs


class IngredientSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Ingredient
        fields = [
            "id",
            "name",
            "catalog_item",
            "unit",
            "current_stock",
            "low_stock_threshold",
            "average_cost",
            "is_low_stock",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "current_stock",
            "average_cost",
            "is_low_stock",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        catalog_item = attrs.get("catalog_item", getattr(self.instance, "catalog_item", None))
        unit = attrs.get("unit", getattr(self.instance, "unit", None))
        if catalog_item is not None and unit is not None and not units_compatible(catalog_item.base_unit, unit):
            raise serializers.ValidationError({"catalog_item": "واحد کالای مرجع و ماده اولیه باید هم‌بعد باشند (مثل گرم و کیلوگرم)."})
        return attrs

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام ماده اولیه را وارد کنید.")
        cafe = self.context.get("cafe")
        if cafe is not None:
            qs = Ingredient.objects.filter(cafe=cafe, name=value)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    "ماده اولیه‌ای با این نام در این کافه ثبت شده است."
                )
        return value

    def validate_low_stock_threshold(self, value):
        if value < 0:
            raise serializers.ValidationError("آستانه هشدار نمی‌تواند منفی باشد.")
        return value

    def validate_unit(self, value):
        if self.instance is not None and value != self.instance.unit:
            in_use = (
                self.instance.transactions.exists()
                or self.instance.purchase_receipt_items.exists()
                or self.instance.invoice_item_snapshots.exists()
                or self.instance.product_recipe_items.exists()
                or self.instance.addon_recipe_items.exists()
            )
            if in_use:
                raise serializers.ValidationError(
                    "پس از ثبت گردش یا دستور تهیه، واحد ماده اولیه قابل تغییر نیست."
                )
        return value


class RecipeCatalogItemFieldsMixin:
    def _catalog_item(self, obj):
        return obj.ingredient.catalog_item if obj.ingredient.catalog_item_id else None

    def get_catalog_item_id(self, obj):
        return obj.ingredient.catalog_item_id

    def get_catalog_item_name(self, obj):
        catalog_item = self._catalog_item(obj)
        return catalog_item.name if catalog_item else None

    def get_catalog_item_unit(self, obj):
        catalog_item = self._catalog_item(obj)
        return catalog_item.base_unit if catalog_item else None


class ProductRecipeItemSerializer(RecipeCatalogItemFieldsMixin, serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)
    ingredient_unit = serializers.CharField(source="ingredient.unit", read_only=True)
    catalog_item_id = serializers.SerializerMethodField()
    catalog_item_name = serializers.SerializerMethodField()
    catalog_item_unit = serializers.SerializerMethodField()

    class Meta:
        model = ProductRecipeItem
        fields = [
            "id",
            "cafe_product",
            "ingredient",
            "ingredient_name",
            "ingredient_unit",
            "catalog_item_id",
            "catalog_item_name",
            "catalog_item_unit",
            "quantity",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "cafe_product",
            "ingredient_name",
            "ingredient_unit",
            "catalog_item_id",
            "catalog_item_name",
            "catalog_item_unit",
            "created_at",
            "updated_at",
        ]

    def validate_ingredient(self, value):
        cafe = self.context["cafe"]
        if value.cafe_id != cafe.pk:
            raise serializers.ValidationError("این ماده اولیه متعلق به این کافه نیست.")
        if not value.is_active:
            raise serializers.ValidationError("این ماده اولیه غیرفعال است.")
        if value.catalog_item is not None and not units_compatible(value.catalog_item.base_unit, value.unit):
            raise serializers.ValidationError("واحد کالای مرجع با واحد این ماده اولیه هم‌بعد نیست.")
        product = self.context["product"]
        qs = ProductRecipeItem.objects.filter(cafe_product=product, ingredient=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                "این ماده اولیه پیش‌تر در دستور تهیهٔ این محصول ثبت شده است."
            )
        return value

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("مقدار مصرف باید بزرگ‌تر از صفر باشد.")
        return value


class AddonRecipeItemSerializer(RecipeCatalogItemFieldsMixin, serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)
    ingredient_unit = serializers.CharField(source="ingredient.unit", read_only=True)
    catalog_item_id = serializers.SerializerMethodField()
    catalog_item_name = serializers.SerializerMethodField()
    catalog_item_unit = serializers.SerializerMethodField()

    class Meta:
        model = AddonRecipeItem
        fields = [
            "id",
            "addon",
            "ingredient",
            "ingredient_name",
            "ingredient_unit",
            "catalog_item_id",
            "catalog_item_name",
            "catalog_item_unit",
            "quantity",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "addon",
            "ingredient_name",
            "ingredient_unit",
            "catalog_item_id",
            "catalog_item_name",
            "catalog_item_unit",
            "created_at",
            "updated_at",
        ]

    def validate_ingredient(self, value):
        cafe = self.context["cafe"]
        if value.cafe_id != cafe.pk:
            raise serializers.ValidationError("این ماده اولیه متعلق به این کافه نیست.")
        if not value.is_active:
            raise serializers.ValidationError("این ماده اولیه غیرفعال است.")
        if value.catalog_item is not None and not units_compatible(value.catalog_item.base_unit, value.unit):
            raise serializers.ValidationError("واحد کالای مرجع با واحد این ماده اولیه هم‌بعد نیست.")
        addon = self.context["addon"]
        qs = AddonRecipeItem.objects.filter(addon=addon, ingredient=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                "این ماده اولیه پیش‌تر در دستور تهیهٔ این افزودنی ثبت شده است."
            )
        return value

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("مقدار مصرف باید بزرگ‌تر از صفر باشد.")
        return value


class InventoryTransactionSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)
    ingredient_unit = serializers.CharField(source="ingredient.unit", read_only=True)
    order_number = serializers.CharField(
        source="order.order_number", read_only=True, default=None
    )
    purchase_receipt_number = serializers.CharField(
        source="purchase_receipt.receipt_number", read_only=True, default=None
    )

    class Meta:
        model = InventoryTransaction
        fields = [
            "id",
            "ingredient",
            "ingredient_name",
            "ingredient_unit",
            "transaction_type",
            "quantity_delta",
            "balance_after",
            "order",
            "order_number",
            "purchase_receipt",
            "purchase_receipt_number",
            "notes",
            "created_by",
            "created_at",
        ]
        read_only_fields = fields


class InventoryTransactionCreateSerializer(serializers.Serializer):
    ingredient = serializers.IntegerField()
    transaction_type = serializers.ChoiceField(
        choices=InventoryTransaction.TransactionType.choices
    )
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_ingredient(self, value):
        ingredient = Ingredient.objects.filter(
            pk=value, cafe=self.context["cafe"]
        ).first()
        if ingredient is None:
            raise serializers.ValidationError("این ماده اولیه متعلق به این کافه نیست.")
        return ingredient


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "name",
            "phone",
            "contact_name",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام تأمین‌کننده را وارد کنید.")
        cafe = self.context.get("cafe")
        if cafe is not None:
            qs = Supplier.objects.filter(cafe=cafe, name=value)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    "تأمین‌کننده‌ای با این نام در این کافه ثبت شده است."
                )
        return value


class PurchaseReceiptItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseReceiptItem
        fields = [
            "id",
            "ingredient",
            "ingredient_name",
            "unit",
            "quantity",
            "rejected_quantity",
            "discrepancy_note",
            "unit_cost",
            "line_total",
            "created_at",
        ]
        read_only_fields = fields


class PurchaseReceiptSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(
        source="supplier.name", read_only=True, default=None
    )
    created_by_name = serializers.SerializerMethodField()
    voided_by_name = serializers.SerializerMethodField()
    items = PurchaseReceiptItemSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseReceipt
        fields = [
            "id",
            "receipt_number",
            "status",
            "supplier",
            "supplier_name",
            "purchased_at",
            "due_date",
            "notes",
            "total_amount",
            "items",
            "created_by",
            "created_by_name",
            "voided_by",
            "voided_by_name",
            "voided_at",
            "void_reason",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj):
        return obj.created_by.get_username() if obj.created_by_id else None

    def get_voided_by_name(self, obj):
        return obj.voided_by.get_username() if obj.voided_by_id else None


class PurchaseReceiptLineSerializer(serializers.Serializer):
    ingredient = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3)
    rejected_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, min_value=0, required=False, default=0
    )
    discrepancy_note = serializers.CharField(
        max_length=240, required=False, allow_blank=True, default=""
    )
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2)

    def validate_ingredient(self, value):
        cafe = self.context.get("cafe")
        ingredient = Ingredient.objects.filter(pk=value, cafe=cafe).first()
        if ingredient is None:
            raise serializers.ValidationError("این ماده اولیه متعلق به این کافه نیست.")
        if not ingredient.is_active:
            raise serializers.ValidationError("این ماده اولیه غیرفعال است.")
        return ingredient

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("مقدار خرید باید بیشتر از صفر باشد.")
        return value

    def validate_line_total(self, value):
        if value < 0:
            raise serializers.ValidationError("مبلغ ردیف نمی‌تواند منفی باشد.")
        return value


class PurchaseReceiptCreateSerializer(serializers.Serializer):
    supplier_id = serializers.IntegerField(
        min_value=1, required=False, allow_null=True
    )
    purchased_at = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    lines = PurchaseReceiptLineSerializer(many=True)

    def validate_supplier_id(self, value):
        if value is None:
            return None
        supplier = Supplier.objects.filter(
            pk=value, cafe=self.context.get("cafe")
        ).first()
        if supplier is None:
            raise serializers.ValidationError(
                "این تأمین‌کننده متعلق به این کافه نیست."
            )
        if not supplier.is_active:
            raise serializers.ValidationError("این تأمین‌کننده غیرفعال است.")
        return value

    def validate_lines(self, value):
        if not value:
            raise serializers.ValidationError(
                "حداقل یک ردیف برای رسید خرید لازم است."
            )
        seen = set()
        for line in value:
            ingredient = line["ingredient"]
            if ingredient.pk in seen:
                raise serializers.ValidationError(
                    "هر ماده اولیه فقط یک بار در رسید خرید قابل ثبت است."
                )
            seen.add(ingredient.pk)
        return value


class PurchaseReceiptVoidSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class MenuPriceProposalSerializer(serializers.ModelSerializer):
    target_id = serializers.SerializerMethodField()
    target_name = serializers.SerializerMethodField()
    ingredient_name = serializers.CharField(source="ingredient.name", read_only=True)
    ingredient_unit = serializers.CharField(source="ingredient.unit", read_only=True)
    purchase_receipt_number = serializers.CharField(
        source="purchase_receipt.receipt_number", read_only=True
    )
    reviewed_by_username = serializers.SerializerMethodField()

    class Meta:
        model = MenuPriceProposal
        fields = [
            "id",
            "target_type",
            "target_id",
            "target_name",
            "ingredient",
            "ingredient_name",
            "ingredient_unit",
            "purchase_receipt",
            "purchase_receipt_number",
            "old_unit_cost",
            "new_unit_cost",
            "old_recipe_cost",
            "new_recipe_cost",
            "current_price",
            "suggested_price",
            "status",
            "note",
            "reviewed_by",
            "reviewed_by_username",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_target_id(self, obj):
        if obj.target_type == MenuPriceProposal.TargetType.PRODUCT:
            return obj.cafe_product_id
        return obj.addon_id

    def get_target_name(self, obj):
        target = obj.cafe_product if obj.cafe_product_id else obj.addon
        return target.name if target else None

    def get_reviewed_by_username(self, obj):
        return obj.reviewed_by.get_username() if obj.reviewed_by_id else None


class MenuPriceProposalReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[
            MenuPriceProposal.Status.REVIEWED,
            MenuPriceProposal.Status.DISMISSED,
        ],
        error_messages={
            "invalid_choice": "وضعیت بررسی باید reviewed یا dismissed باشد."
        },
    )
    note = serializers.CharField(required=False, allow_blank=True, default="")


def serialize_supply_order(source, order):
    """Read model for one source supply order; never persisted separately."""
    if source == "roastery":
        items = list(order.items.all())
        receipt = order.purchase_receipt if order.purchase_receipt_id else None
        return {
            "id": f"roastery-{order.pk}",
            "source": "roastery",
            "source_order_id": order.pk,
            "order_number": order.order_number,
            "supplier_id": order.roastery_id,
            "supplier_name": order.roastery.name,
            "status": order.order_status,
            "status_display": order.get_order_status_display(),
            "payment_status": order.payment_status or "",
            "subtotal": order.subtotal,
            "shipping_cost": order.shipping_cost,
            "total": order.total_price,
            "item_count": len(items),
            "purchase_receipt_id": order.purchase_receipt_id,
            "purchase_receipt_number": receipt.receipt_number if receipt else None,
            "received_at": order.received_at,
            # Roastery receiving has no per-line discrepancy yet; keep the same
            # keys as the distributor shape so clients can branch uniformly.
            "has_discrepancy": False,
            "can_confirm_delivery": order.order_status == "delivered"
            and not order.purchase_receipt_id,
            "can_cancel": order.order_status == "registered"
            and not order.purchase_receipt_id,
            "items": [
                {
                    "id": item.pk,
                    "name": item.product_name,
                    "package_label": item.package_size,
                    "quantity": item.quantity,
                    "received_quantity": None,
                    "rejected_quantity": 0,
                    "shortfall_quantity": None,
                    "discrepancy_note": "",
                    "unit_price": item.unit_price,
                    "line_total": item.total_price,
                }
                for item in items
            ],
            "created_at": order.created_at,
            "updated_at": order.updated_at,
        }
    items = list(order.items.all())
    receipt = order.purchase_receipt if order.purchase_receipt_id else None
    return {
        "id": f"distributor-{order.pk}",
        "source": "distributor",
        "source_order_id": order.pk,
        "order_number": order.order_number,
        "supplier_id": order.distributor_id,
        "supplier_name": order.distributor.name,
        "status": order.status,
        "status_display": order.get_status_display(),
        "payment_status": order.payment_status,
        "subtotal": order.subtotal,
        "shipping_cost": order.shipping_fee,
        "total": order.total,
        "item_count": len(items),
        "purchase_receipt_id": order.purchase_receipt_id,
        "purchase_receipt_number": receipt.receipt_number if receipt else None,
        "received_at": order.received_at,
        "has_discrepancy": any(
            item.received_quantity is not None
            and (
                item.rejected_quantity > 0
                or item.quantity - item.received_quantity - item.rejected_quantity > 0
            )
            for item in items
        ),
        "can_confirm_delivery": order.status == "delivered"
        and order.received_at is None
        and not order.purchase_receipt_id,
        "can_cancel": order.status in {"pending", "accepted", "processing"}
        and not order.purchase_receipt_id,
        "items": [
            {
                "id": item.pk,
                "name": item.product_name,
                "package_label": item.package_label,
                "quantity": item.quantity,
                "received_quantity": item.received_quantity,
                "rejected_quantity": item.rejected_quantity,
                "shortfall_quantity": (
                    None
                    if item.received_quantity is None
                    else item.quantity - item.received_quantity - item.rejected_quantity
                ),
                "discrepancy_note": item.discrepancy_note,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            }
            for item in items
        ],
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


class CafePaymentMethodSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_code_display", read_only=True)

    class Meta:
        model = CafePaymentMethod
        fields = ["code", "label", "is_enabled"]
        read_only_fields = fields


class CafePaymentMethodsUpdateSerializer(serializers.Serializer):
    enabled_codes = serializers.ListField(
        child=serializers.ChoiceField(
            choices=CafeInvoice.PaymentMethod.choices,
            error_messages={"invalid_choice": "کد روش پرداخت معتبر نیست."},
        ),
        allow_empty=False,
        error_messages={"empty": "حداقل یک روش پرداخت باید فعال باشد."},
    )


def _validate_timezone_value(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise serializers.ValidationError("منطقه زمانی معتبر نیست.")
    return value


class CafeOperationalSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafeOperationalSettings
        fields = [
            "timezone",
            "allow_negative_stock",
            "allow_discounts",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate_timezone(self, value):
        return _validate_timezone_value(value)


class CafeSettingsSerializer(serializers.Serializer):
    brand_color = serializers.CharField(
        max_length=7,
        required=False,
        allow_blank=True,
        validators=[HEX_COLOR_VALIDATOR],
    )
    tax_rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        min_value=Decimal("0"),
        max_value=Decimal("100"),
    )
    timezone = serializers.CharField(max_length=64, required=False)
    allow_negative_stock = serializers.BooleanField(required=False)
    allow_discounts = serializers.BooleanField(required=False)

    def validate_timezone(self, value):
        return _validate_timezone_value(value)


class RecipeImportRowSerializer(serializers.ModelSerializer):
    product_name_resolved = serializers.SerializerMethodField()
    ingredient_name_resolved = serializers.SerializerMethodField()

    class Meta:
        model = RecipeImportRow
        fields = [
            "id",
            "row_number",
            "product_name",
            "ingredient_name",
            "quantity",
            "yield_quantity",
            "yield_unit",
            "product",
            "ingredient",
            "product_name_resolved",
            "ingredient_name_resolved",
            "status",
            "errors",
            "is_ignored",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_product_name_resolved(self, obj):
        return obj.product.name if obj.product_id else None

    def get_ingredient_name_resolved(self, obj):
        return obj.ingredient.name if obj.ingredient_id else None


class RecipeImportRowUpdateSerializer(serializers.Serializer):
    product_name = serializers.CharField(max_length=180, required=False, allow_blank=True)
    ingredient_name = serializers.CharField(
        max_length=180, required=False, allow_blank=True
    )
    quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, required=False, allow_null=True
    )
    yield_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, required=False, allow_null=True
    )
    yield_unit = serializers.CharField(max_length=40, required=False, allow_blank=True)
    is_ignored = serializers.BooleanField(required=False)

    def validate_quantity(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("مقدار مصرف باید بزرگ‌تر از صفر باشد.")
        return value

    def validate_yield_quantity(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("مقدار خروجی باید بزرگ‌تر از صفر باشد.")
        return value


class RecipeImportJobSerializer(serializers.ModelSerializer):
    rows = RecipeImportRowSerializer(many=True, read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = RecipeImportJob
        fields = [
            "id",
            "original_filename",
            "sheet_name",
            "status",
            "total_rows",
            "valid_rows",
            "review_rows",
            "skipped_rows",
            "result",
            "created_by",
            "created_by_name",
            "rows",
            "validated_at",
            "committed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj):
        user = obj.created_by
        if user is None:
            return ""
        return user.get_full_name() or user.get_username()
