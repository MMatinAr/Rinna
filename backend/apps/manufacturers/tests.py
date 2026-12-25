from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.commerce.models import Distributor, DistributorEmployee
from apps.marketplace.models import Business, Category

from .models import (
    Invitation,
    Manufacturer,
    ManufacturerCatalogProduct,
    ManufacturerDistributor,
    ManufacturerMembership,
    ManufacturerPriceList,
    ManufacturerPriceListItem,
    ManufacturerRegion,
)

User = get_user_model()


class ManufacturerTestBase(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="mfg-owner", password="StrongPass123!"
        )
        self.staff = User.objects.create_user(
            username="mfg-staff", password="StrongPass123!"
        )
        self.other_owner = User.objects.create_user(
            username="other-owner", password="StrongPass123!"
        )
        self.outsider = User.objects.create_user(
            username="outsider", password="StrongPass123!"
        )
        self.manufacturer = Manufacturer.objects.create(
            owner=self.owner, name="کارخانهٔ نمونه", city="تهران", province="تهران"
        )
        ManufacturerMembership.objects.create(
            manufacturer=self.manufacturer,
            user=self.staff,
            role=ManufacturerMembership.Role.STAFF,
        )
        self.other_manufacturer = Manufacturer.objects.create(
            owner=self.other_owner, name="کارخانهٔ دیگر"
        )
        self.category = Category.objects.create(name="دانهٔ قهوه")
        self.other_category = Category.objects.create(name="بسته‌بندی")

    def login(self, user):
        self.client.force_authenticate(user)


class ManufacturerAccessTests(ManufacturerTestBase):
    def test_anonymous_cannot_read_dashboard(self):
        response = self.client.get(reverse("manufacturer-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_outsider_gets_forbidden(self):
        self.login(self.outsider)
        response = self.client.get(reverse("manufacturer-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_read_dashboard(self):
        self.login(self.staff)
        response = self.client.get(reverse("manufacturer-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_staff_cannot_create_product(self):
        self.login(self.staff)
        response = self.client.post(
            reverse("manufacturer-catalog-products"),
            {
                "name": "قهوهٔ عربیکا",
                "barcode": "111",
                "category_id": self.category.id,
                "packaging": "بستهٔ یک کیلویی",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_publish_prices(self):
        self.login(self.staff)
        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {"effective_from": timezone.localdate().isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_without_membership_row_is_recognised(self):
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class ManufacturerDashboardTests(ManufacturerTestBase):
    def test_dashboard_reports_manufacturer_info_and_role(self):
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-dashboard"))
        data = response.json()
        self.assertEqual(data["manufacturer"]["id"], self.manufacturer.id)
        self.assertEqual(data["manufacturer"]["name"], "کارخانهٔ نمونه")
        self.assertTrue(data["is_owner"])
        self.login(self.staff)
        response = self.client.get(reverse("manufacturer-dashboard"))
        self.assertFalse(response.json()["is_owner"])

    def test_dashboard_shows_real_counts_and_zero_order_metrics(self):
        active_dist = Distributor.objects.create(
            owner=self.outsider,
            name="پخش فعال",
            slug="active-dist",
            city="تهران",
            status=Distributor.Status.ACTIVE,
        )
        pending_dist = Distributor.objects.create(
            owner=self.outsider,
            name="پخش در انتظار",
            slug="pending-dist",
            status=Distributor.Status.PENDING,
        )
        ManufacturerDistributor.objects.create(
            manufacturer=self.manufacturer, distributor=active_dist, is_active=True
        )
        ManufacturerDistributor.objects.create(
            manufacturer=self.manufacturer, distributor=pending_dist, is_active=True
        )
        covered = ManufacturerRegion.objects.create(
            manufacturer=self.manufacturer, name="منطقهٔ پوشش‌دار"
        )
        covered.distributors.add(active_dist)
        uncovered = ManufacturerRegion.objects.create(
            manufacturer=self.manufacturer, name="منطقهٔ بی‌پوشش"
        )
        uncovered.distributors.add(pending_dist)
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="محصول فعال",
            category=self.category,
            packaging="کیسه",
            status=ManufacturerCatalogProduct.Status.ACTIVE,
        )
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="محصول در بررسی",
            category=self.category,
            packaging="کیسه",
            status=ManufacturerCatalogProduct.Status.NEEDS_REVIEW,
        )
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="محصول غیرفعال",
            category=self.category,
            packaging="کیسه",
            status=ManufacturerCatalogProduct.Status.INACTIVE,
        )
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["approved_distributors"], 2)
        self.assertEqual(data["active_distributors"], 1)
        self.assertEqual(data["orders_today"], 0)
        self.assertEqual(data["active_products"], 1)
        self.assertEqual(data["products_needing_review"], 1)
        # Only the active distributor counts toward coverage.
        self.assertEqual(data["covered_regions"], 1)
        self.assertEqual(data["uncovered_regions"], 1)
        self.assertEqual(data["on_time_delivery_rate"], 0.0)
        self.assertEqual(data["on_time_delivery_change"], 0.0)


class ManufacturerCatalogTests(ManufacturerTestBase):
    def test_owner_creates_product_with_irt_defaults(self):
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-catalog-products"),
            {
                "name": "  قهوهٔ عربیکا  ",
                "barcode": "6260000000001",
                "category_id": self.category.id,
                "packaging": "بستهٔ یک کیلویی",
                "base_price": 1250000,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data["name"], "قهوهٔ عربیکا")
        self.assertEqual(data["category"], self.category.name)
        self.assertEqual(data["currency"], "IRT")
        self.assertEqual(data["base_price"], 1250000)
        product = ManufacturerCatalogProduct.objects.get()
        self.assertEqual(product.manufacturer, self.manufacturer)

    def test_duplicate_barcode_in_same_manufacturer_is_rejected(self):
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="موجود",
            barcode="DUP-1",
            category=self.category,
            packaging="کیسه",
        )
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-catalog-products"),
            {
                "name": "تکراری",
                "barcode": "DUP-1",
                "category_id": self.category.id,
                "packaging": "کیسه",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("barcode", response.json())

    def test_same_barcode_allowed_in_other_manufacturer(self):
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.other_manufacturer,
            name="محصول دیگر",
            barcode="SHARED-1",
            category=self.category,
            packaging="کیسه",
        )
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-catalog-products"),
            {
                "name": "محصول من",
                "barcode": "SHARED-1",
                "category_id": self.category.id,
                "packaging": "کیسه",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_categories_list_returns_raw_array(self):
        self.login(self.staff)
        response = self.client.get(reverse("manufacturer-catalog-categories"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = response.json()
        self.assertIsInstance(payload, list)
        names = {row["name"] for row in payload}
        self.assertIn(self.category.name, names)

    def test_owner_can_patch_product_but_staff_cannot(self):
        product = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="قهوهٔ کنیا",
            barcode="KE-1",
            category=self.category,
            packaging="کیسه",
            base_price=1000,
        )
        url = reverse("manufacturer-catalog-product-detail", args=[product.id])
        self.login(self.owner)
        response = self.client.patch(url, {"base_price": 2500}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["base_price"], 2500)
        product.refresh_from_db()
        self.assertEqual(product.base_price, 2500)
        self.login(self.staff)
        response = self.client.patch(url, {"base_price": 3000}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        product.refresh_from_db()
        self.assertEqual(product.base_price, 2500)

    def test_patch_rejects_foreign_product_and_duplicate_barcode(self):
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="موجود",
            barcode="DUP-1",
            category=self.category,
            packaging="کیسه",
        )
        product = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="دوم",
            barcode="DUP-2",
            category=self.category,
            packaging="کیسه",
        )
        foreign = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.other_manufacturer,
            name="بیگانه",
            category=self.category,
            packaging="کیسه",
        )
        self.login(self.owner)
        response = self.client.patch(
            reverse("manufacturer-catalog-product-detail", args=[product.id]),
            {"barcode": "DUP-1"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.patch(
            reverse("manufacturer-catalog-product-detail", args=[foreign.id]),
            {"name": "تغییر"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_missing_required_fields_are_rejected(self):
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-catalog-products"),
            {"name": "بدون دسته", "packaging": "کیسه"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category_id", response.json())

    def test_list_is_scoped_searched_filtered_and_paginated(self):
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="قهوهٔ برزیل",
            barcode="BR-1",
            category=self.category,
            packaging="کیسه",
            status=ManufacturerCatalogProduct.Status.ACTIVE,
        )
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="قهوهٔ کنیا",
            barcode="KE-1",
            category=self.category,
            packaging="کیسه",
            status=ManufacturerCatalogProduct.Status.INACTIVE,
        )
        ManufacturerCatalogProduct.objects.create(
            manufacturer=self.other_manufacturer,
            name="قهوهٔ دیگری",
            barcode="OTHER-1",
            category=self.other_category,
            packaging="کیسه",
        )
        self.login(self.owner)
        url = reverse("manufacturer-catalog-products")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = response.json()
        self.assertEqual(payload["count"], 2)
        self.assertEqual(len(payload["results"]), 2)
        self.assertIn("next", payload)
        self.assertIn("previous", payload)

        response = self.client.get(url, {"search": "کنیا"})
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["barcode"], "KE-1")

        response = self.client.get(url, {"status": "inactive"})
        self.assertEqual(response.json()["count"], 1)

        response = self.client.get(url, {"page_size": 1})
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertIsNotNone(response.json()["next"])


class ManufacturerPricePublishTests(ManufacturerTestBase):
    def setUp(self):
        super().setUp()
        self.product_a = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="الف",
            barcode="A-1",
            category=self.category,
            packaging="کیسه",
            base_price=1000,
            status=ManufacturerCatalogProduct.Status.ACTIVE,
        )
        self.product_b = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="ب",
            barcode="B-1",
            category=self.category,
            packaging="کیسه",
            base_price=2000,
            status=ManufacturerCatalogProduct.Status.ACTIVE,
        )
        self.inactive_product = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.manufacturer,
            name="ج",
            barcode="C-1",
            category=self.category,
            packaging="کیسه",
            base_price=3000,
            status=ManufacturerCatalogProduct.Status.INACTIVE,
        )

    def test_publish_snapshots_active_products_and_increments_version(self):
        self.login(self.owner)
        url = reverse("manufacturer-prices-publish")
        today = timezone.localdate()
        response = self.client.post(
            url, {"effective_from": today.isoformat()}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["status"], "active")
        self.assertEqual(data["product_count"], 2)
        price_list = ManufacturerPriceList.objects.get(version=1)
        prices = dict(
            ManufacturerPriceListItem.objects.filter(price_list=price_list).values_list(
                "product_id", "base_price"
            )
        )
        self.assertEqual(prices, {self.product_a.id: 1000, self.product_b.id: 2000})

        # Changing the current product price must not rewrite the snapshot.
        self.product_a.base_price = 1500
        self.product_a.save(update_fields=["base_price"])

        response = self.client.post(
            url, {"effective_from": today.isoformat()}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()["version"], 2)
        price_list.refresh_from_db()
        self.assertEqual(price_list.status, ManufacturerPriceList.Status.ARCHIVED)
        new_list = ManufacturerPriceList.objects.get(version=2)
        new_item = ManufacturerPriceListItem.objects.get(
            price_list=new_list, product=self.product_a
        )
        self.assertEqual(new_item.base_price, 1500)
        # History of the first version is intact.
        old_item = ManufacturerPriceListItem.objects.get(
            price_list=price_list, product=self.product_a
        )
        self.assertEqual(old_item.base_price, 1000)

    def test_publish_selected_products_only(self):
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {
                "effective_from": timezone.localdate().isoformat(),
                "product_ids": [self.product_b.id],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()["product_count"], 1)

    def test_publish_rejects_foreign_product_ids(self):
        foreign = ManufacturerCatalogProduct.objects.create(
            manufacturer=self.other_manufacturer,
            name="بیگانه",
            category=self.category,
            packaging="کیسه",
        )
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {
                "effective_from": timezone.localdate().isoformat(),
                "product_ids": [foreign.id],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_publish_fails_when_no_active_product_exists(self):
        self.inactive_product.delete()
        self.product_a.delete()
        self.product_b.delete()
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {"effective_from": timezone.localdate().isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_future_effective_date_creates_scheduled_version(self):
        self.login(self.owner)
        future = (timezone.localdate() + timedelta(days=5)).isoformat()
        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {"effective_from": future},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()["status"], "scheduled")
        self.assertFalse(
            ManufacturerPriceList.objects.filter(
                status=ManufacturerPriceList.Status.ACTIVE
            ).exists()
        )

    def test_invalid_date_range_is_rejected(self):
        self.login(self.owner)
        today = timezone.localdate()
        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {
                "effective_from": today.isoformat(),
                "effective_until": (today - timedelta(days=1)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.post(
            reverse("manufacturer-prices-publish"),
            {
                "effective_from": today.isoformat(),
                "effective_until": (today - timedelta(days=1)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_price_list_listing_returns_versions_with_filters(self):
        self.login(self.owner)
        publish_url = reverse("manufacturer-prices-publish")
        today = timezone.localdate()
        self.client.post(
            publish_url, {"effective_from": today.isoformat()}, format="json"
        )
        self.client.post(
            publish_url,
            {"effective_from": (today + timedelta(days=3)).isoformat()},
            format="json",
        )
        url = reverse("manufacturer-prices")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.json()["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual([item["version"] for item in results], [2, 1])
        # A future-dated version is scheduled and does not archive the current active one.
        response = self.client.get(url, {"status": "active"})
        self.assertEqual(len(response.json()["results"]), 1)
        response = self.client.get(url, {"status": "scheduled"})
        self.assertEqual(len(response.json()["results"]), 1)
        response = self.client.get(url, {"status": "archived"})
        self.assertEqual(len(response.json()["results"]), 0)


class ManufacturerNetworkTests(ManufacturerTestBase):
    def setUp(self):
        super().setUp()
        self.distributor = Distributor.objects.create(
            owner=self.outsider,
            name="پخش البرز",
            slug="alborz-dist",
            city="کرج",
            status=Distributor.Status.ACTIVE,
        )
        self.pending_distributor = Distributor.objects.create(
            owner=self.outsider,
            name="پخش در انتظار",
            slug="waiting-dist",
            status=Distributor.Status.PENDING,
        )
        self.link = ManufacturerDistributor.objects.create(
            manufacturer=self.manufacturer, distributor=self.distributor
        )
        ManufacturerDistributor.objects.create(
            manufacturer=self.manufacturer, distributor=self.pending_distributor
        )
        self.region = ManufacturerRegion.objects.create(
            manufacturer=self.manufacturer,
            name="شمال تهران",
            city="تهران",
            province="تهران",
        )
        self.region.distributors.add(self.distributor)

    def test_distributors_are_scoped_and_mapped(self):
        ManufacturerDistributor.objects.create(
            manufacturer=self.other_manufacturer, distributor=self.distributor
        )
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-distributors"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.json()["results"]
        self.assertEqual(len(results), 2)
        by_name = {row["name"]: row for row in results}
        active = by_name["پخش البرز"]
        self.assertEqual(active["covered_areas"], ["شمال تهران"])
        self.assertEqual(active["status"], "active")
        self.assertEqual(active["monthly_orders"], 0)
        self.assertEqual(active["on_time_delivery_rate"], 0.0)
        self.assertEqual(by_name["پخش در انتظار"]["status"], "needs_review")
        self.assertEqual(by_name["پخش در انتظار"]["covered_areas"], [])

    def test_distributor_search_and_status_filter(self):
        self.login(self.owner)
        url = reverse("manufacturer-distributors")
        response = self.client.get(url, {"search": "البرز"})
        self.assertEqual(len(response.json()["results"]), 1)
        response = self.client.get(url, {"status": "needs_review"})
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertEqual(
            response.json()["results"][0]["name"], "پخش در انتظار"
        )

    def test_covered_areas_falls_back_to_distributor_city(self):
        self.region.distributors.remove(self.distributor)
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-distributors"))
        by_name = {row["name"]: row for row in response.json()["results"]}
        self.assertEqual(by_name["پخش البرز"]["covered_areas"], ["کرج"])

    def test_regions_are_scoped_and_report_coverage(self):
        other_region = ManufacturerRegion.objects.create(
            manufacturer=self.manufacturer, name="غرب", city="کرج"
        )
        other_region.distributors.add(self.pending_distributor)
        ManufacturerRegion.objects.create(
            manufacturer=self.other_manufacturer, name="منطقهٔ بیگانه"
        )
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-regions"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.json()["results"]
        self.assertEqual(len(results), 2)
        by_name = {row["name"]: row for row in results}
        self.assertTrue(by_name["شمال تهران"]["has_coverage"])
        self.assertEqual(
            by_name["شمال تهران"]["distributors"],
            [{"id": self.distributor.id, "name": self.distributor.name}],
        )
        self.assertFalse(by_name["غرب"]["has_coverage"])
        self.assertEqual(by_name["غرب"]["distributors"], [])

        response = self.client.get(reverse("manufacturer-regions"), {"search": "کرج"})
        self.assertEqual(len(response.json()["results"]), 1)

    def test_distributor_list_includes_distributor_id(self):
        self.login(self.owner)
        response = self.client.get(reverse("manufacturer-distributors"))
        by_name = {row["name"]: row for row in response.json()["results"]}
        self.assertEqual(
            by_name["پخش البرز"]["distributor_id"], self.distributor.id
        )

    def test_owner_can_add_and_remove_active_distributor(self):
        candidate = Distributor.objects.create(
            owner=self.outsider,
            name="پخش تازه",
            slug="new-dist",
            status=Distributor.Status.ACTIVE,
        )
        self.login(self.owner)
        response = self.client.post(
            reverse("manufacturer-distributors"),
            {"distributor_id": candidate.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()["distributor_id"], candidate.id)
        self.assertEqual(response.json()["name"], "پخش تازه")
        link_id = response.json()["id"]
        self.assertTrue(
            ManufacturerDistributor.objects.filter(
                manufacturer=self.manufacturer, distributor=candidate
            ).exists()
        )
        response = self.client.delete(
            reverse("manufacturer-distributor-detail", args=[link_id])
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            ManufacturerDistributor.objects.filter(pk=link_id).exists()
        )

    def test_adding_duplicate_or_invalid_distributor_is_rejected(self):
        self.login(self.owner)
        url = reverse("manufacturer-distributors")
        response = self.client.post(
            url, {"distributor_id": self.distributor.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.post(
            url, {"distributor_id": self.pending_distributor.id}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        for payload in ({"distributor_id": "abc"}, {}, {"distributor_id": 999999}):
            response = self.client.post(url, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_staff_cannot_add_or_remove_distributors(self):
        candidate = Distributor.objects.create(
            owner=self.outsider,
            name="پخش تازه",
            slug="new-dist",
            status=Distributor.Status.ACTIVE,
        )
        self.login(self.staff)
        response = self.client.post(
            reverse("manufacturer-distributors"),
            {"distributor_id": candidate.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.delete(
            reverse("manufacturer-distributor-detail", args=[self.link.id])
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_remove_another_manufacturers_link(self):
        foreign_link = ManufacturerDistributor.objects.create(
            manufacturer=self.other_manufacturer, distributor=self.distributor
        )
        self.login(self.owner)
        response = self.client.delete(
            reverse("manufacturer-distributor-detail", args=[foreign_link.id])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(
            ManufacturerDistributor.objects.filter(pk=foreign_link.id).exists()
        )


class InvitationTests(ManufacturerTestBase):
    def setUp(self):
        super().setUp()
        self.distributor = Distributor.objects.create(
            owner=self.outsider,
            name="پخش همکار",
            slug="partner-dist",
            city="اصفهان",
            status=Distributor.Status.ACTIVE,
        )
        self.link = ManufacturerDistributor.objects.create(
            manufacturer=self.manufacturer, distributor=self.distributor
        )
        self.accepter = User.objects.create_user(
            username="accepter", password="StrongPass123!"
        )

    def create_distributor_invitation(self):
        self.login(self.owner)
        return self.client.post(
            reverse("invitation-create"),
            {
                "target_type": "distributor",
                "target_id": str(self.distributor.id),
            },
            format="json",
        )

    def test_owner_creates_distributor_invitation_with_hashed_token(self):
        response = self.create_distributor_invitation()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data["target_type"], "distributor")
        self.assertEqual(data["target_name"], "پخش همکار")
        self.assertEqual(data["role"], "sales")
        self.assertEqual(data["status"], "pending")
        self.assertEqual(data["max_uses"], 1)
        self.assertTrue(data["token"])
        self.assertIn(f"/invite/{data['token']}", data["url"])
        invitation = Invitation.objects.get()
        self.assertEqual(invitation.manufacturer, self.manufacturer)
        self.assertNotEqual(invitation.token_hash, data["token"])
        self.assertNotIn(data["token"], invitation.token_hash)

    def test_owner_creates_business_owner_invitation(self):
        business = Business.objects.create(
            owner=self.outsider, name="کافهٔ مرکزی", city="تهران"
        )
        self.login(self.owner)
        response = self.client.post(
            reverse("invitation-create"),
            {"target_type": "business-owner", "target_id": str(business.id)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data["target_name"], "کافهٔ مرکزی")
        self.assertEqual(data["role"], "business_owner")

    def test_invitation_for_distributor_outside_network_is_rejected(self):
        foreign = Distributor.objects.create(
            owner=self.outsider, name="پخش غریبه", slug="foreign-dist"
        )
        self.login(self.owner)
        response = self.client.post(
            reverse("invitation-create"),
            {"target_type": "distributor", "target_id": str(foreign.id)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invitation_for_inactive_link_is_rejected(self):
        self.link.is_active = False
        self.link.save(update_fields=["is_active"])
        response = self.create_distributor_invitation()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_target_type_and_empty_target_id_are_rejected(self):
        self.login(self.owner)
        url = reverse("invitation-create")
        response = self.client.post(
            url, {"target_type": "unknown", "target_id": "1"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.post(
            url,
            {"target_type": "business-owner", "target_id": "   "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_staff_cannot_create_invitation(self):
        self.login(self.staff)
        response = self.client.post(
            reverse("invitation-create"),
            {"target_type": "distributor", "target_id": str(self.distributor.id)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_cannot_create_invitation(self):
        response = self.client.post(
            reverse("invitation-create"),
            {"target_type": "distributor", "target_id": str(self.distributor.id)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_revoke_marks_invitation_revoked_and_blocks_acceptance(self):
        token = self.create_distributor_invitation().json()["token"]
        invitation = Invitation.objects.get()
        self.login(self.owner)
        response = self.client.delete(
            reverse("invitation-revoke", args=[invitation.id])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["status"], "revoked")
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.revoked_at)

        self.login(self.accepter)
        response = self.client.post(
            reverse("invitation-token-accept", args=[token])
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_other_manufacturer_cannot_revoke_invitation(self):
        self.create_distributor_invitation()
        invitation = Invitation.objects.get()
        self.login(self.other_owner)
        response = self.client.delete(
            reverse("invitation-revoke", args=[invitation.id])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.revoked_at)

    def test_public_lookup_reports_status_and_unknown_token_404(self):
        token = self.create_distributor_invitation().json()["token"]
        self.client.force_authenticate(None)
        response = self.client.get(
            reverse("invitation-token-lookup", args=[token])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["status"], "pending")
        self.assertEqual(data["target_type"], "distributor")
        self.assertEqual(data["target_name"], "پخش همکار")
        response = self.client.get(
            reverse("invitation-token-lookup", args=["missing-token"])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_distributor_invitation_accept_creates_employee_once(self):
        token = self.create_distributor_invitation().json()["token"]
        accept_url = reverse("invitation-token-accept", args=[token])

        self.client.force_authenticate(None)
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.login(self.accepter)
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        member = DistributorEmployee.objects.get(
            distributor=self.distributor, user=self.accepter
        )
        self.assertEqual(member.role, DistributorEmployee.Role.SALES)
        self.assertTrue(member.is_active)
        invitation = Invitation.objects.get()
        self.assertEqual(invitation.use_count, 1)
        self.assertIsNotNone(invitation.used_at)
        self.assertEqual(invitation.status, "used")

        # Single-use token cannot be consumed again by another user.
        second = User.objects.create_user(
            username="second-accepter", password="StrongPass123!"
        )
        self.login(second)
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            DistributorEmployee.objects.filter(user=second).exists()
        )

    def test_distributor_invitation_uses_explicit_valid_role(self):
        self.login(self.owner)
        token = self.client.post(
            reverse("invitation-create"),
            {
                "target_type": "distributor",
                "target_id": str(self.distributor.id),
                "role": "warehouse",
            },
            format="json",
        ).json()["token"]
        self.login(self.accepter)
        response = self.client.post(
            reverse("invitation-token-accept", args=[token])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        member = DistributorEmployee.objects.get(
            distributor=self.distributor, user=self.accepter
        )
        self.assertEqual(member.role, DistributorEmployee.Role.WAREHOUSE)

    def test_business_owner_invitation_accept_consumes_token(self):
        business = Business.objects.create(
            owner=self.outsider, name="کافهٔ مرکزی", city="تهران"
        )
        self.login(self.owner)
        token = self.client.post(
            reverse("invitation-create"),
            {"target_type": "business-owner", "target_id": str(business.id)},
            format="json",
        ).json()["token"]
        accept_url = reverse("invitation-token-accept", args=[token])

        # Another account cannot consume an invitation issued for this business.
        self.login(self.accepter)
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        invitation = Invitation.objects.get()
        self.assertIsNone(invitation.used_at)

        self.login(self.outsider)
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["target_type"], "business-owner")
        self.assertEqual(response.json()["target_id"], str(business.id))
        invitation = Invitation.objects.get()
        self.assertEqual(invitation.status, "used")
        self.assertFalse(
            DistributorEmployee.objects.filter(user=self.outsider).exists()
        )
        response = self.client.post(accept_url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invitation_accept_reactivates_existing_inactive_employee(self):
        self.login(self.owner)
        token = self.client.post(
            reverse("invitation-create"),
            {
                "target_type": "distributor",
                "target_id": str(self.distributor.id),
                "role": "warehouse",
            },
            format="json",
        ).json()["token"]
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.accepter,
            role=DistributorEmployee.Role.SALES,
            is_active=False,
        )
        self.login(self.accepter)
        response = self.client.post(
            reverse("invitation-token-accept", args=[token])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        member = DistributorEmployee.objects.get(
            distributor=self.distributor, user=self.accepter
        )
        self.assertTrue(member.is_active)
        self.assertEqual(member.role, DistributorEmployee.Role.WAREHOUSE)

    def test_business_owner_invitation_for_missing_business_is_rejected(self):
        self.login(self.owner)
        url = reverse("invitation-create")
        response = self.client.post(
            url,
            {"target_type": "business-owner", "target_id": "999999"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("target_id", response.json())
        response = self.client.post(
            url,
            {"target_type": "business-owner", "target_id": "not-a-number"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Invitation.objects.exists())

    def test_distributor_invitation_accept_rejects_inactive_distributor(self):
        for bad_status in (Distributor.Status.SUSPENDED, Distributor.Status.REJECTED):
            with self.subTest(distributor_status=bad_status):
                self.distributor.status = Distributor.Status.ACTIVE
                self.distributor.save(update_fields=["status"])
                invite = self.create_distributor_invitation().json()
                self.distributor.status = bad_status
                self.distributor.save(update_fields=["status"])
                self.login(self.accepter)
                response = self.client.post(
                    reverse("invitation-token-accept", args=[invite["token"]])
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertFalse(
                    DistributorEmployee.objects.filter(user=self.accepter).exists()
                )
                invitation = Invitation.objects.get(pk=invite["id"])
                self.assertIsNone(invitation.used_at)

    def test_list_invitations_is_scoped_and_filterable(self):
        self.create_distributor_invitation()
        Invitation.objects.create(
            manufacturer=self.other_manufacturer,
            target_type="distributor",
            target_id="999",
            token_hash="x" * 64,
            expires_at=timezone.now() + timedelta(hours=1),
            created_by=self.other_owner,
        )
        self.login(self.staff)
        response = self.client.get(reverse("invitation-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = response.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["target_id"], str(self.distributor.id))
        self.assertNotIn("token", payload["results"][0])

        response = self.client.get(
            reverse("invitation-create"),
            {"target_type": "distributor", "target_id": str(self.distributor.id)},
        )
        self.assertEqual(response.json()["count"], 1)
        response = self.client.get(
            reverse("invitation-create"), {"target_id": "999"}
        )
        self.assertEqual(response.json()["count"], 0)

    def test_expired_invitation_cannot_be_accepted(self):
        token = self.create_distributor_invitation().json()["token"]
        Invitation.objects.update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        self.login(self.accepter)
        response = self.client.post(
            reverse("invitation-token-accept", args=[token])
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            DistributorEmployee.objects.filter(user=self.accepter).exists()
        )

    def test_invitation_accept_fails_when_link_was_deactivated(self):
        token = self.create_distributor_invitation().json()["token"]
        self.link.is_active = False
        self.link.save(update_fields=["is_active"])
        self.login(self.accepter)
        response = self.client.post(
            reverse("invitation-token-accept", args=[token])
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            DistributorEmployee.objects.filter(user=self.accepter).exists()
        )
        invitation = Invitation.objects.get()
        self.assertIsNone(invitation.used_at)
