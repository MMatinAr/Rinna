from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("roasteries", "0013_remove_roasterycart_uq_active_cart_per_roastery_customer_and_more"),
        ("commerce", "0001_initial"),
    ]
    operations = [
        migrations.AddField(
            model_name="roasteryproductvariant",
            name="catalog_item",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="roastery_variants", to="commerce.catalogitem"),
        ),
    ]
