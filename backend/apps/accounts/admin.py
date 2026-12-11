from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "RINNA",
            {"fields": ("phone", "created_at", "updated_at")},
        ),
    )
    readonly_fields = ("created_at", "updated_at")
