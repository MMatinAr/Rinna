# Generated for CoffeeMarket editorial CMS.
from django.db import migrations, models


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
    ]
