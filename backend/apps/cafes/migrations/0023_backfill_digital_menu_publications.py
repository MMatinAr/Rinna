from django.db import migrations


def backfill_published_menus(apps, schema_editor):
    """No-op on purpose.

    The historical backfill moved to ``0026_fix_digital_menu_publication_backfill``
    which rebuilds the snapshot from migration-state models only (no live
    service imports), excludes products of inactive categories, creates a
    missing settings row and advances the version when older publications
    exist. Databases that already ran an earlier version of this migration are
    repaired by 0026 as well.
    """


class Migration(migrations.Migration):

    dependencies = [
        ("cafes", "0022_digitalmenupublication_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_published_menus, migrations.RunPython.noop),
    ]
