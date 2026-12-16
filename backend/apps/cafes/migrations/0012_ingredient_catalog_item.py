from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("cafes", "0011_purchase_receipts"),
        ("commerce", "0001_initial"),
    ]
    operations = [
        migrations.AddField(
            model_name="ingredient",
            name="catalog_item",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="cafe_ingredients", to="commerce.catalogitem"),
        ),
    ]
