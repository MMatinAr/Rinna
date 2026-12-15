from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):
    dependencies = [
        ("cafes", "0007_cafeorder_inventory_deducted_at_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="digitalmenusettings",
            name="qr_background_mode",
            field=models.CharField(
                choices=[
                    ("transparent", "شفاف"),
                    ("black", "مشکی"),
                    ("white", "سفید"),
                    ("brand", "رنگ سازمانی"),
                    ("custom", "رنگ دلخواه"),
                ],
                default="white",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="digitalmenusettings",
            name="qr_custom_background",
            field=models.CharField(
                default="#ffffff",
                max_length=7,
                validators=[django.core.validators.RegexValidator(
                    regex="^#[0-9A-Fa-f]{6}$",
                    message="کد رنگ باید به شکل HEX معتبر باشد.",
                )],
            ),
        ),
        migrations.AddField(
            model_name="digitalmenusettings",
            name="complementary_color",
            field=models.CharField(
                default="#c9a66b",
                max_length=7,
                validators=[django.core.validators.RegexValidator(
                    regex="^#[0-9A-Fa-f]{6}$",
                    message="کد رنگ باید به شکل HEX معتبر باشد.",
                )],
            ),
        ),
    ]
