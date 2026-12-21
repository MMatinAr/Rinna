from django.contrib import admin

from .models import SmsMessage


@admin.register(SmsMessage)
class SmsMessageAdmin(admin.ModelAdmin):
    list_display = ["phone", "purpose", "status", "created_at"]
    list_filter = ["purpose", "status"]
    readonly_fields = ["created_at", "updated_at"]
