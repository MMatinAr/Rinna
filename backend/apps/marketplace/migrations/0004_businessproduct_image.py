# Generated for business product image uploads.

from django.db import migrations, models


def clear_legacy_image_urls(apps, schema_editor):
    """Stored values were external URLs, not uploaded files."""
    BusinessProduct = apps.get_model("marketplace", "BusinessProduct")
    BusinessProduct.objects.exclude(image_url="").update(image_url="")


class Migration(migrations.Migration):

    dependencies = [
        ("marketplace", "0003_coffeemarketarticle"),
    ]

    operations = [
        migrations.RunPython(clear_legacy_image_urls, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="businessproduct",
            name="image_url",
        ),
        migrations.AddField(
            model_name="businessproduct",
            name="image",
            field=models.ImageField(blank=True, upload_to="business-products/"),
        ),
    ]
