from django.contrib import admin

from .models import (
    Business,
    BusinessDistributor,
    BusinessProduct,
    Category,
    Product,
    Supplier,
    WholesaleCart,
    WholesaleCartItem,
    WholesaleOrder,
    WholesaleOrderItem,
    WholesaleReview,
)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ["name", "is_active", "created_at"]
    list_filter = ["is_active"]
    search_fields = ["name"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "supplier", "price", "unit", "available", "is_active"]
    list_filter = ["is_active", "available", "category"]
    search_fields = ["name"]
    autocomplete_fields = ["supplier", "category"]


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ["name", "type", "city", "owner", "status", "is_active"]
    list_filter = ["type", "status", "is_active"]
    search_fields = ["name", "city", "owner__username", "owner_name"]


@admin.register(BusinessProduct)
class BusinessProductAdmin(admin.ModelAdmin):
    list_display = ["name", "business", "category", "base_price", "moq", "stock", "is_active"]
    list_filter = ["is_active", "category"]
    search_fields = ["name", "sku", "business__name"]


@admin.register(BusinessDistributor)
class BusinessDistributorAdmin(admin.ModelAdmin):
    list_display = ["business", "distributor", "is_active", "estimated_days"]
    list_filter = ["is_active"]


class WholesaleOrderItemInline(admin.TabularInline):
    model = WholesaleOrderItem
    extra = 0
    readonly_fields = ["product_name", "unit", "quantity", "unit_price", "line_total"]


@admin.register(WholesaleOrder)
class WholesaleOrderAdmin(admin.ModelAdmin):
    list_display = ["order_number", "business", "buyer_name", "status", "total", "created_at"]
    list_filter = ["status"]
    search_fields = ["order_number", "buyer_name", "buyer_phone", "business__name"]
    inlines = [WholesaleOrderItemInline]


@admin.register(WholesaleCart)
class WholesaleCartAdmin(admin.ModelAdmin):
    list_display = ["buyer", "updated_at"]


@admin.register(WholesaleCartItem)
class WholesaleCartItemAdmin(admin.ModelAdmin):
    list_display = ["cart", "product", "quantity"]


@admin.register(WholesaleReview)
class WholesaleReviewAdmin(admin.ModelAdmin):
    list_display = ["business", "order", "rating", "created_at"]
    list_filter = ["rating"]
    search_fields = ["comment", "business__name", "order__order_number"]
