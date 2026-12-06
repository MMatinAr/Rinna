from django.contrib import admin

from .models import Category, Product, Supplier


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
