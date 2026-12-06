from django.contrib import admin

from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "role", "status", "created_at"]
    list_filter = ["role", "status", "created_at"]
    search_fields = ["name", "phone"]
    readonly_fields = ["created_at"]
