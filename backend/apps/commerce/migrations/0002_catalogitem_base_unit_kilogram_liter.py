from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("commerce", "0001_initial"),
    ]
    operations = [
        migrations.AlterField(
            model_name="catalogitem",
            name="base_unit",
            field=models.CharField(
                choices=[
                    ("gram", "گرم"),
                    ("kilogram", "کیلوگرم"),
                    ("milliliter", "میلی‌لیتر"),
                    ("liter", "لیتر"),
                    ("piece", "عدد"),
                ],
                default="piece",
                max_length=24,
            ),
        ),
    ]
