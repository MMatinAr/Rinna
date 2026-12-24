# Generated for CoffeeMarket editorial CMS.
from django.db import migrations, models
from django.utils import timezone


def seed_existing_journal_articles(apps, schema_editor):
    Article = apps.get_model("marketplace", "CoffeeMarketArticle")
    now = timezone.now()
    rows = [
        {
            "title": "بلند یا تک‌خاستگاه؛ کدام برای کافه شما مناسب‌تر است؟",
            "slug": "blend-or-single-origin",
            "category": "راهنمای خرید",
            "excerpt": "تفاوت این دو انتخاب فقط در ترکیب دانه‌ها نیست؛ هدف نوشیدنی، ثبات طعم و نوع مشتری هم مهم است.",
            "content_html": "<p>بلند از ترکیب دانه‌هایی با ویژگی‌های متفاوت ساخته می‌شود تا به پروفایل طعمی مشخص و تکرارپذیر برسد. تک‌خاستگاه اما شخصیت یک منطقه، مزرعه یا محموله را نشان می‌دهد.</p><p>برای منوی پرتردد و نوشیدنی‌های شیری، یک بلند خوش‌ساخت می‌تواند ثبات و بدنه مناسبی فراهم کند. برای منوی فیلتری یا پیشنهاد فصلی، تک‌خاستگاه فرصت روایت خاستگاه و تجربه طعمی متفاوت را می‌دهد.</p><p>بهترین انتخاب از تست در دستور واقعی کافه می‌آید: نسبت عصاره‌گیری، شیرینی، اسیدیته، هزینه هر شات و بازخورد مشتری را کنار هم بسنجید.</p>",
        },
        {
            "title": "درصد عربیکا و روبوستا چه چیزی درباره قهوه می‌گوید؟",
            "slug": "arabica-robusta-ratio",
            "category": "شناخت قهوه",
            "excerpt": "نسبت ترکیب روی بدنه، کافئین، کرما و تجربه فنجان اثر می‌گذارد؛ اما تنها معیار کیفیت نیست.",
            "content_html": "<p>درصد عربیکا و روبوستا یکی از مشخصات مهم بلند است. عربیکا معمولاً تنوع عطری و اسیدیته بیشتری دارد و روبوستا می‌تواند بدنه، تلخی و کرمای بیشتری ایجاد کند.</p><p>این درصد به‌تنهایی کیفیت را تعیین نمی‌کند. خاستگاه، گونه، فرآوری، تازگی رُست و مهارت عصاره‌گیری هم در نتیجه فنجان نقش دارند.</p><p>هنگام خرید، نسبت را با نوع دستگاه، رسپی، نوشیدنی‌های منو و قیمت تمام‌شده کنار هم بررسی کنید.</p>",
        },
        {
            "title": "چطور تازگی قهوه رُست‌شده را حفظ کنیم؟",
            "slug": "fresh-roast-storage",
            "category": "نگهداری",
            "excerpt": "از زمان استراحت بعد از رُست تا بسته‌بندی و نگهداری روزانه؛ چند نکته ساده برای حفظ عطر قهوه.",
            "content_html": "<p>قهوه پس از رُست به زمان کوتاهی برای خروج گاز نیاز دارد. زمان مناسب مصرف به درجه رُست، نوع دانه و روش دم‌آوری وابسته است.</p><p>قهوه را در بسته‌بندی مناسب، دور از نور، گرما، رطوبت و بوهای شدید نگهداری کنید. باز و بسته کردن مکرر ظرف، تماس با هوا را افزایش می‌دهد.</p><p>برای کافه، خرید در حجم متناسب با مصرف واقعی معمولاً بهتر از انبارکردن طولانی‌مدت است. تاریخ رُست و شماره بچ را هنگام تحویل ثبت کنید.</p>",
        },
    ]
    for row in rows:
        Article.objects.get_or_create(
            slug=row["slug"],
            defaults={**row, "status": "published", "published_at": now},
        )


class Migration(migrations.Migration):
    dependencies = [("marketplace", "0002_business_businessproduct_wholesalecart_and_more")]
    operations = [
        migrations.CreateModel(
            name="CoffeeMarketArticle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=220)),
                ("slug", models.SlugField(max_length=220, unique=True)),
                ("category", models.CharField(blank=True, max_length=100)),
                ("excerpt", models.CharField(max_length=320)),
                ("content_html", models.TextField()),
                ("cover_image", models.ImageField(blank=True, upload_to="coffee-market/articles/%Y/%m/")),
                ("seo_title", models.CharField(blank=True, max_length=220)),
                ("seo_description", models.CharField(blank=True, max_length=320)),
                ("focus_keyword", models.CharField(blank=True, max_length=120)),
                ("status", models.CharField(choices=[("draft", "پیش‌نویس"), ("published", "منتشرشده")], default="draft", max_length=12)),
                ("published_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-published_at", "-updated_at", "-id"]},
        ),
        migrations.RunPython(seed_existing_journal_articles, migrations.RunPython.noop),
    ]
