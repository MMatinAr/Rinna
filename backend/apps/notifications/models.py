from django.db import models


class SmsMessage(models.Model):
    """One SMS waiting in the outbox; a real provider will drain the queue later."""

    class Purpose(models.TextChoices):
        CAFE_EMPLOYEE_INVITATION = (
            "cafe_employee_invitation",
            "دعوت همکاری کافه",
        )
        REGISTRATION_OTP = (
            "registration_otp",
            "کد تأیید ثبت‌نام",
        )

    class Status(models.TextChoices):
        QUEUED = "queued", "در صف ارسال"
        SENT = "sent", "ارسال‌شده"
        FAILED = "failed", "ارسال‌ناموفق"

    phone = models.CharField(max_length=32)
    body = models.TextField()
    purpose = models.CharField(max_length=50, choices=Purpose.choices)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.QUEUED
    )
    metadata = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.phone} — {self.get_purpose_display()}"
