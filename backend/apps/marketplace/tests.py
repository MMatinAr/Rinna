import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from .article_sanitizer import sanitize_article_html
from .models import Business, BusinessProduct, Category, Product, Supplier


class MarketplaceApiTests(APITestCase):
    def setUp(self):
        self.coffee = Category.objects.create(name="قهوه")
        self.dairy = Category.objects.create(name="لبنیات")
        self.roaster = Supplier.objects.create(
            name="رستری نمونه", description="رست قهوه", image_url="https://example.com/a.jpg"
        )
        self.milk = Supplier.objects.create(name="لبنیات کاله")
        self.product = Product.objects.create(
            supplier=self.roaster,
            category=self.coffee,
            name="دانه قهوه عربیکا",
            price=890000,
            unit="کیلوگرم",
            image_url="https://example.com/coffee.jpg",
        )
        Product.objects.create(
            supplier=self.milk,
            category=self.dairy,
            name="شیر پرچرب",
            price=38500,
            unit="لیتر",
        )
        Product.objects.create(
            supplier=self.roaster,
            category=self.coffee,
            name="محصول غیرفعال",
            price=1000,
            unit="بسته",
            is_active=False,
        )

    def test_products_return_raw_array_with_contract_fields(self):
        response = self.client.get(reverse("marketplace-products"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.json(), list)
        self.assertEqual(len(response.json()), 2)
        item = response.json()[0]
        self.assertEqual(
            set(item.keys()),
            {
                "id",
                "name",
                "category",
                "supplier_name",
                "price",
                "unit",
                "image_url",
                "available",
            },
        )
        self.assertEqual(item["category"], "قهوه")
        self.assertEqual(item["supplier_name"], "رستری نمونه")
        self.assertEqual(item["price"], 890000)

    def test_products_filter_by_category(self):
        response = self.client.get(reverse("marketplace-products"), {"category": "قهوه"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [item["name"] for item in response.json()]
        self.assertEqual(names, ["دانه قهوه عربیکا"])

    def test_products_search_matches_supplier_and_category(self):
        by_supplier = self.client.get(
            reverse("marketplace-products"), {"search": "کاله"}
        ).json()
        self.assertEqual([item["name"] for item in by_supplier], ["شیر پرچرب"])

        by_category = self.client.get(
            reverse("marketplace-products"), {"search": "لبنیات"}
        ).json()
        self.assertEqual([item["name"] for item in by_category], ["شیر پرچرب"])

    def test_suppliers_return_contract_fields(self):
        response = self.client.get(reverse("marketplace-suppliers"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()), 2)
        self.assertEqual(
            set(response.json()[0].keys()), {"id", "name", "description", "image_url"}
        )


class BusinessProductImageTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username="shopowner", password="Test@1234", phone="09120000111"
        )
        self.business = Business.objects.create(
            owner=self.owner,
            name="پخش نمونه",
            city="تهران",
            status=Business.Status.APPROVED,
        )
        self.media_dir = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_dir)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_dir, True)
        self.client.force_authenticate(self.owner)

    def _png(self, name="product.png"):
        buffer = BytesIO()
        Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")

    def test_owner_uploads_and_replaces_product_image(self):
        created = self.client.post(
            reverse("marketplace-owner-product-list"),
            {
                "business": self.business.id,
                "name": "دانه قهوه",
                "category": "قهوه",
                "unit": "کیلوگرم",
                "base_price": 500000,
                "price_tiers": "[]",
                "valid_until": "",
                "image": self._png(),
            },
            format="multipart",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        product = BusinessProduct.objects.get(pk=created.data["id"])
        self.assertTrue(product.image.name.startswith("business-products/"))
        self.assertIn("/media/business-products/", created.data["image_url"])
        old_name = product.image.name

        replaced = self.client.patch(
            reverse("marketplace-owner-product-detail", args=[product.id]),
            {"image": self._png("new.png")},
            format="multipart",
        )
        self.assertEqual(replaced.status_code, status.HTTP_200_OK, replaced.data)
        product.refresh_from_db()
        self.assertNotEqual(product.image.name, old_name)
        self.assertIn("/media/business-products/", replaced.data["image_url"])

        public = self.client.get(
            reverse("marketplace-business-product-detail", args=[product.id])
        )
        self.assertEqual(public.status_code, status.HTTP_200_OK)
        self.assertEqual(public.data["image_url"], replaced.data["image_url"])
        product.image.delete(save=False)


class ArticleHtmlSanitizerTests(SimpleTestCase):
    def test_protocol_relative_links_are_stripped(self):
        self.assertEqual(
            sanitize_article_html('<p><a href="//evil.example/x">link</a></p>'),
            "<p><a>link</a></p>",
        )

    def test_safe_links_keep_href(self):
        self.assertEqual(
            sanitize_article_html('<a href="https://example.com/a">x</a>'),
            '<a href="https://example.com/a" rel="nofollow noopener">x</a>',
        )
        self.assertEqual(
            sanitize_article_html('<a href="/coffeeMarket">x</a>'),
            '<a href="/coffeeMarket" rel="nofollow noopener">x</a>',
        )
