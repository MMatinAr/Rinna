# Generated for digital menu settings and cashier approval of guest orders.
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cafes", "0004_cafecart_cafecartitem_cafecartitemaddon_cafeorder_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="DigitalMenuSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("theme", models.CharField(choices=[("minimal", "مینیمال"), ("classic", "کلاسیک"), ("modern", "مدرن"), ("editorial", "مجله‌ای")], default="minimal", max_length=20)),
                ("appearance", models.CharField(choices=[("light", "روشن"), ("dark", "تاریک"), ("system", "هماهنگ با دستگاه")], default="light", max_length=20)),
                ("show_images", models.BooleanField(default=False)),
                ("show_prices", models.BooleanField(default=True)),
                ("show_unavailable", models.BooleanField(default=False)),
                ("is_published", models.BooleanField(default=False)),
                ("ordering_enabled", models.BooleanField(default=False)),
                ("qr_mode", models.CharField(choices=[("single", "QR عمومی کافه"), ("per_table", "QR اختصاصی هر میز")], default="single", max_length=20)),
                ("require_table_number", models.BooleanField(default=True)),
                ("qr_color_mode", models.CharField(choices=[("black", "مشکی"), ("brand", "رنگ سازمانی"), ("custom", "رنگ دلخواه")], default="brand", max_length=20)),
                ("qr_custom_color", models.CharField(default="#202020", max_length=7, validators=[django.core.validators.RegexValidator(message="رنگ باید به شکل #RRGGBB باشد.", regex="^#[0-9A-Fa-f]{6}$")])),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("cafe", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="digital_menu_settings", to="cafes.cafe")),
            ],
        ),
        migrations.AlterField(
            model_name="cafeorder",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending_approval", "در انتظار تأیید صندوق"),
                    ("registered", "تأییدشده"),
                    ("preparing", "در حال آماده‌سازی"),
                    ("served", "سروشده"),
                    ("cancelled", "لغوشده"),
                    ("rejected", "ردشده"),
                ],
                default="pending_approval",
                max_length=20,
            ),
        ),
    ]
