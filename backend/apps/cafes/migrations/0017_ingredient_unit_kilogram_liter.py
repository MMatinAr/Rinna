from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cafes", "0016_addon_recipe_version_cafeinvoiceitem_recipe_version_and_more"),
    ]
    operations = [
        migrations.AlterField(
            model_name="ingredient",
            name="unit",
            field=models.CharField(
                choices=[
                    ("gram", "گرم"),
                    ("kilogram", "کیلوگرم"),
                    ("milliliter", "میلی‌لیتر"),
                    ("liter", "لیتر"),
                    ("piece", "عدد"),
                ],
                max_length=20,
            ),
        ),
    ]
