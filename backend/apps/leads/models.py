from django.db import models


class Lead(models.Model):
    class Role(models.TextChoices):
        CAFE = "cafe", "Cafe"
        SUPPLIER = "supplier", "Supplier"
        ROASTERY = "roastery", "Roastery"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        ARCHIVED = "archived", "Archived"

    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)
    role = models.CharField(max_length=20, choices=Role.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_role_display()})"
