from django.contrib import admin

from .models import (
    Roastery,
    RoasteryEmployee,
    RoasteryPartnershipRequest,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryPurchaseOrderItem,
    RoasteryShippingMethod,
)
from .admin_mixins import PartnershipRequestReviewMixin
from .services import (
    approve_partnership_request,
    ensure_owner_membership,
    reject_partnership_request,
)


@admin.register(Roastery)
class RoasteryAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "status", "owner", "created_at"]
    list_filter = ["status", "city"]
    search_fields = ["name", "slug"]
    readonly_fields = ["created_at", "updated_at"]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        ensure_owner_membership(obj)


@admin.register(RoasteryEmployee)
class RoasteryEmployeeAdmin(admin.ModelAdmin):
    list_display = ["user", "roastery", "role", "is_active", "created_at"]
    list_filter = ["role", "is_active", "roastery"]
    search_fields = ["user__username", "roastery__name"]
    readonly_fields = ["created_at", "updated_at"]


class RoasteryProductVariantInline(admin.TabularInline):
    model = RoasteryProductVariant
    extra = 0


@admin.register(RoasteryProduct)
class RoasteryProductAdmin(admin.ModelAdmin):
    list_display = ["name", "roastery", "product_code", "publication_status", "roast_level"]
    list_filter = ["publication_status", "roast_level", "origin_type", "roastery"]
    search_fields = ["name", "product_code", "roastery__name"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [RoasteryProductVariantInline]


@admin.register(RoasteryProductVariant)
class RoasteryProductVariantAdmin(admin.ModelAdmin):
    list_display = [
        "roastery_product",
        "quantity",
        "unit",
        "price",
        "stock_quantity",
        "is_active",
    ]
    list_filter = ["unit", "is_active"]
    search_fields = ["roastery_product__name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(RoasteryShippingMethod)
class RoasteryShippingMethodAdmin(admin.ModelAdmin):
    list_display = ["name", "roastery", "method_type", "shipping_cost", "is_active"]
    list_filter = ["method_type", "is_active", "roastery"]
    search_fields = ["name", "roastery__name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(RoasteryPartnershipRequest)
class RoasteryPartnershipRequestAdmin(
    PartnershipRequestReviewMixin, admin.ModelAdmin
):
    list_display = [
        "roastery_name",
        "manager_full_name",
        "phone",
        "city",
        "applicant",
        "status",
    ]
    list_filter = ["status", "city"]
    search_fields = [
        "roastery_name",
        "manager_full_name",
        "phone",
        "applicant__username",
    ]
    readonly_fields = [
        "roastery_name",
        "manager_full_name",
        "phone",
        "city",
        "applicant",
        "status",
        "roastery",
        "reviewed_by",
        "reviewed_at",
        "created_at",
        "updated_at",
    ]
    fields = readonly_fields
    approve_service = staticmethod(approve_partnership_request)
    reject_service = staticmethod(reject_partnership_request)


class RoasteryPurchaseOrderItemInline(admin.TabularInline):
    model = RoasteryPurchaseOrderItem
    extra = 0
    readonly_fields = [
        "roastery_product_variant",
        "product_name",
        "package_size",
        "unit_price",
        "quantity",
        "total_price",
    ]


@admin.register(RoasteryPurchaseOrder)
class RoasteryPurchaseOrderAdmin(admin.ModelAdmin):
    list_display = [
        "order_number",
        "roastery",
        "recipient_name",
        "order_status",
        "total_price",
        "created_at",
    ]
    list_filter = ["order_status", "roastery"]
    search_fields = ["order_number", "recipient_name", "recipient_phone"]
    readonly_fields = ["order_number", "created_at", "updated_at"]
    inlines = [RoasteryPurchaseOrderItemInline]
