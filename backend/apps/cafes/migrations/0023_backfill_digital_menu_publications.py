from django.db import migrations


def backfill_published_menus(apps, schema_editor):
    """Give every already-published cafe a first versioned publication.

    Before 0022 a cafe was public when DigitalMenuSettings.is_published was
    True (or it had no settings row). Missing rows were intentionally left
    unpublished; settings explicitly marked as published get a version 1.
    """
    from apps.cafes.models import Cafe
    from apps.cafes.services import publish_digital_menu

    HistoricalSettings = apps.get_model("cafes", "DigitalMenuSettings")
    cafe_ids = list(
        HistoricalSettings.objects.filter(
            is_published=True, active_publication__isnull=True
        ).values_list("cafe_id", flat=True)
    )
    for cafe in Cafe.objects.filter(pk__in=cafe_ids):
        publish_digital_menu(
            cafe,
            note="نسخهٔ اولیه (انتقال منوهای منتشرشدهٔ قبلی)",
        )


class Migration(migrations.Migration):

    dependencies = [
        ("cafes", "0022_digitalmenupublication_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_published_menus, migrations.RunPython.noop),
    ]
