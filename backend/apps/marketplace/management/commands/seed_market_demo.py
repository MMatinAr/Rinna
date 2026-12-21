from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.cafes.models import Ingredient
from apps.commerce.models import (
    CatalogItem,
    Distributor,
    DistributorEmployee,
    DistributorInventoryMovement,
    DistributorOrder,
    DistributorOrderEvent,
    DistributorOrderItem,
    DistributorPriceHistory,
    DistributorProduct,
    DistributorReturn,
    DistributorReturnItem,
)
from apps.marketplace.models import (
    Business,
    BusinessDistributor,
    BusinessProduct,
    Category,
    Product,
    Supplier,
    WholesaleCart,
    WholesaleCartItem,
    WholesaleOrder,
    WholesaleOrderItem,
    WholesaleReview,
)
from apps.roasteries.models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryEmployee,
    RoasteryPartnershipRequest,
    RoasteryProduct,
    RoasteryProductReview,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryPurchaseOrderItem,
    RoasteryShippingMethod,
)
from apps.roasteries.services import ensure_owner_membership

User = get_user_model()

UNSPLASH = "https://images.unsplash.com/"


def img(photo_id: str) -> str:
    return f"{UNSPLASH}{photo_id}?auto=format&fit=crop&w=700&q=85"


class Command(BaseCommand):
    help = (
        "پاک‌کردن داده‌های بازارها (رستری، عمده، پخش و تأمین) و ساخت داده نمایشی. "
        "کاربران، کافه‌ها، منوها و داده مالی دست نمی‌خورند."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("این دستور فقط در حالت توسعه قابل اجرا است.")

        if Ingredient.objects.filter(catalog_item__isnull=False).exists():
            raise CommandError(
                "برخی مواد اولیه کافه به کالاهای کاتالوگ تأمین وصل‌اند؛ "
                "برای جلوگیری از آسیب به داده کافه‌ها، پاک‌سازی انجام نشد."
            )

        today = timezone.localdate()

        def account(username: str):
            user = User.objects.filter(username=username).first()
            if user is None:
                raise CommandError(f"حساب کاربری «{username}» پیدا نشد.")
            return user

        owner_a = account("m")
        owner_b = account("ali")
        owner_c = account("matin")
        admin = account("admin")

        self._clear_market_data()
        self._seed_roasteries(owner_a, owner_b, owner_c, today)
        self._seed_distributors(owner_a, owner_b)
        self._seed_businesses(owner_a, owner_b, owner_c, admin, today)
        call_command("seed_marketplace")

        self.stdout.write(
            self.style.SUCCESS("Demo market data seeded (roastery, wholesale, distributors).")
        )

    def _clear_market_data(self):
        # Marketplace (wholesale + legacy supply catalog)
        WholesaleReview.objects.all().delete()
        WholesaleOrderItem.objects.all().delete()
        WholesaleOrder.objects.all().delete()
        WholesaleCartItem.objects.all().delete()
        WholesaleCart.objects.all().delete()
        BusinessDistributor.objects.all().delete()
        BusinessProduct.objects.all().delete()
        Business.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()
        Supplier.objects.all().delete()

        # Roastery market
        RoasteryPurchaseOrderItem.objects.all().delete()
        RoasteryPurchaseOrder.objects.all().delete()
        RoasteryCartItem.objects.all().delete()
        RoasteryCart.objects.all().delete()
        RoasteryProductReview.objects.all().delete()
        RoasteryProductVariant.objects.all().delete()
        RoasteryProduct.objects.all().delete()
        RoasteryShippingMethod.objects.all().delete()
        RoasteryPartnershipRequest.objects.all().delete()
        RoasteryEmployee.objects.all().delete()
        Roastery.objects.all().delete()

        # Distributor / supply catalog
        DistributorReturnItem.objects.all().delete()
        DistributorReturn.objects.all().delete()
        DistributorOrderEvent.objects.all().delete()
        DistributorOrderItem.objects.all().delete()
        DistributorOrder.objects.all().delete()
        DistributorInventoryMovement.objects.all().delete()
        DistributorPriceHistory.objects.all().delete()
        DistributorProduct.objects.all().delete()
        DistributorEmployee.objects.all().delete()
        Distributor.objects.all().delete()
        CatalogItem.objects.all().delete()

    def _seed_roasteries(self, owner_a, owner_b, owner_c, today):
        roasteries = [
            {
                "owner": owner_a,
                "name": "رستری آفتاب",
                "slug": "aftab-roastery",
                "city": "تهران",
                "province": "تهران",
                "address_text": "تهران، خیابان ولیعصر، پلاک ۱۲۰",
                "landline_phone": "02188001122",
                "mobile_phone": "09120000001",
                "bio": "رُست تخصصی قهوه‌های تک‌خاستگاه برای کافه‌ها و خریداران عمده.",
                "status": Roastery.Status.ACTIVE,
            },
            {
                "owner": owner_b,
                "name": "رستری سپیده",
                "slug": "sepideh-roastery",
                "city": "اصفهان",
                "province": "اصفهان",
                "address_text": "اصفهان، خیابان چهارباغ، پلاک ۸۸",
                "landline_phone": "03136001122",
                "mobile_phone": "09130000002",
                "bio": "رُست روزانه دانه‌های عربیکا با پروفایل روشن و متعادل.",
                "status": Roastery.Status.ACTIVE,
            },
            {
                "owner": owner_c,
                "name": "رستری کوهستان",
                "slug": "kuhistan-roastery",
                "city": "شیراز",
                "province": "فارس",
                "address_text": "شیراز، بلوار زند، پلاک ۴۵",
                "landline_phone": "07132001122",
                "mobile_phone": "09170000003",
                "bio": "ترکیب‌های امضادار برای اسپرسو و نوشیدنی‌های شیری.",
                "status": Roastery.Status.ACTIVE,
            },
        ]
        roastery_map = {}
        for data in roasteries:
            roastery = Roastery.objects.create(**data)
            roastery_map[roastery.slug] = roastery
            ensure_owner_membership(roastery)

        products = [
            {
                "slug": "aftab-roastery",
                "name": "اتیوپی سیدامو",
                "product_code": "ET-SID",
                "coffee_type": "عربیکا",
                "roast_level": RoasteryProduct.RoastLevel.LIGHT,
                "roasted_at": today - timedelta(days=4),
                "description": "قهوه تک‌خاستگاه با اسیدیته روشن و عطر گلی.",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
                "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
                "tasting_notes": "مرکبات، یاس، هلو",
                "brew_recommendation": "V60 با آب ۹۲ درجه و زمان دم ۳ دقیقه",
                "origin": "اتیوپی، سیدامو",
                "processing_method": "شسته",
                "variants": [(250, "640000.00", 12), (500, "1220000.00", 8), (1000, "2300000.00", 3)],
            },
            {
                "slug": "aftab-roastery",
                "name": "ترکیب خانه",
                "product_code": "BL-01",
                "coffee_type": "ترکیب عربیکا و روبوستا",
                "roast_level": RoasteryProduct.RoastLevel.MEDIUM_DARK,
                "roasted_at": today - timedelta(days=7),
                "description": "بلند روزمره مناسب اسپرسو و نوشیدنی‌های شیری.",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
                "origin_type": RoasteryProduct.OriginType.BLEND,
                "tasting_notes": "شکلات تلخ، فندق",
                "brew_recommendation": "اسپرسو ۱۸ گرم، عصاره‌گیری ۳۰ ثانیه",
                "origin": "برزیل، ویتنام",
                "processing_method": "طبیعی",
                "variants": [(250, "520000.00", 20), (1000, "1900000.00", 5)],
            },
            {
                "slug": "sepideh-roastery",
                "name": "کلمبیا سوپرمو",
                "product_code": "CO-SUP",
                "coffee_type": "عربیکا",
                "roast_level": RoasteryProduct.RoastLevel.MEDIUM,
                "roasted_at": today - timedelta(days=2),
                "description": "طعم متعادل کارامل و میوه خشک؛ مناسب دم دستی و کمکس.",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
                "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
                "tasting_notes": "کارامل، سیب سرخ",
                "brew_recommendation": "کمکس با آب ۹۴ درجه",
                "origin": "کلمبیا، هویلا",
                "processing_method": "شسته",
                "variants": [(250, "590000.00", 10), (500, "1120000.00", 6)],
            },
            {
                "slug": "sepideh-roastery",
                "name": "کنیا AA",
                "product_code": "KE-AA",
                "coffee_type": "عربیکا",
                "roast_level": RoasteryProduct.RoastLevel.LIGHT,
                "roasted_at": today - timedelta(days=3),
                "description": "اسیدیته شیرین و بدنه سبک با پایان چای سیاه.",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
                "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
                "tasting_notes": "گلابی، چای سیاه، لیمو",
                "brew_recommendation": "V60 یا Aeropress",
                "origin": "کنیا، نیری",
                "processing_method": "شسته",
                "variants": [(250, "680000.00", 9)],
            },
            {
                "slug": "kuhistan-roastery",
                "name": "اسپرسو کوهستان",
                "product_code": "ES-KUH",
                "coffee_type": "ترکیب عربیکا و روبوستا",
                "roast_level": RoasteryProduct.RoastLevel.DARK,
                "roasted_at": today - timedelta(days=5),
                "description": "ترکیب تیره با کرمای غلیظ برای کافه‌های پرترافیک.",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
                "origin_type": RoasteryProduct.OriginType.BLEND,
                "tasting_notes": "کاکائو، ادویه، کارامل",
                "brew_recommendation": "اسپرسو ۱۹ گرم، عصاره‌گیری ۲۸ ثانیه",
                "origin": "برزیل، هند",
                "processing_method": "طبیعی",
                "variants": [(250, "480000.00", 25), (500, "920000.00", 14), (1000, "1750000.00", 6)],
            },
            {
                "slug": "kuhistan-roastery",
                "name": "برزیل سانتوس",
                "product_code": "BR-SAN",
                "coffee_type": "عربیکا",
                "roast_level": RoasteryProduct.RoastLevel.MEDIUM,
                "roasted_at": today - timedelta(days=8),
                "description": "بدنه شیرین و مغزدار با اسیدیته کم؛ انتخاب مطمئن برای ترکیب.",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
                "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
                "tasting_notes": "فندق، شکر قهوه‌ای",
                "brew_recommendation": "فرنچ پرس یا اسپرسو",
                "origin": "برزیل، سانتوس",
                "processing_method": "طبیعی",
                "variants": [(250, "450000.00", 18), (1000, "1600000.00", 4)],
            },
        ]

        created_products = {}
        for data in products:
            roastery = roastery_map[data.pop("slug")]
            variants = data.pop("variants")
            product = RoasteryProduct.objects.create(roastery=roastery, **data)
            created_products[product.product_code] = product
            for quantity, price, stock in variants:
                variant = RoasteryProductVariant(
                    roastery_product=product,
                    quantity=quantity,
                    unit=RoasteryProductVariant.Unit.GRAM,
                    price=price,
                    stock_quantity=stock,
                )
                variant.save()

        reviews = [
            ("ET-SID", owner_b, 5, "عطر گل‌ها عالی بود و برای دم دستی خیلی خوش‌طعم است."),
            ("BL-01", owner_c, 4, "برای اسپرسوی روزانه انتخاب خوبی است؛ کرمای مناسبی دارد."),
            ("CO-SUP", owner_a, 5, "کیفیت رُست تازه و بسته‌بندی مرتب بود."),
            ("ES-KUH", owner_b, 4, "ترکیب تیره و خوش‌بدنه برای نوشیدنی شیری."),
        ]
        for code, user, rating, comment in reviews:
            RoasteryProductReview.objects.create(
                roastery_product=created_products[code],
                user=user,
                rating=rating,
                comment=comment,
            )

        shipping = [
            ("aftab-roastery", "پیک شهری", "ارسال با پیک در محدوده شهر", "45000.00", "همان روز", True),
            ("aftab-roastery", "پست پیشتاز", "ارسال به سراسر کشور", "65000.00", "۲ تا ۳ روز کاری", True),
            ("sepideh-roastery", "پست پیشتاز", "ارسال به سراسر کشور", "60000.00", "۲ تا ۴ روز کاری", True),
            ("sepideh-roastery", "پیک اصفهان", "ارسال با پیک در محدوده شهر", "40000.00", "همان روز", True),
            ("kuhistan-roastery", "پیک شهری", "ارسال با پیک در محدوده شهر", "50000.00", "همان روز", True),
            ("kuhistan-roastery", "پست پیشتاز", "ارسال به سراسر کشور", "70000.00", "۳ تا ۵ روز کاری", True),
        ]
        for slug, name, description, cost, estimated_delivery, is_active in shipping:
            RoasteryShippingMethod.objects.create(
                roastery=roastery_map[slug],
                name=name,
                description=description,
                shipping_cost=cost,
                estimated_delivery=estimated_delivery,
                is_active=is_active,
            )

    def _seed_distributors(self, owner_a, owner_b):
        catalog = [
            ("شیر پرچرب یک لیتری", "packaged", "لبنیات", "liter", "شیر UHT پرچرب مناسب کافه"),
            ("خامه قنادی یک لیتری", "packaged", "لبنیات", "liter", "خامه پرچرب برای نوشیدنی و دسر"),
            ("شیر بادام یک لیتری", "packaged", "نوشیدنی گیاهی", "liter", "شیر بادام بدون قند افزوده"),
            ("سیروپ وانیل یک لیتری", "ingredient", "سیروپ", "liter", "سیروپ وانیل برای لاته و آیس‌لته"),
            ("سیروپ کارامل یک لیتری", "ingredient", "سیروپ", "liter", "سیروپ کارامل با عطر غلیظ"),
            ("پودر کاکائو یک کیلوگرمی", "ingredient", "پودر", "kilogram", "پودر کاکائوی تلخ برای نوشیدنی گرم"),
            ("پودر چای ماسالا ۵۰۰ گرمی", "ingredient", "پودر نوشیدنی", "kilogram", "ترکیب ادویه چای ماسالا"),
            ("لیوان کاغذی ۱۲ اونس", "packaged", "بسته‌بندی", "piece", "لیوان کاغذی دوجداره"),
            ("درب لیوان کاغذی", "packaged", "بسته‌بندی", "piece", "درب پلاستیکی مشکی"),
            ("دانه قهوه عربیکا یک کیلوگرمی", "ingredient", "قهوه", "kilogram", "دانه عربیکای رُست‌شده"),
        ]
        items = {}
        for name, kind, category, unit, description in catalog:
            items[name] = CatalogItem.objects.create(
                name=name,
                kind=kind,
                category=category,
                base_unit=unit,
                description=description,
                image=img("1442512595331-e89e73853f31")
                if "قهوه" in name
                else img("1608270586620-248524c67de9"),
            )

        distributors = [
            {
                "owner": owner_a,
                "name": "پخش سراسری تهران",
                "slug": "pakhsh-tehran",
                "city": "تهران",
                "province": "تهران",
                "address": "تهران، جاده مخصوص کرج، کیلومتر ۵",
                "phone": "02144556677",
                "status": Distributor.Status.ACTIVE,
            },
            {
                "owner": owner_b,
                "name": "بازرگانی البرز",
                "slug": "bazargani-alborz",
                "city": "کرج",
                "province": "البرز",
                "address": "کرج، بلوار ارم، پلاک ۲۲",
                "phone": "02633445566",
                "status": Distributor.Status.ACTIVE,
            },
        ]
        distributor_map = {}
        for data in distributors:
            distributor = Distributor.objects.create(**data)
            distributor_map[distributor.slug] = distributor
            DistributorEmployee.objects.create(
                distributor=distributor,
                user=distributor.owner,
                role=DistributorEmployee.Role.OWNER,
                is_active=True,
            )

        listings = [
            ("pakhsh-tehran", "شیر پرچرب یک لیتری", "MK-1001", "کارتن ۱۲ عددی", "48,000", "120"),
            ("pakhsh-tehran", "خامه قنادی یک لیتری", "MK-1002", "کارتن ۱۲ عددی", "95,000", "60"),
            ("pakhsh-tehran", "سیروپ وانیل یک لیتری", "MK-1003", "بطری ۱ لیتری", "245,000", "80"),
            ("pakhsh-tehran", "سیروپ کارامل یک لیتری", "MK-1004", "بطری ۱ لیتری", "250,000", "50"),
            ("pakhsh-tehran", "دانه قهوه عربیکا یک کیلوگرمی", "MK-1005", "کیسه ۱ کیلوگرمی", "890,000", "40"),
            ("bazargani-alborz", "شیر بادام یک لیتری", "BA-2001", "کارتن ۱۲ عددی", "78,000", "36"),
            ("bazargani-alborz", "پودر کاکائو یک کیلوگرمی", "BA-2002", "بسته ۱ کیلوگرمی", "310,000", "25"),
            ("bazargani-alborz", "پودر چای ماسالا ۵۰۰ گرمی", "BA-2003", "بسته ۵۰۰ گرمی", "275,000", "30"),
            ("bazargani-alborz", "لیوان کاغذی ۱۲ اونس", "BA-2004", "کارتن ۱۰۰۰ عددی", "4,800", "5000"),
            ("bazargani-alborz", "درب لیوان کاغذی", "BA-2005", "کارتن ۱۰۰۰ عددی", "1,200", "6000"),
        ]
        for slug, name, sku, package_label, price, stock in listings:
            distributor = distributor_map[slug]
            product = DistributorProduct.objects.create(
                distributor=distributor,
                catalog_item=items[name],
                sku=sku,
                package_label=package_label,
                price=price.replace(",", ""),
                stock_quantity=stock.replace(",", ""),
                low_stock_threshold=max(5, int(stock.replace(",", "")) // 10),
                minimum_order_quantity="2" if "لیوان" not in name and "درب" not in name else "100",
                is_active=True,
            )
            DistributorInventoryMovement.objects.create(
                product=product,
                movement_type=DistributorInventoryMovement.Type.OPENING,
                stock_delta=product.stock_quantity,
                stock_after=product.stock_quantity,
                reserved_after=product.reserved_quantity,
                note="موجودی اولیه داده نمایشی",
                created_by=distributor.owner,
            )

    def _seed_businesses(self, owner_a, owner_b, owner_c, admin, today):
        businesses = [
            {
                "owner": owner_a,
                "name": "پخش عمده قهوه آریا",
                "type": Business.Type.CORPORATE,
                "status": Business.Status.APPROVED,
                "city": "تهران",
                "service_cities": ["تهران", "کرج", "قم"],
                "areas": ["غرب تهران", "مرکز تهران", "شمال تهران"],
                "description": "پخش عمده دانه قهوه، سیروپ و ملزومات کافه با ارسال شبکه سراسری.",
                "delivery_mode": Business.DeliveryMode.NETWORK,
                "phone": "02177889900",
                "owner_name": "واحد فروش عمده",
                "contact_email": "sales@arya-coffee.example",
                "registration_number": "۱۴۰۳۰۰۱۲۳۴۵",
                "national_id": "۱۰۱۰۲۰۳۰۴۰",
                "address": "تهران، خیابان شهید بهشتی، پلاک ۳۱۰",
                "website": "arya-coffee.example",
            },
            {
                "owner": owner_b,
                "name": "بازرگانی دانه طلایی",
                "type": Business.Type.LOCAL,
                "status": Business.Status.APPROVED,
                "city": "اصفهان",
                "service_cities": ["اصفهان", "تهران", "کرج"],
                "areas": ["مرکز اصفهان", "شمال اصفهان"],
                "description": "پخش محلی و ارسال با پیک برای کافه‌ها و فروشگاه‌های قهوه.",
                "delivery_mode": Business.DeliveryMode.SELF,
                "phone": "03132224466",
                "owner_name": "مدیر فروش",
                "contact_email": "order@golden-bean.example",
                "registration_number": "۱۴۰۲۱۰۰۹۸۷۶",
                "national_id": "۱۰۱۰۰۹۸۷۶۵",
                "address": "اصفهان، خیابان عباسی، پلاک ۷۵",
                "website": "",
            },
            {
                "owner": owner_c,
                "name": "تأمین کافه کاسپین",
                "type": Business.Type.CORPORATE,
                "status": Business.Status.APPROVED,
                "city": "شیراز",
                "service_cities": ["شیراز", "تهران", "اصفهان"],
                "areas": ["شیراز مرکزی", "غرب شیراز"],
                "description": "تأمین بسته‌بندی، لبنیات و پودرهای نوشیدنی برای کافه‌های زنجیره‌ای.",
                "delivery_mode": Business.DeliveryMode.COURIER,
                "phone": "07136667788",
                "owner_name": "واحد تأمین",
                "contact_email": "supply@caspian-cafe.example",
                "registration_number": "۱۴۰۱۴۰۰۵۵۵۵",
                "national_id": "۱۰۱۰۴۰۵۵۵۵",
                "address": "شیراز، بلوار امیرکبیر، پلاک ۹۸",
                "website": "caspian-cafe.example",
            },
            {
                "owner": admin,
                "name": "فروشگاه در انتظار بررسی",
                "type": Business.Type.LOCAL,
                "status": Business.Status.PENDING,
                "city": "مشهد",
                "service_cities": ["مشهد"],
                "areas": ["مرکز مشهد"],
                "description": "کسب‌وکار نمونه در وضعیت انتظار بررسی برای تست پنل مدیر.",
                "delivery_mode": Business.DeliveryMode.SELF,
                "phone": "05138889900",
                "owner_name": "مالک نمونه",
                "contact_email": "pending@example.com",
                "registration_number": "",
                "national_id": "",
                "address": "مشهد، خیابان احمدآباد",
                "website": "",
            },
        ]
        business_map = {}
        for data in businesses:
            business = Business.objects.create(**data)
            business_map[business.name] = business

        # Link network businesses to distributors
        distributor_tehran = Distributor.objects.filter(slug="pakhsh-tehran").first()
        distributor_alborz = Distributor.objects.filter(slug="bazargani-alborz").first()
        if distributor_tehran:
            BusinessDistributor.objects.create(
                business=business_map["پخش عمده قهوه آریا"],
                distributor=distributor_tehran,
                estimated_days=2,
            )
        if distributor_alborz:
            BusinessDistributor.objects.create(
                business=business_map["تأمین کافه کاسپین"],
                distributor=distributor_alborz,
                estimated_days=3,
            )

        valid_until = today + timedelta(days=30)
        product_specs = [
            {
                "business": "پخش عمده قهوه آریا",
                "name": "دانه قهوه عربیکا",
                "sku": "AR-ARA-01",
                "category": "قهوه",
                "unit": "کیلوگرم",
                "description": "دانه عربیکای رُست‌شده، مناسب اسپرسو و دم دستی.",
                "image_url": img("1442512595331-e89e73853f31"),
                "base_price": 890000,
                "moq": 5,
                "stock": 120,
                "shipping_cost": 45000,
                "free_shipping_from": 5000000,
                "delivery_days": 2,
                "price_tiers": [{"min": 10, "price": 860000}, {"min": 25, "price": 830000}],
            },
            {
                "business": "پخش عمده قهوه آریا",
                "name": "سیروپ وانیل",
                "sku": "AR-VAN-02",
                "category": "سیروپ",
                "unit": "بطری ۱ لیتری",
                "description": "سیروپ وانیل با عطر طبیعی برای لاته و آیس‌لته.",
                "image_url": img("1608270586620-248524c67de9"),
                "base_price": 245000,
                "moq": 6,
                "stock": 90,
                "shipping_cost": 45000,
                "free_shipping_from": 2000000,
                "delivery_days": 2,
                "price_tiers": [{"min": 12, "price": 235000}, {"min": 24, "price": 225000}],
            },
            {
                "business": "پخش عمده قهوه آریا",
                "name": "سیروپ کارامل",
                "sku": "AR-CAR-03",
                "category": "سیروپ",
                "unit": "بطری ۱ لیتری",
                "description": "سیروپ کارامل غلیظ با ماندگاری بالا.",
                "image_url": img("1608270586620-248524c67de9"),
                "base_price": 250000,
                "moq": 6,
                "stock": 70,
                "shipping_cost": 45000,
                "free_shipping_from": 2000000,
                "delivery_days": 2,
                "price_tiers": [{"min": 12, "price": 240000}],
            },
            {
                "business": "بازرگانی دانه طلایی",
                "name": "پودر شکلات",
                "sku": "GD-CHO-01",
                "category": "شکلات",
                "unit": "بسته ۱ کیلوگرمی",
                "description": "پودر کاکائوی تلخ مناسب هات‌چاکلت و دسر.",
                "image_url": img("1511920170033-f8396924c348"),
                "base_price": 310000,
                "moq": 4,
                "stock": 60,
                "shipping_cost": 30000,
                "free_shipping_from": 1500000,
                "delivery_days": 3,
                "price_tiers": [{"min": 8, "price": 298000}, {"min": 16, "price": 288000}],
            },
            {
                "business": "بازرگانی دانه طلایی",
                "name": "پودر چای ماسالا",
                "sku": "GD-MAS-02",
                "category": "پودر نوشیدنی",
                "unit": "بسته ۵۰۰ گرمی",
                "description": "ترکیب ادویه ماسالا با چای سیاه آسام.",
                "image_url": img("1571934811356-5cc061b6821f"),
                "base_price": 275000,
                "moq": 4,
                "stock": 48,
                "shipping_cost": 30000,
                "free_shipping_from": 1500000,
                "delivery_days": 3,
                "price_tiers": [{"min": 8, "price": 265000}, {"min": 16, "price": 255000}],
            },
            {
                "business": "بازرگانی دانه طلایی",
                "name": "شیر بادام",
                "sku": "GD-ALM-03",
                "category": "لبنیات",
                "unit": "کارتن ۱۲ عددی",
                "description": "شیر بادام یک لیتری بدون قند افزوده.",
                "image_url": img("1550583724-b2692b85b150"),
                "base_price": 78000,
                "moq": 2,
                "stock": 80,
                "shipping_cost": 30000,
                "free_shipping_from": 1000000,
                "delivery_days": 2,
                "price_tiers": [{"min": 6, "price": 75000}],
            },
            {
                "business": "تأمین کافه کاسپین",
                "name": "لیوان کاغذی ۱۲ اونس",
                "sku": "CS-CUP-01",
                "category": "بسته‌بندی",
                "unit": "کارتن ۱۰۰۰ عددی",
                "description": "لیوان کاغذی دوجداره مناسب نوشیدنی گرم.",
                "image_url": img("1514228742587-6b1558fcca3d"),
                "base_price": 4800,
                "moq": 100,
                "stock": 5000,
                "shipping_cost": 60000,
                "free_shipping_from": 3000000,
                "delivery_days": 4,
                "price_tiers": [{"min": 500, "price": 4500}, {"min": 1000, "price": 4200}],
            },
            {
                "business": "تأمین کافه کاسپین",
                "name": "درب لیوان کاغذی",
                "sku": "CS-LID-02",
                "category": "بسته‌بندی",
                "unit": "کارتن ۱۰۰۰ عددی",
                "description": "درب پلاستیکی مشکی سازگار با لیوان ۱۲ اونس.",
                "image_url": img("1514228742587-6b1558fcca3d"),
                "base_price": 1200,
                "moq": 100,
                "stock": 6000,
                "shipping_cost": 60000,
                "free_shipping_from": 3000000,
                "delivery_days": 4,
                "price_tiers": [{"min": 500, "price": 1100}],
            },
            {
                "business": "تأمین کافه کاسپین",
                "name": "خامه قنادی",
                "sku": "CS-CRM-03",
                "category": "لبنیات",
                "unit": "کارتن ۱۲ عددی",
                "description": "خامه پرچرب یک لیتری برای نوشیدنی و دسر.",
                "image_url": img("1550583724-b2692b85b150"),
                "base_price": 95000,
                "moq": 2,
                "stock": 36,
                "shipping_cost": 50000,
                "free_shipping_from": 1500000,
                "delivery_days": 3,
                "price_tiers": [{"min": 6, "price": 92000}],
            },
            {
                "business": "فروشگاه در انتظار بررسی",
                "name": "دانه قهوه ترکیبی",
                "sku": "PN-BLD-01",
                "category": "قهوه",
                "unit": "کیلوگرم",
                "description": "محصول نمونه فروشگاه در انتظار تأیید مدیر.",
                "image_url": img("1442512595331-e89e73853f31"),
                "base_price": 650000,
                "moq": 5,
                "stock": 20,
                "shipping_cost": 50000,
                "free_shipping_from": 3000000,
                "delivery_days": 3,
                "price_tiers": [],
            },
        ]
        business_products = {}
        for spec in product_specs:
            business = business_map[spec.pop("business")]
            product = BusinessProduct.objects.create(
                business=business,
                valid_until=valid_until,
                **spec,
            )
            business_products[product.sku] = product

        # Demo wholesale orders + reviews (buyers are existing users, never the same business owner)
        orders = [
            {
                "number": "WS-DEMO-0001",
                "buyer": owner_b,
                "buyer_name": "علی رضایی",
                "buyer_phone": "09130001122",
                "business": business_map["پخش عمده قهوه آریا"],
                "city": "اصفهان",
                "area": "مرکز اصفهان",
                "address": "اصفهان، خیابان چهارباغ، پلاک ۱۲",
                "note": "ارسال در ساعت کاری",
                "status": WholesaleOrder.Status.DELIVERED,
                "items": [("AR-ARA-01", 10), ("AR-VAN-02", 6)],
                "distributor": "پخش سراسری تهران",
                "distributor_phone": "02144556677",
                "rating": 5,
                "comment": "کیفیت دانه‌ها تازه و ارسال به‌موقع بود.",
            },
            {
                "number": "WS-DEMO-0002",
                "buyer": owner_c,
                "buyer_name": "متین احمدی",
                "buyer_phone": "09330003344",
                "business": business_map["بازرگانی دانه طلایی"],
                "city": "شیراز",
                "area": "غرب شیراز",
                "address": "شیراز، بلوار امیرکبیر، پلاک ۴۸",
                "note": "",
                "status": WholesaleOrder.Status.SHIPPED,
                "items": [("GD-CHO-01", 8), ("GD-MAS-02", 4)],
                "distributor": "",
                "distributor_phone": "",
                "rating": None,
                "comment": "",
            },
            {
                "number": "WS-DEMO-0003",
                "buyer": owner_a,
                "buyer_name": "محمد کریمی",
                "buyer_phone": "09120002233",
                "business": business_map["تأمین کافه کاسپین"],
                "city": "تهران",
                "area": "مرکز تهران",
                "address": "تهران، خیابان انقلاب، پلاک ۲۵",
                "note": "لطفاً درب و لیوان با هم ارسال شود.",
                "status": WholesaleOrder.Status.PROCESSING,
                "items": [("CS-CUP-01", 200), ("CS-LID-02", 200)],
                "distributor": "",
                "distributor_phone": "",
                "rating": None,
                "comment": "",
            },
        ]
        for spec in orders:
            business = spec["business"]
            lines = []
            subtotal = 0
            for sku, quantity in spec["items"]:
                product = business_products[sku]
                unit_price = product.unit_price_for(quantity)
                line_total = unit_price * quantity
                subtotal += line_total
                lines.append((product, quantity, unit_price, line_total))
            total = subtotal + product.shipping_cost
            order = WholesaleOrder.objects.create(
                order_number=spec["number"],
                buyer=spec["buyer"],
                business=business,
                status=spec["status"],
                buyer_name=spec["buyer_name"],
                buyer_phone=spec["buyer_phone"],
                city=spec["city"],
                area=spec["area"],
                address=spec["address"],
                note=spec["note"],
                subtotal=subtotal,
                shipping_cost=product.shipping_cost,
                total=total,
                distributor_name=spec["distributor"],
                distributor_phone=spec["distributor_phone"],
            )
            for product, quantity, unit_price, line_total in lines:
                WholesaleOrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.name,
                    unit=product.unit,
                    quantity=quantity,
                    unit_price=unit_price,
                    line_total=line_total,
                )
            if spec["rating"]:
                WholesaleReview.objects.create(
                    order=order,
                    business=business,
                    buyer=spec["buyer"],
                    rating=spec["rating"],
                    comment=spec["comment"],
                )
