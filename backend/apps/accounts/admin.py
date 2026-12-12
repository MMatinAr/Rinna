from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Customer, CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "RINNA",
            {"fields": ("phone", "created_at", "updated_at")},
        ),
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["user", "province", "city", "created_at"]
    search_fields = ["user__username", "user__phone"]
    readonly_fields = ["created_at", "updated_at"]
