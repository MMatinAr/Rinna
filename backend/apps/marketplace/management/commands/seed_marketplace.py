from django.core.management.base import BaseCommand

from apps.marketplace.models import Category, Product, Supplier

SUPPLIERS = [
    ("رستری نمونه", "رُست و عرضه عمده قهوه برای کافه‌ها", ""),
    ("تأمین‌کننده نمونه", "تأمین سیروپ و مواد اولیه نوشیدنی", ""),
    ("مواد اولیه کافه", "تأمین پودر شکلات و مواد اولیه قنادی", ""),
    ("بازار تخصصی", "تأمین چای و پودرهای نوشیدنی تخصصی", ""),
]

CATEGORIES = ["قهوه", "سیروپ", "شکلات", "پودر نوشیدنی"]

PRODUCTS = [
    (
        "دانه قهوه عربیکا",
        "قهوه",
        "رستری نمونه",
        890_000,
        "کیلوگرم",
        "https://images.unsplash.com/photo-1442512595331-e89e73853f31?auto=format&fit=crop&w=700&q=85",
    ),
    (
        "سیروپ وانیل",
        "سیروپ",
        "تأمین‌کننده نمونه",
        245_000,
        "بطری",
        "https://images.unsplash.com/photo-1608270586620-248524c67de9?auto=format&fit=crop&w=700&q=85",
    ),
    (
        "پودر شکلات",
        "شکلات",
        "مواد اولیه کافه",
        310_000,
        "بسته",
        "https://images.unsplash.com/photo-1511920170033-f8396924c348?auto=format&fit=crop&w=700&q=85",
    ),
    (
        "پودر چای ماسالا",
        "پودر نوشیدنی",
        "بازار تخصصی",
        275_000,
        "بسته",
        "https://images.unsplash.com/photo-1571934811356-5cc061b6821f?auto=format&fit=crop&w=700&q=85",
    ),
]


class Command(BaseCommand):
    help = "Seed marketplace suppliers, categories and demo products (idempotent)."

    def handle(self, *args, **options):
        suppliers = {}
        for name, description, image_url in SUPPLIERS:
            supplier, _ = Supplier.objects.update_or_create(
                name=name,
                defaults={"description": description, "image_url": image_url},
            )
            suppliers[name] = supplier

        categories = {}
        for name in CATEGORIES:
            category, _ = Category.objects.get_or_create(name=name)
            categories[name] = category

        for name, category_name, supplier_name, price, unit, image_url in PRODUCTS:
            Product.objects.update_or_create(
                name=name,
                supplier=suppliers[supplier_name],
                defaults={
                    "category": categories[category_name],
                    "price": price,
                    "unit": unit,
                    "image_url": image_url,
                    "available": True,
                    "is_active": True,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(suppliers)} suppliers, {len(categories)} categories, "
                f"{len(PRODUCTS)} products."
            )
        )
