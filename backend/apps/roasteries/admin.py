from django import forms
from django.contrib import admin

from .models import (
    Roastery,
    RoasteryEmployee,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryShippingMethod,
)
from .services import ensure_owner_membership


class RoasteryAdminForm(forms.ModelForm):
    class Meta:
        model = Roastery
        fields = "__all__"

    def clean_owner(self):
        owner = self.cleaned_data["owner"]
        conflict = (
            RoasteryEmployee.objects.filter(user=owner)
            .exclude(roastery=self.instance.pk)
            .exists()
        )
        if conflict:
            raise forms.ValidationError("این کاربر پیش‌تر کارمند رستری دیگری است.")
        return owner


@admin.register(Roastery)
class RoasteryAdmin(admin.ModelAdmin):
    form = RoasteryAdminForm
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
    list_display = ["name", "roastery", "shipping_cost", "is_active"]
    list_filter = ["is_active", "roastery"]
    search_fields = ["name", "roastery__name"]
    readonly_fields = ["created_at", "updated_at"]
