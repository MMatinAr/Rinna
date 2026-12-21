from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.roasteries.models import (
    Roastery,
    RoasteryEmployee,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryShippingMethod,
)
from apps.roasteries.services import ensure_owner_membership

User = get_user_model()

DEMO_PASSWORD = "Rinna-2026"

USERS = [
    ("owner_active", "09120000001", "مالک", "رستری فعال", False),
    ("staff_active", "09120000002", "کارمند", "رستری فعال", False),
    ("owner_pending", "09120000003", "مالک", "رستری در انتظار", False),
    ("owner_rejected", "09120000004", "مالک", "رستری ردشده", False),
    ("owner_suspended", "09120000005", "مالک", "رستری تعلیق‌شده", False),
    ("outsider", "09120000006", "کاربر", "بدون رستری", False),
    ("platform_admin", "09120000007", "مدیر", "سامانه", True),
]

ROASTERIES = [
    {
        "owner": "owner_active",
        "name": "رستری آفتاب",
        "slug": "aftab-roastery",
        "city": "تهران",
        "landline_phone": "02188001122",
        "mobile_phone": "09120000001",
        "instagram_url": "https://instagram.com/aftab.roastery",
        "website_url": "https://aftab-roastery.example",
        "bio": "رُست تخصصی قهوه‌های تک‌خاستگاه برای کافه‌ها.",
        "status": Roastery.Status.ACTIVE,
    },
    {
        "owner": "owner_pending",
        "name": "رستری سپیده",
        "slug": "sepideh-roastery",
        "city": "اصفهان",
        "landline_phone": "03136001122",
        "mobile_phone": "09120000003",
        "bio": "رستری تازه‌تأسیس در انتظار تأیید مدیر سامانه.",
        "status": Roastery.Status.PENDING,
    },
    {
        "owner": "owner_rejected",
        "name": "رستری باد",
        "slug": "bad-roastery",
        "city": "شیراز",
        "landline_phone": "07132001122",
        "mobile_phone": "09120000004",
        "bio": "درخواست همکاری این رستری رد شده است.",
        "status": Roastery.Status.REJECTED,
    },
    {
        "owner": "owner_suspended",
        "name": "رستری شب",
        "slug": "shab-roastery",
        "city": "مشهد",
        "landline_phone": "05138001122",
        "mobile_phone": "09120000005",
        "bio": "حساب این رستری به دلیل تخلف تعلیق شده است.",
        "status": Roastery.Status.SUSPENDED,
    },
]

EMPLOYEES = [("staff_active", "aftab-roastery")]

PRODUCTS = [
    {
        "roastery": "aftab-roastery",
        "name": "اتیوپی سیدامو",
        "product_code": "ET-SID",
        "coffee_type": RoasteryProduct.CoffeeType.ARABICA,
        "roast_level": RoasteryProduct.RoastLevel.LIGHT,
        "roasted_at": date(2026, 12, 1),
        "description": "قهوه تک‌خاستگاه با اسیدیته روشن و عطر گلی.",
        "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
        "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
        "tasting_notes": "مرکبات، یاس، هلو",
        "brew_recommendation": "V60 با آب ۹۲ درجه و زمان دم ۳ دقیقه",
        "origin": "اتیوپی، سیدامو",
        "processing_method": "شسته",
        "variants": [
            (250, RoasteryProductVariant.Unit.GRAM, "640000.00", 12, True),
            (500, RoasteryProductVariant.Unit.GRAM, "1220000.00", 8, True),
            (1000, RoasteryProductVariant.Unit.GRAM, "2300000.00", 3, True),
        ],
    },
    {
        "roastery": "aftab-roastery",
        "name": "ترکیب خانه",
        "product_code": "BL-01",
        "coffee_type": RoasteryProduct.CoffeeType.BLEND,
        "roast_level": RoasteryProduct.RoastLevel.MEDIUM_DARK,
        "roasted_at": date(2026, 11, 28),
        "description": "بلند روزمره مناسب اسپرسو و نوشیدنی‌های شیری.",
        "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
        "origin_type": RoasteryProduct.OriginType.BLEND,
        "tasting_notes": "شکلات تلخ، فندق",
        "brew_recommendation": "اسپرسو ۱۸ گرم، عصاره‌گیری ۳۰ ثانیه",
        "origin": "برزیل، ویتنام",
        "processing_method": "طبیعی",
        "variants": [
            (250, RoasteryProductVariant.Unit.GRAM, "520000.00", 20, True),
            (1000, RoasteryProductVariant.Unit.GRAM, "1900000.00", 5, True),
        ],
    },
    {
        "roastery": "aftab-roastery",
        "name": "کلمبیا سوپرمو",
        "product_code": "CO-SUP",
        "coffee_type": RoasteryProduct.CoffeeType.ARABICA,
        "roast_level": RoasteryProduct.RoastLevel.MEDIUM,
        "description": "محصول آمادهٔ انتشار که هنوز پیش‌نویس است.",
        "publication_status": RoasteryProduct.PublicationStatus.DRAFT,
        "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
        "tasting_notes": "کارامل، سیب سرخ",
        "brew_recommendation": "کمکس با آب ۹۴ درجه",
        "origin": "کلمبیا، هویلا",
        "processing_method": "شسته",
        "variants": [
            (500, RoasteryProductVariant.Unit.GRAM, "980000.00", 0, True),
        ],
    },
    {
        "roastery": "aftab-roastery",
        "name": "برشته‌کاری قدیمی",
        "product_code": "AR-01",
        "coffee_type": RoasteryProduct.CoffeeType.BLEND,
        "roast_level": RoasteryProduct.RoastLevel.DARK,
        "description": "محصول بایگانی‌شده که دیگر در فهرست فعال نیست.",
        "publication_status": RoasteryProduct.PublicationStatus.ARCHIVED,
        "origin_type": RoasteryProduct.OriginType.BLEND,
        "tasting_notes": "کاکائو، ادویه",
        "brew_recommendation": "فرنچ پرس",
        "origin": "هند، اندونزی",
        "processing_method": "طبیعی",
        "variants": [
            (250, RoasteryProductVariant.Unit.GRAM, "480000.00", 0, False),
        ],
    },
    {
        "roastery": "sepideh-roastery",
        "name": "پیش‌نویس رستری در انتظار",
        "product_code": "PD-01",
        "coffee_type": RoasteryProduct.CoffeeType.ARABICA,
        "roast_level": RoasteryProduct.RoastLevel.LIGHT,
        "description": "رستری در انتظار تأیید اجازهٔ انتشار ندارد.",
        "publication_status": RoasteryProduct.PublicationStatus.DRAFT,
        "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
        "tasting_notes": "گلابی، چای سیاه",
        "brew_recommendation": "V60",
        "origin": "کنیا",
        "processing_method": "شسته",
        "variants": [
            (250, RoasteryProductVariant.Unit.GRAM, "600000.00", 4, True),
        ],
    },
]

SHIPPING_METHODS = [
    ("aftab-roastery", "پیک شهری", "ارسال با پیک در محدوده شهر", "45000.00", "همان روز", True),
    ("aftab-roastery", "پست پیشتاز", "ارسال به سراسر کشور", "65000.00", "۲ تا ۳ روز کاری", True),
    ("aftab-roastery", "تحویل حضوری", "تحویل در محل رستری", "0.00", "با هماهنگی قبلی", False),
]


class Command(BaseCommand):
    help = "Seed demo users, roasteries, products, variants and shipping methods (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        # Every demo account shares one known password, so keep this out of production.
        if not settings.DEBUG:
            raise CommandError("این دستور فقط در حالت توسعه قابل اجرا است.")

        users = {}
        for username, phone, first_name, last_name, is_superuser in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "phone": phone,
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_staff": is_superuser,
                    "is_superuser": is_superuser,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
            users[username] = user

        roasteries = {}
        for data in ROASTERIES:
            roastery, _ = Roastery.objects.update_or_create(
                slug=data["slug"],
                defaults={
                    "owner": users[data["owner"]],
                    "name": data["name"],
                    "city": data["city"],
                    "landline_phone": data["landline_phone"],
                    "mobile_phone": data["mobile_phone"],
                    "instagram_url": data.get("instagram_url", ""),
                    "website_url": data.get("website_url", ""),
                    "bio": data["bio"],
                    "status": data["status"],
                },
            )
            roasteries[data["slug"]] = roastery
            ensure_owner_membership(roastery)

        for username, slug in EMPLOYEES:
            RoasteryEmployee.objects.update_or_create(
                user=users[username],
                defaults={
                    "roastery": roasteries[slug],
                    "role": RoasteryEmployee.Role.EMPLOYEE,
                    "is_active": True,
                },
            )

        for data in PRODUCTS:
            product, _ = RoasteryProduct.objects.update_or_create(
                roastery=roasteries[data["roastery"]],
                product_code=data["product_code"],
                defaults={
                    key: value
                    for key, value in data.items()
                    if key not in {"roastery", "product_code", "variants"}
                },
            )
            for quantity, unit, price, stock_quantity, is_active in data["variants"]:
                RoasteryProductVariant.objects.update_or_create(
                    roastery_product=product,
                    quantity=quantity,
                    unit=unit,
                    defaults={
                        "price": Decimal(price),
                        "stock_quantity": stock_quantity,
                        "is_active": is_active,
                    },
                )

        for slug, name, description, cost, estimated_delivery, is_active in SHIPPING_METHODS:
            RoasteryShippingMethod.objects.update_or_create(
                roastery=roasteries[slug],
                name=name,
                defaults={
                    "description": description,
                    "shipping_cost": Decimal(cost),
                    "estimated_delivery": estimated_delivery,
                    "is_active": is_active,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(users)} users, {len(roasteries)} roasteries, "
                f"{len(PRODUCTS)} products. Demo password: {DEMO_PASSWORD}"
            )
        )
