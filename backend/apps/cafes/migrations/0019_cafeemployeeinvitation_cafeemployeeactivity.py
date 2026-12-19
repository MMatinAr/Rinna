import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("cafes", "0018_alter_purchasereceiptitem_unit"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="CafeEmployeeInvitation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("token_hash", models.CharField(max_length=64, unique=True)),
                ("status", models.CharField(choices=[("pending", "در انتظار پذیرش"), ("accepted", "پذیرفته‌شده"), ("revoked", "لغوشده"), ("expired", "منقضی‌شده")], default="pending", max_length=20)),
                ("expires_at", models.DateTimeField()),
                ("accepted_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("cafe", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="employee_invitations", to="cafes.cafe")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="created_cafe_employee_invitations", to=settings.AUTH_USER_MODEL)),
                ("membership", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="invitations", to="cafes.cafeemployee")),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
        migrations.CreateModel(
            name="CafeEmployeeActivity",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(choices=[("invited", "دعوت شد"), ("invitation_resent", "ارسال مجدد دعوت"), ("invitation_accepted", "پذیرش دعوت"), ("role_changed", "تغییر نقش"), ("deactivated", "غیرفعال شد"), ("reactivated", "فعال شد"), ("removed", "حذف دسترسی"), ("sessions_revoked", "ابطال نشست‌ها")], max_length=30)),
                ("details", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="cafe_employee_activities", to=settings.AUTH_USER_MODEL)),
                ("cafe", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="employee_activities", to="cafes.cafe")),
                ("membership", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="activities", to="cafes.cafeemployee")),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
        migrations.AddConstraint(
            model_name="cafeemployeeinvitation",
            constraint=models.UniqueConstraint(condition=models.Q(status="pending"), fields=("membership",), name="uq_pending_invitation_per_membership"),
        ),
    ]
