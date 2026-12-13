from django.contrib import admin

from .models import (
    Addon,
    Cafe,
    CafeEmployee,
    CafePartnershipRequest,
    CafeProduct,
    CafeProductAddon,
    CafeTable,
    ProductCategory,
)


@admin.register(Cafe)
class CafeAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "is_active", "created_at"]
    list_filter = ["is_active", "city"]
    search_fields = ["name", "slug"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(CafeEmployee)
class CafeEmployeeAdmin(admin.ModelAdmin):
    list_display = ["user", "cafe", "role", "is_active", "created_at"]
    list_filter = ["role", "is_active", "cafe"]
    search_fields = ["user__username", "cafe__name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(CafeTable)
class CafeTableAdmin(admin.ModelAdmin):
    list_display = ["cafe", "table_number", "name", "capacity", "is_active"]
    list_filter = ["is_active", "cafe"]
    search_fields = ["table_number", "name", "cafe__name"]
    readonly_fields = ["qr_token", "created_at", "updated_at"]


@admin.register(CafePartnershipRequest)
class CafePartnershipRequestAdmin(admin.ModelAdmin):
    list_display = ["cafe_name", "manager_full_name", "phone", "city", "status"]
    list_filter = ["status", "city"]
    search_fields = ["cafe_name", "manager_full_name", "phone"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "cafe", "sort_order", "is_active"]
    list_filter = ["is_active", "cafe"]
    search_fields = ["name", "cafe__name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(CafeProduct)
class CafeProductAdmin(admin.ModelAdmin):
    list_display = ["name", "cafe", "category", "price", "status"]
    list_filter = ["status", "cafe"]
    search_fields = ["name", "cafe__name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(Addon)
class AddonAdmin(admin.ModelAdmin):
    list_display = ["name", "cafe", "price", "status"]
    list_filter = ["status", "cafe"]
    search_fields = ["name", "cafe__name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(CafeProductAddon)
class CafeProductAddonAdmin(admin.ModelAdmin):
    list_display = ["cafe_product", "addon"]
    list_filter = ["cafe_product__cafe"]
    search_fields = ["cafe_product__name", "addon__name"]
