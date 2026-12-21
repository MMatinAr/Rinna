from django.db import migrations


def backfill_opening_stock(apps, schema_editor):
    """Give existing variants an opening ledger row for their current stock.

    Variants created before the inventory ledger existed have no movements;
    without this row their history starts empty instead of at the stock they
    already held when the ledger was deployed.
    """
    Variant = apps.get_model("roasteries", "RoasteryProductVariant")
    Movement = apps.get_model("roasteries", "RoasteryInventoryMovement")
    with_movements = set(
        Movement.objects.values_list("variant_id", flat=True).distinct()
    )
    for variant in (
        Variant.objects.filter(stock_quantity__gt=0)
        .select_related("roastery_product")
        .order_by("pk")
    ):
        if variant.pk in with_movements:
            continue
        Movement.objects.create(
            roastery_id=variant.roastery_product.roastery_id,
            variant=variant,
            movement_type="opening",
            quantity_delta=variant.stock_quantity,
            stock_after=variant.stock_quantity,
            reference="",
            note="موجودی اولیه هنگام استقرار دفتر گردش موجودی",
            created_by=None,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("roasteries", "0017_variants_display_payment_pickup_review_moderation"),
    ]

    operations = [
        migrations.RunPython(backfill_opening_stock, migrations.RunPython.noop),
    ]
