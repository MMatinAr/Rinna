from django.db import migrations, models


def forwards_coffee_type_codes(apps, schema_editor):
    RoasteryProduct = apps.get_model("roasteries", "RoasteryProduct")
    for product in RoasteryProduct.objects.all().only("id", "coffee_type"):
        raw = (product.coffee_type or "").strip()
        lowered = raw.lower()
        if not raw:
            mapped = ""
        elif lowered in {"arabica", "عربیکا"} or (
            "عربیکا" in raw and "روبوستا" not in raw
        ):
            mapped = "arabica"
        elif lowered in {"robusta", "روبوستا"} or (
            "روبوستا" in raw and "عربیکا" not in raw
        ):
            mapped = "robusta"
        elif lowered == "blend" or "ترکیب" in raw or (
            "عربیکا" in raw and "روبوستا" in raw
        ):
            mapped = "blend"
        else:
            mapped = ""
        if mapped != product.coffee_type:
            product.coffee_type = mapped
            product.save(update_fields=["coffee_type"])


def backwards_coffee_type_labels(apps, schema_editor):
    RoasteryProduct = apps.get_model("roasteries", "RoasteryProduct")
    labels = {
        "arabica": "عربیکا",
        "robusta": "روبوستا",
        "blend": "ترکیب عربیکا و روبوستا",
    }
    for product in RoasteryProduct.objects.all().only("id", "coffee_type"):
        if product.coffee_type in labels:
            product.coffee_type = labels[product.coffee_type]
            product.save(update_fields=["coffee_type"])


class Migration(migrations.Migration):

    dependencies = [
        ('roasteries', '0018_backfill_variant_opening_movements'),
    ]

    operations = [
        migrations.AddField(
            model_name='roastery',
            name='instagram_url',
            field=models.URLField(blank=True, default='', max_length=500, verbose_name='صفحه اینستاگرام'),
        ),
        migrations.AddField(
            model_name='roastery',
            name='website_url',
            field=models.URLField(blank=True, default='', max_length=500, verbose_name='وب\u200cسایت'),
        ),
        migrations.RunPython(
            forwards_coffee_type_codes, backwards_coffee_type_labels
        ),
        migrations.AlterField(
            model_name='roasteryproduct',
            name='coffee_type',
            field=models.CharField(blank=True, choices=[('arabica', 'عربیکا'), ('robusta', 'روبوستا'), ('blend', 'ترکیبی (عربیکا و روبوستا)')], help_text='نوع دانهٔ قهوه؛ عربیکا، روبوستا یا ترکیبی.', max_length=20),
        ),
    ]
