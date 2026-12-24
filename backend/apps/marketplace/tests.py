from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .article_sanitizer import sanitize_article_html
from .models import Category, Product, Supplier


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
