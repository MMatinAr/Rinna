from decimal import Decimal

from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def _money(value):
    return str(Decimal(value or 0).quantize(Decimal("0.01")))


def _image_url(value):
    if not value:
        return None
    try:
        return value.url
    except Exception:  # pragma: no cover - storage without a public URL
        return None


def _addon_dict(addon):
    return {
        "id": addon.pk,
        "name": addon.name,
        "description": addon.description,
        "price": _money(addon.price),
    }


def _build_snapshot(apps, cafe):
    """Snapshot the public menu shape using only the migration state models."""
    Settings = apps.get_model("cafes", "DigitalMenuSettings")
    Category = apps.get_model("cafes", "ProductCategory")
    Product = apps.get_model("cafes", "CafeProduct")
    Addon = apps.get_model("cafes", "Addon")
    ProductAddon = apps.get_model("cafes", "CafeProductAddon")
    CompanionGroupOption = apps.get_model("cafes", "CompanionGroupOption")
    ProductCompanionGroup = apps.get_model("cafes", "CafeProductCompanionGroup")

    settings_row = Settings.objects.filter(cafe=cafe).first()
    if settings_row is None:
        settings_row = Settings(cafe=cafe)

    categories = list(
        Category.objects.filter(cafe=cafe, is_active=True).order_by("sort_order", "id")
    )

    active_addons = {
        addon.pk: addon
        for addon in Addon.objects.filter(cafe=cafe, status="active").order_by("id")
    }
    addon_links = {}
    for link in ProductAddon.objects.filter(
        cafe_product__cafe=cafe, addon_id__in=active_addons.keys()
    ).order_by("id"):
        addon = active_addons.get(link.addon_id)
        if addon is not None:
            addon_links.setdefault(link.cafe_product_id, []).append(addon)

    options_by_group = {}
    for option in CompanionGroupOption.objects.filter(
        group__cafe=cafe, addon_id__in=active_addons.keys()
    ).order_by("id"):
        addon = active_addons.get(option.addon_id)
        if addon is not None:
            options_by_group.setdefault(option.group_id, []).append(addon)

    groups_by_product = {}
    for link in (
        ProductCompanionGroup.objects.filter(
            cafe_product__cafe=cafe, group__is_active=True
        )
        .select_related("group")
        .order_by("id")
    ):
        groups_by_product.setdefault(link.cafe_product_id, []).append(link.group)

    def product_dict(product):
        product_addons = addon_links.get(product.pk, [])
        allowed_ids = {addon.pk for addon in product_addons}
        companion_groups = []
        for group in groups_by_product.get(product.pk, []):
            options = [
                addon
                for addon in options_by_group.get(group.pk, [])
                if addon.pk in allowed_ids
            ]
            if not options:
                continue
            option_count = len(options)
            companion_groups.append(
                {
                    "id": group.pk,
                    "name": group.name,
                    "min_select": min(group.min_select, option_count),
                    "max_select": min(group.max_select, option_count),
                    "addons": [_addon_dict(addon) for addon in options],
                }
            )
        return {
            "id": product.pk,
            "name": product.name,
            "description": product.description,
            "image": _image_url(product.image),
            "price": _money(product.price),
            "status": product.status,
            # This migration runs before 0028 adds sort_order, so every
            # backfilled product has the default order.
            "sort_order": 0,
            "is_orderable": product.status == "published",
            "addons": [_addon_dict(addon) for addon in product_addons],
            "companion_groups": companion_groups,
        }

    # Match public_menu(): products of an inactive category are hidden and
    # must not fall into the uncategorized bucket.
    products = (
        Product.objects.filter(
            cafe=cafe, status__in=["published", "unavailable"]
        )
        .filter(Q(category__isnull=True) | Q(category__is_active=True))
        .order_by("id")
    )
    grouped = {category.pk: [] for category in categories}
    uncategorized = []
    for product in products:
        bucket = grouped.get(product.category_id)
        if bucket is None:
            uncategorized.append(product_dict(product))
        else:
            bucket.append(product_dict(product))

    menu_categories = [
        {
            "id": category.pk,
            "name": category.name,
            "description": category.description,
            "sort_order": category.sort_order,
            "products": grouped[category.pk],
        }
        for category in categories
        if grouped[category.pk]
    ]
    return {
        "cafe": {
            "id": cafe.pk,
            "name": cafe.name,
            "slug": cafe.slug,
            "description": cafe.description,
            "logo": _image_url(cafe.logo),
            "brand_color": cafe.brand_color,
            "address_text": cafe.address_text,
            "city": cafe.city,
        },
        "settings": {
            "theme": settings_row.theme,
            "appearance": settings_row.appearance,
            "show_images": settings_row.show_images,
            "show_prices": settings_row.show_prices,
            "show_unavailable": settings_row.show_unavailable,
            "ordering_enabled": settings_row.ordering_enabled,
            "qr_mode": settings_row.qr_mode,
            "require_table_number": settings_row.require_table_number,
            "complementary_color": settings_row.complementary_color,
        },
        "categories": menu_categories,
        "uncategorized_products": uncategorized,
    }


def backfill_published_menus(apps, schema_editor):
    """Publish a first version for cafes that are public but have no active one.

    Runs after 0023 so existing databases (where 0023 was applied earlier)
    and fresh databases end in the same state. Cafes explicitly unpublished
    stay unpublished.
    """
    Cafe = apps.get_model("cafes", "Cafe")
    Settings = apps.get_model("cafes", "DigitalMenuSettings")
    Publication = apps.get_model("cafes", "DigitalMenuPublication")

    hidden_ids = set(
        Settings.objects.filter(is_published=False).values_list("cafe_id", flat=True)
    )
    published_ids = set(
        Settings.objects.filter(
            is_published=True, active_publication__isnull=False
        ).values_list("cafe_id", flat=True)
    )
    for cafe in Cafe.objects.order_by("pk"):
        if cafe.pk in hidden_ids or cafe.pk in published_ids:
            continue
        last = Publication.objects.filter(cafe=cafe).order_by("-version").first()
        version = (last.version if last is not None else 0) + 1
        publication = Publication.objects.create(
            cafe=cafe,
            version=version,
            published_at=timezone.now(),
            published_by=None,
            note="نسخهٔ اولیه (انتقال منوهای منتشرشدهٔ قبلی)",
            snapshot=_build_snapshot(apps, cafe),
        )
        settings_row = Settings.objects.filter(cafe=cafe).first()
        if settings_row is None:
            Settings.objects.create(
                cafe=cafe,
                is_published=True,
                active_publication=publication,
            )
        else:
            settings_row.active_publication = publication
            settings_row.is_published = True
            settings_row.save(update_fields=["active_publication", "is_published"])


class Migration(migrations.Migration):

    dependencies = [
        ("cafes", "0025_purchasereceipt_due_date"),
    ]

    operations = [
        migrations.RunPython(backfill_published_menus, migrations.RunPython.noop),
    ]
