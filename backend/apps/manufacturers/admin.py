from django.contrib import admin

from .models import (
    Invitation,
    Manufacturer,
    ManufacturerCatalogProduct,
    ManufacturerDistributor,
    ManufacturerMembership,
    ManufacturerPriceList,
    ManufacturerPriceListItem,
    ManufacturerRegion,
)


class ManufacturerMembershipInline(admin.TabularInline):
    model = ManufacturerMembership
    extra = 1


@admin.register(Manufacturer)
class ManufacturerAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "city", "province", "is_active", "created_at"]
    list_filter = ["is_active", "province"]
    search_fields = ["name", "owner__username", "city", "province"]
    inlines = [ManufacturerMembershipInline]


@admin.register(ManufacturerCatalogProduct)
class ManufacturerCatalogProductAdmin(admin.ModelAdmin):
    list_display = ["name", "manufacturer", "category", "base_price", "currency", "status"]
    list_filter = ["status", "currency"]
    search_fields = ["name", "barcode", "manufacturer__name"]


@admin.register(ManufacturerDistributor)
class ManufacturerDistributorAdmin(admin.ModelAdmin):
    list_display = ["manufacturer", "distributor", "is_active", "created_at"]
    list_filter = ["is_active"]


@admin.register(ManufacturerRegion)
class ManufacturerRegionAdmin(admin.ModelAdmin):
    list_display = ["name", "manufacturer", "city", "province"]
    filter_horizontal = ["distributors"]


@admin.register(ManufacturerPriceList)
class ManufacturerPriceListAdmin(admin.ModelAdmin):
    list_display = ["manufacturer", "version", "status", "effective_from", "effective_until"]
    list_filter = ["status"]


@admin.register(ManufacturerPriceListItem)
class ManufacturerPriceListItemAdmin(admin.ModelAdmin):
    list_display = ["price_list", "product", "base_price", "currency"]


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ["manufacturer", "target_type", "target_id", "target_name", "status", "expires_at"]
    list_filter = ["target_type"]
    search_fields = ["target_name", "target_id"]
