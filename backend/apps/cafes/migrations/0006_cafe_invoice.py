# Persistent POS invoice created after a guest order is accepted.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cafes", "0005_digital_menu_settings_and_order_approval"),
    ]

    operations = [
        migrations.CreateModel(
            name="CafeInvoice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("invoice_number", models.CharField(max_length=32, unique=True)),
                ("status", models.CharField(choices=[("pending_payment", "در انتظار پرداخت"), ("paid", "پرداخت‌شده"), ("cancelled", "لغوشده")], default="pending_payment", max_length=24)),
                ("subtotal", models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ("total_price", models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("paid_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("cafe", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="invoices", to="cafes.cafe")),
                ("order", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="invoice", to="cafes.cafeorder")),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
        migrations.AddConstraint(
            model_name="cafeinvoice",
            constraint=models.CheckConstraint(condition=models.Q(("subtotal__gte", 0), ("total_price__gte", 0)), name="chk_cafe_invoice_totals_nonneg"),
        ),
    ]
