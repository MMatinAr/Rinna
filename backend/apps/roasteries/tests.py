import importlib
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.models import ProtectedError
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Customer
from apps.commerce.models import CatalogItem

from .models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryEmployee,
    RoasteryInventoryMovement,
    RoasteryPartnershipRequest,
    RoasteryProduct,
    RoasteryProductReview,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryShippingMethod,
)
from .services import (
    add_to_cart,
    advance_order_status,
    ensure_owner_membership,
    set_cart_item_quantity,
)

User = get_user_model()


class RoasteryApiTestCase(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="roastery_owner", password="Owner-pass-2026"
        )
        self.staff = User.objects.create_user(
            username="roastery_staff", password="Staff-pass-2026"
        )
        self.outsider = User.objects.create_user(
            username="outsider", password="Outsider-pass-26"
        )
        self.roastery = Roastery.objects.create(
            owner=self.owner,
            name="رستری نمونه",
            slug="sample-roastery",
            status=Roastery.Status.ACTIVE,
        )
        self.owner_membership = ensure_owner_membership(self.roastery)
        self.staff_membership = RoasteryEmployee.objects.create(
            roastery=self.roastery, user=self.staff
        )

    def authenticate(self, user):
        self.client.force_authenticate(user)


class AccessTests(RoasteryApiTestCase):
    def test_anonymous_request_is_rejected(self):
        response = self.client.get(reverse("roastery-me"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_without_membership_is_rejected(self):
        self.authenticate(self.outsider)
        response = self.client.get(reverse("roastery-me"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_can_read_profile(self):
        self.authenticate(self.staff)
        response = self.client.get(reverse("roastery-me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["slug"], "sample-roastery")

    def test_employee_cannot_write(self):
        self.authenticate(self.staff)
        response = self.client.post(
            reverse("roastery-product-list"),
            {"name": "بلند خانه"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_edit_profile_but_not_status(self):
        self.authenticate(self.owner)
        response = self.client.patch(
            reverse("roastery-me"),
            {"city": "تهران", "status": Roastery.Status.SUSPENDED},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertEqual(self.roastery.city, "تهران")
        self.assertEqual(self.roastery.status, Roastery.Status.ACTIVE)

    def test_owner_saves_shop_contact_fields(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            reverse("roastery-me"),
            {
                "province": "تهران",
                "address_text": "خیابان ولیعصر، پلاک ۱۰",
                "landline_phone": "02188776655",
                "mobile_phone": "09121234567",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertEqual(self.roastery.province, "تهران")
        self.assertEqual(self.roastery.address_text, "خیابان ولیعصر، پلاک ۱۰")
        self.assertEqual(self.roastery.landline_phone, "02188776655")
        self.assertEqual(self.roastery.mobile_phone, "09121234567")

    def test_owner_saves_instagram_and_website_links(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            reverse("roastery-me"),
            {
                "instagram_url": "instagram.com/sample.roastery",
                "website_url": "https://sample-roastery.ir",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertEqual(
            self.roastery.instagram_url,
            "https://instagram.com/sample.roastery",
        )
        self.assertEqual(self.roastery.website_url, "https://sample-roastery.ir")
        self.assertEqual(
            response.data["instagram_url"],
            "https://instagram.com/sample.roastery",
        )

        invalid = self.client.patch(
            reverse("roastery-me"),
            {"website_url": "not a url"},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("website_url", invalid.data)

        cleared = self.client.patch(
            reverse("roastery-me"),
            {"instagram_url": "", "website_url": ""},
            format="json",
        )
        self.assertEqual(cleared.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertEqual(self.roastery.instagram_url, "")
        self.assertEqual(self.roastery.website_url, "")

    def test_slug_is_not_editable(self):
        self.authenticate(self.owner)
        original_slug = self.roastery.slug

        response = self.client.patch(
            reverse("roastery-me"), {"slug": "رستری-نمونه"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertEqual(self.roastery.slug, original_slug)

    def test_owner_uploads_avatar(self):
        self.authenticate(self.owner)
        buffer = BytesIO()
        Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")

        response = self.client.patch(
            reverse("roastery-me"),
            {
                "avatar": SimpleUploadedFile(
                    "logo.png", buffer.getvalue(), content_type="image/png"
                )
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertTrue(self.roastery.avatar.name.startswith("roastery-avatars/"))
        self.roastery.avatar.delete(save=False)

    def test_browsable_api_renders_forbidden_response(self):
        self.authenticate(self.outsider)

        response = self.client.get(reverse("roastery-me"), HTTP_ACCEPT="text/html")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_rejected_roastery_is_blocked_with_message(self):
        self.roastery.status = Roastery.Status.REJECTED
        self.roastery.save(update_fields=["status"])
        self.authenticate(self.owner)

        response = self.client.get(reverse("roastery-me"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("رد شده", response.data["detail"])

    def test_suspended_roastery_is_blocked_with_message(self):
        self.roastery.status = Roastery.Status.SUSPENDED
        self.roastery.save(update_fields=["status"])
        self.authenticate(self.owner)

        response = self.client.get(reverse("roastery-product-list"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("تعلیق", response.data["detail"])

    def test_multi_membership_requires_workspace_header_and_uses_selected_roastery(self):
        second = Roastery.objects.create(
            owner=self.owner,
            name="رستری دوم",
            slug="second-roastery",
            status=Roastery.Status.ACTIVE,
        )
        RoasteryEmployee.objects.create(
            roastery=second,
            user=self.owner,
            role=RoasteryEmployee.Role.ADMIN,
        )
        self.authenticate(self.owner)

        ambiguous = self.client.get(reverse("roastery-me"))
        self.assertEqual(ambiguous.status_code, status.HTTP_400_BAD_REQUEST)

        selected = self.client.get(
            reverse("roastery-me"), HTTP_X_ROASTERY_SLUG="second-roastery"
        )
        self.assertEqual(selected.status_code, status.HTTP_200_OK)
        self.assertEqual(selected.data["slug"], "second-roastery")

        first = self.client.get(
            reverse("roastery-me"), HTTP_X_ROASTERY_SLUG=self.roastery.slug
        )
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["slug"], self.roastery.slug)

        unknown = self.client.get(
            reverse("roastery-me"), HTTP_X_ROASTERY_SLUG="not-mine"
        )
        self.assertEqual(unknown.status_code, status.HTTP_403_FORBIDDEN)

    def test_workspace_header_must_match_membership_even_for_single_roastery(self):
        self.authenticate(self.staff)

        response = self.client.get(
            reverse("roastery-me"), HTTP_X_ROASTERY_SLUG="not-mine"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class ProductTests(RoasteryApiTestCase):
    def test_product_coffee_type_uses_enum_choices(self):
        self.authenticate(self.owner)

        created = self.client.post(
            reverse("roastery-product-list"),
            {"name": "عربیکا تست", "coffee_type": RoasteryProduct.CoffeeType.ARABICA},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["coffee_type"], "arabica")

        invalid = self.client.post(
            reverse("roastery-product-list"),
            {"name": "نامعتبر", "coffee_type": "عربیکا"},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("coffee_type", invalid.data)

    def test_owner_creates_product_and_variant(self):
        self.authenticate(self.owner)
        product_response = self.client.post(
            reverse("roastery-product-list"),
            {
                "name": "اتیوپی سیدامو",
                "product_code": "ET-SID-250",
                "roast_level": RoasteryProduct.RoastLevel.LIGHT,
                "origin_type": RoasteryProduct.OriginType.SINGLE_ORIGIN,
            },
            format="json",
        )
        self.assertEqual(product_response.status_code, status.HTTP_201_CREATED)
        product_id = product_response.data["id"]

        variant_response = self.client.post(
            reverse("roastery-variant-list", args=[product_id]),
            {"quantity": 250, "unit": "gram", "price": "640000.00", "stock_quantity": 12},
            format="json",
        )

        self.assertEqual(variant_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            RoasteryProductVariant.objects.get(pk=variant_response.data["id"]).stock_quantity,
            12,
        )

    def test_future_roast_date_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-product-list"),
            {
                "name": "بلند فردا",
                "roasted_at": (timezone.localdate() + timedelta(days=1)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("roasted_at", response.data)

    def test_today_and_past_roast_dates_are_accepted(self):
        self.authenticate(self.owner)

        today_response = self.client.post(
            reverse("roastery-product-list"),
            {"name": "بلند امروز", "roasted_at": timezone.localdate().isoformat()},
            format="json",
        )
        past_response = self.client.post(
            reverse("roastery-product-list"),
            {
                "name": "بلند دیروز",
                "roasted_at": (timezone.localdate() - timedelta(days=1)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(today_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(past_response.status_code, status.HTTP_201_CREATED)

    def test_pending_roastery_cannot_publish(self):
        self.roastery.status = Roastery.Status.PENDING
        self.roastery.save(update_fields=["status"])
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-product-list"),
            {
                "name": "بلند خانه",
                "publication_status": RoasteryProduct.PublicationStatus.PUBLISHED,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("publication_status", response.data)

    def test_pending_roastery_can_keep_drafts(self):
        self.roastery.status = Roastery.Status.PENDING
        self.roastery.save(update_fields=["status"])
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-product-list"), {"name": "بلند خانه"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["publication_status"],
            RoasteryProduct.PublicationStatus.DRAFT,
        )

    def test_duplicate_product_code_is_rejected(self):
        RoasteryProduct.objects.create(
            roastery=self.roastery, name="اول", product_code="DUP-1"
        )
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-product-list"),
            {"name": "دوم", "product_code": "DUP-1"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("product_code", response.data)

    def test_blank_product_code_is_stored_as_null(self):
        self.authenticate(self.owner)

        first = self.client.post(
            reverse("roastery-product-list"),
            {"name": "بدون کد اول", "product_code": ""},
            format="json",
        )
        second = self.client.post(
            reverse("roastery-product-list"),
            {"name": "بدون کد دوم", "product_code": "   "},
            format="json",
        )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(
            RoasteryProduct.objects.get(pk=first.data["id"]).product_code
        )
        self.assertIsNone(
            RoasteryProduct.objects.get(pk=second.data["id"]).product_code
        )

    def test_owner_uploads_product_image(self):
        self.authenticate(self.owner)
        buffer = BytesIO()
        Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")

        response = self.client.post(
            reverse("roastery-product-list"),
            {
                "name": "محصول تصویردار",
                "image": SimpleUploadedFile(
                    "bean.png", buffer.getvalue(), content_type="image/png"
                ),
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        product = RoasteryProduct.objects.get(pk=response.data["id"])
        self.assertTrue(product.image.name.startswith("roastery-products/"))
        product.image.delete(save=False)

    def test_duplicate_variant_size_is_rejected(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        RoasteryProductVariant.objects.create(
            roastery_product=product, quantity=250, unit="gram", price="640000.00"
        )
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-variant-list", args=[product.pk]),
            {"quantity": 250, "unit": "gram", "price": "650000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_liter_is_stored_as_milliliter(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="قهوه سرددم")
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-variant-list", args=[product.pk]),
            {"quantity": 1, "unit": "liter", "price": "320000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        variant = RoasteryProductVariant.objects.get(pk=response.data["id"])
        self.assertEqual(variant.quantity, 1000)
        self.assertEqual(variant.unit, RoasteryProductVariant.Unit.MILLILITER)
        self.assertEqual(variant.display_quantity, 1)
        self.assertEqual(variant.display_unit, RoasteryProductVariant.Unit.LITER)
        self.assertEqual(variant.package_size_display(), "1 لیتر")

    def test_kilogram_keeps_the_chosen_unit_for_display(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-variant-list", args=[product.pk]),
            {"quantity": 1, "unit": "kilogram", "price": "2400000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        variant = RoasteryProductVariant.objects.get(pk=response.data["id"])
        self.assertEqual(variant.quantity, 1000)
        self.assertEqual(variant.unit, RoasteryProductVariant.Unit.GRAM)
        self.assertEqual(response.data["display_quantity"], 1)
        self.assertEqual(response.data["display_unit"], "kilogram")
        self.assertEqual(variant.package_size_display(), "1 کیلوگرم")

        priced = self.client.patch(
            reverse("roastery-variant-detail", args=[product.pk, variant.pk]),
            {"price": "2500000.00"},
            format="json",
        )
        self.assertEqual(priced.status_code, status.HTTP_200_OK)
        variant.refresh_from_db()
        self.assertEqual(variant.package_size_display(), "1 کیلوگرم")

        resized = self.client.patch(
            reverse("roastery-variant-detail", args=[product.pk, variant.pk]),
            {"quantity": 500, "unit": "gram"},
            format="json",
        )
        self.assertEqual(resized.status_code, status.HTTP_200_OK)
        variant.refresh_from_db()
        self.assertEqual(variant.package_size_display(), "500 گرم")

    def test_same_size_in_another_unit_is_rejected(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        RoasteryProductVariant.objects.create(
            roastery_product=product, quantity=1000, unit="gram", price="2300000.00"
        )
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-variant-list", args=[product.pk]),
            {"quantity": 1, "unit": "kilogram", "price": "2400000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_variant_unit_must_match_the_product(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        RoasteryProductVariant.objects.create(
            roastery_product=product, quantity=250, unit="gram", price="640000.00"
        )
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-variant-list", args=[product.pk]),
            {"quantity": 250, "unit": "milliliter", "price": "320000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_database_rejects_non_base_unit(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        variant = RoasteryProductVariant.objects.create(
            roastery_product=product, quantity=250, unit="gram", price="640000.00"
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryProductVariant.objects.filter(pk=variant.pk).update(unit="kilogram")

    def test_database_rejects_blank_product_code(self):
        product = RoasteryProduct.objects.create(
            roastery=self.roastery, name="بلند", product_code="BL-1"
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryProduct.objects.filter(pk=product.pk).update(product_code="")

    def test_product_with_variants_cannot_be_deleted(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        RoasteryProductVariant.objects.create(
            roastery_product=product, quantity=250, unit="gram", price="640000.00"
        )

        with self.assertRaises(ProtectedError):
            product.delete()

    def test_negative_price_is_rejected(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-variant-list", args=[product.pk]),
            {"quantity": 500, "unit": "gram", "price": "-1.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", response.data)

    def test_delete_archives_product(self):
        product = RoasteryProduct.objects.create(roastery=self.roastery, name="بلند")
        self.authenticate(self.owner)

        response = self.client.delete(
            reverse("roastery-product-detail", args=[product.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        product.refresh_from_db()
        self.assertEqual(
            product.publication_status, RoasteryProduct.PublicationStatus.ARCHIVED
        )

    def test_products_of_other_roasteries_are_invisible(self):
        other_owner = User.objects.create_user(
            username="other_owner", password="Other-pass-2026"
        )
        other = Roastery.objects.create(
            owner=other_owner, name="رستری دیگر", slug="other-roastery"
        )
        foreign_product = RoasteryProduct.objects.create(roastery=other, name="مخفی")
        self.authenticate(self.owner)

        list_response = self.client.get(reverse("roastery-product-list"))
        detail_response = self.client.get(
            reverse("roastery-product-detail", args=[foreign_product.pk])
        )
        variant_response = self.client.get(
            reverse("roastery-variant-list", args=[foreign_product.pk])
        )

        self.assertEqual(list_response.data["count"], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(variant_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_browsable_api_renders_missing_variant_list(self):
        other_owner = User.objects.create_user(
            username="other_owner", password="Other-pass-2026"
        )
        other = Roastery.objects.create(
            owner=other_owner, name="رستری دیگر", slug="other-roastery"
        )
        foreign_product = RoasteryProduct.objects.create(roastery=other, name="مخفی")
        self.authenticate(self.owner)

        response = self.client.get(
            reverse("roastery-variant-list", args=[foreign_product.pk]),
            HTTP_ACCEPT="text/html",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class EmployeeTests(RoasteryApiTestCase):
    def test_owner_membership_is_created_as_admin(self):
        self.assertEqual(self.owner_membership.role, RoasteryEmployee.Role.ADMIN)

    def test_owner_of_two_roasteries_is_admin_in_both(self):
        new_owner = User.objects.create_user(
            username="new_owner", password="New-pass-2026"
        )
        RoasteryEmployee.objects.create(roastery=self.roastery, user=new_owner)
        second = Roastery.objects.create(
            owner=new_owner, name="رستری دوم", slug="second-roastery"
        )

        membership = ensure_owner_membership(second)

        self.assertEqual(membership.roastery, second)
        self.assertEqual(membership.role, RoasteryEmployee.Role.ADMIN)
        self.assertEqual(RoasteryEmployee.objects.filter(user=new_owner).count(), 2)

    def test_owner_can_add_employee(self):
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-employee-list"),
            {"username": "outsider", "role": RoasteryEmployee.Role.EMPLOYEE},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            RoasteryEmployee.objects.filter(
                roastery=self.roastery, user=self.outsider
            ).exists()
        )

    def test_user_already_in_a_roastery_cannot_be_added(self):
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-employee-list"), {"username": "roastery_staff"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)

    def test_owner_membership_cannot_be_removed(self):
        self.authenticate(self.owner)

        response = self.client.delete(
            reverse("roastery-employee-detail", args=[self.owner_membership.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(
            RoasteryEmployee.objects.filter(pk=self.owner_membership.pk).exists()
        )


class ShippingMethodTests(RoasteryApiTestCase):
    def test_owner_manages_shipping_methods(self):
        self.authenticate(self.owner)

        create_response = self.client.post(
            reverse("roastery-shipping-method-list"),
            {
                "name": "پیک شهری",
                "method_type": "courier",
                "shipping_cost": "45000.00",
                "estimated_delivery": "همان روز",
            },
            format="json",
        )
        method_id = create_response.data["id"]
        update_response = self.client.patch(
            reverse("roastery-shipping-method-detail", args=[method_id]),
            {"is_active": False},
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertFalse(update_response.data["is_active"])

    def test_negative_shipping_cost_is_rejected(self):
        self.authenticate(self.owner)

        response = self.client.post(
            reverse("roastery-shipping-method-list"),
            {"name": "پست", "method_type": "post", "shipping_cost": "-1000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("shipping_cost", response.data)

    def test_owner_creates_methods_with_a_type(self):
        self.authenticate(self.owner)

        for method_type, name in (("courier", "پیک شهری"), ("post", "ارسال با پست")):
            with self.subTest(method_type=method_type):
                response = self.client.post(
                    reverse("roastery-shipping-method-list"),
                    {"name": name, "method_type": method_type, "shipping_cost": "65000.00"},
                    format="json",
                )

                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
                self.assertEqual(response.data["method_type"], method_type)
        self.assertEqual(
            RoasteryShippingMethod.objects.filter(
                roastery=self.roastery, method_type="post"
            ).count(),
            1,
        )

    def test_method_type_is_required_and_must_be_known(self):
        self.authenticate(self.owner)

        missing = self.client.post(
            reverse("roastery-shipping-method-list"),
            {"name": "پیک شهری"},
            format="json",
        )
        responses = {
            "drone": self.client.post(
                reverse("roastery-shipping-method-list"),
                {"name": "پیک شهری", "method_type": "drone"},
                format="json",
            ),
        }

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("method_type", missing.data)
        for method_type, response in responses.items():
            with self.subTest(method_type=method_type):
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("method_type", response.data)
        self.assertFalse(RoasteryShippingMethod.objects.exists())

    def test_pickup_method_must_be_free(self):
        self.authenticate(self.owner)
        url = reverse("roastery-shipping-method-list")

        paid = self.client.post(
            url,
            {
                "name": "خرید حضوری",
                "method_type": "pickup",
                "shipping_cost": "15000.00",
            },
            format="json",
        )
        free = self.client.post(
            url,
            {
                "name": "خرید حضوری",
                "method_type": "pickup",
                "shipping_cost": "0",
            },
            format="json",
        )

        self.assertEqual(paid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("shipping_cost", paid.data)
        self.assertEqual(free.status_code, status.HTTP_201_CREATED)
        self.assertEqual(free.data["method_type"], "pickup")

        updated = self.client.patch(
            reverse("roastery-shipping-method-detail", args=[free.data["id"]]),
            {"shipping_cost": "5000.00"},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("shipping_cost", updated.data)


class VariantCatalogLinkTests(RoasteryApiTestCase):
    def setUp(self):
        super().setUp()
        self.product = RoasteryProduct.objects.create(
            roastery=self.roastery, name="بلند کاتالوگ‌دار"
        )
        self.kilogram_item = CatalogItem.objects.create(
            name="دانه قهوه کیلویی",
            kind=CatalogItem.Kind.INGREDIENT,
            base_unit=CatalogItem.BaseUnit.KILOGRAM,
        )
        self.liter_item = CatalogItem.objects.create(
            name="شیر لیتری",
            kind=CatalogItem.Kind.INGREDIENT,
            base_unit=CatalogItem.BaseUnit.LITER,
        )
        self.gram_item = CatalogItem.objects.create(
            name="دانه قهوه گرمی",
            kind=CatalogItem.Kind.INGREDIENT,
            base_unit=CatalogItem.BaseUnit.GRAM,
        )
        self.inactive_item = CatalogItem.objects.create(
            name="کالای غیرفعال",
            kind=CatalogItem.Kind.INGREDIENT,
            base_unit=CatalogItem.BaseUnit.GRAM,
            is_active=False,
        )

    def test_variant_links_compatible_catalog_item_with_unit_conversion(self):
        self.authenticate(self.owner)
        response = self.client.post(
            reverse("roastery-variant-list", args=[self.product.pk]),
            {
                "quantity": 1,
                "unit": "kilogram",
                "price": "1200000.00",
                "stock_quantity": 4,
                "catalog_item": self.kilogram_item.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["catalog_item"], self.kilogram_item.pk)
        self.assertEqual(response.data["catalog_item_name"], "دانه قهوه کیلویی")
        self.assertEqual(response.data["catalog_item_unit"], "kilogram")
        variant = RoasteryProductVariant.objects.get(pk=response.data["id"])
        self.assertEqual(variant.quantity, 1000)
        self.assertEqual(variant.unit, RoasteryProductVariant.Unit.GRAM)
        self.assertEqual(variant.catalog_item_id, self.kilogram_item.pk)

        liquid_product = RoasteryProduct.objects.create(
            roastery=self.roastery, name="نوشیدنی کاتالوگ‌دار"
        )
        liquid = self.client.post(
            reverse("roastery-variant-list", args=[liquid_product.pk]),
            {
                "quantity": 2,
                "unit": "liter",
                "price": "300000.00",
                "catalog_item": self.liter_item.pk,
            },
            format="json",
        )
        self.assertEqual(liquid.status_code, status.HTTP_201_CREATED)
        liquid_variant = RoasteryProductVariant.objects.get(pk=liquid.data["id"])
        self.assertEqual(liquid_variant.quantity, 2000)
        self.assertEqual(liquid_variant.unit, RoasteryProductVariant.Unit.MILLILITER)
        self.assertEqual(liquid_variant.catalog_item_id, self.liter_item.pk)

        updated = self.client.patch(
            reverse("roastery-variant-detail", args=[self.product.pk, variant.pk]),
            {"catalog_item": self.gram_item.pk},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["catalog_item"], self.gram_item.pk)
        self.assertEqual(updated.data["catalog_item_unit"], "gram")

        cleared = self.client.patch(
            reverse("roastery-variant-detail", args=[self.product.pk, variant.pk]),
            {"catalog_item": None},
            format="json",
        )
        self.assertEqual(cleared.status_code, status.HTTP_200_OK)
        self.assertIsNone(cleared.data["catalog_item"])
        self.assertIsNone(cleared.data["catalog_item_name"])
        self.assertIsNone(cleared.data["catalog_item_unit"])
        variant.refresh_from_db()
        self.assertIsNone(variant.catalog_item_id)

    def test_variant_rejects_incompatible_inactive_and_changed_unit_catalog_links(self):
        self.authenticate(self.owner)
        incompatible = self.client.post(
            reverse("roastery-variant-list", args=[self.product.pk]),
            {
                "quantity": 250,
                "unit": "milliliter",
                "price": "320000.00",
                "catalog_item": self.kilogram_item.pk,
            },
            format="json",
        )
        self.assertEqual(incompatible.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("catalog_item", incompatible.data)

        inactive = self.client.post(
            reverse("roastery-variant-list", args=[self.product.pk]),
            {
                "quantity": 250,
                "unit": "gram",
                "price": "320000.00",
                "catalog_item": self.inactive_item.pk,
            },
            format="json",
        )
        self.assertEqual(inactive.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("catalog_item", inactive.data)

        variant_response = self.client.post(
            reverse("roastery-variant-list", args=[self.product.pk]),
            {
                "quantity": 250,
                "unit": "gram",
                "price": "320000.00",
                "catalog_item": self.gram_item.pk,
            },
            format="json",
        )
        self.assertEqual(variant_response.status_code, status.HTTP_201_CREATED)
        detail_url = reverse(
            "roastery-variant-detail",
            args=[self.product.pk, variant_response.data["id"]],
        )
        changed_unit = self.client.patch(
            detail_url, {"unit": "milliliter"}, format="json"
        )
        self.assertEqual(changed_unit.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("catalog_item", changed_unit.data)

        changed_item = self.client.patch(
            detail_url,
            {"catalog_item": self.liter_item.pk},
            format="json",
        )
        self.assertEqual(changed_item.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("catalog_item", changed_item.data)
        variant = RoasteryProductVariant.objects.get(pk=variant_response.data["id"])
        self.assertEqual(variant.catalog_item_id, self.gram_item.pk)


class PublicCatalogTests(RoasteryApiTestCase):
    def setUp(self):
        super().setUp()
        self.published = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="اتیوپی سیدامو",
            product_code="ET-SID-250",
            roast_level=RoasteryProduct.RoastLevel.LIGHT,
            origin_type=RoasteryProduct.OriginType.SINGLE_ORIGIN,
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        self.active_variant = RoasteryProductVariant.objects.create(
            roastery_product=self.published,
            quantity=250,
            unit="gram",
            price="640000.00",
            stock_quantity=5,
        )
        RoasteryProductVariant.objects.create(
            roastery_product=self.published,
            quantity=1000,
            unit="gram",
            price="2300000.00",
            is_active=False,
        )

    def list_products(self, **params):
        return self.client.get(reverse("market-roastery-product-list"), params)

    def test_anonymous_buyer_sees_published_product_with_active_variants(self):
        response = self.list_products()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        product = response.data["results"][0]
        self.assertEqual(product["name"], "اتیوپی سیدامو")
        self.assertEqual(
            product["roastery"],
            {
                "id": self.roastery.id,
                "name": "رستری نمونه",
                "slug": "sample-roastery",
                "city": "",
            },
        )
        self.assertEqual(
            [variant["id"] for variant in product["variants"]],
            [self.active_variant.id],
        )
        self.assertEqual(product["variants"][0]["stock_quantity"], 5)
        self.assertEqual(product["rating"], {"average": None, "count": 0})
        self.assertNotIn("product_code", product)
        self.assertNotIn("publication_status", product)

    def test_draft_and_archived_products_are_hidden(self):
        RoasteryProduct.objects.create(roastery=self.roastery, name="پیش‌نویس")
        RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بایگانی‌شده",
            publication_status=RoasteryProduct.PublicationStatus.ARCHIVED,
        )

        response = self.list_products()

        self.assertEqual(response.data["count"], 1)

    def test_products_of_unapproved_roasteries_are_hidden(self):
        for index, roastery_status in enumerate(
            [
                Roastery.Status.PENDING,
                Roastery.Status.REJECTED,
                Roastery.Status.SUSPENDED,
            ]
        ):
            owner = User.objects.create_user(
                username=f"owner_{index}", password="Owner-pass-2026"
            )
            roastery = Roastery.objects.create(
                owner=owner,
                name=f"رستری {index}",
                slug=f"roastery-{index}",
                status=roastery_status,
            )
            RoasteryProduct.objects.create(
                roastery=roastery,
                name=f"محصول {index}",
                publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
            )

        response = self.list_products()

        self.assertEqual(response.data["count"], 1)

    def test_search_matches_product_name(self):
        RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بلند خانه",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )

        response = self.list_products(search="اتیوپی")

        self.assertEqual(
            [item["name"] for item in response.data["results"]],
            ["اتیوپی سیدامو"],
        )

    def test_filters_by_roast_level_and_origin_type(self):
        RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بلند تیره",
            roast_level=RoasteryProduct.RoastLevel.DARK,
            origin_type=RoasteryProduct.OriginType.BLEND,
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )

        light = self.list_products(roast_level=RoasteryProduct.RoastLevel.LIGHT)
        blend = self.list_products(origin_type=RoasteryProduct.OriginType.BLEND)

        self.assertEqual(
            [item["name"] for item in light.data["results"]], ["اتیوپی سیدامو"]
        )
        self.assertEqual(
            [item["name"] for item in blend.data["results"]], ["بلند تیره"]
        )

    def test_filters_by_roastery_id_and_slug(self):
        other_owner = User.objects.create_user(
            username="other_owner", password="Other-pass-2026"
        )
        other = Roastery.objects.create(
            owner=other_owner,
            name="رستری دیگر",
            slug="other-roastery",
            status=Roastery.Status.ACTIVE,
        )
        RoasteryProduct.objects.create(
            roastery=other,
            name="محصول دیگر",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )

        by_id = self.list_products(roastery=other.id)
        by_slug = self.list_products(roastery_slug="other-roastery")

        self.assertEqual(
            [item["name"] for item in by_id.data["results"]], ["محصول دیگر"]
        )
        self.assertEqual(
            [item["name"] for item in by_slug.data["results"]], ["محصول دیگر"]
        )

    def test_non_numeric_roastery_filter_is_rejected(self):
        response = self.list_products(roastery="abc")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("roastery", response.data)

    def create_published(self, name, **fields):
        return RoasteryProduct.objects.create(
            roastery=self.roastery,
            name=name,
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
            **fields,
        )

    def create_package(self, product, price, stock_quantity=3):
        return RoasteryProductVariant.objects.create(
            roastery_product=product,
            quantity=250,
            unit="gram",
            price=price,
            stock_quantity=stock_quantity,
        )

    def read_product(self, pk):
        return self.client.get(reverse("market-roastery-product-detail", args=[pk]))

    def test_buyer_reads_product_detail(self):
        response = self.read_product(self.published.id)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "اتیوپی سیدامو")
        self.assertEqual(
            response.data["roast_level"], RoasteryProduct.RoastLevel.LIGHT
        )
        self.assertEqual(response.data["roastery"]["slug"], "sample-roastery")
        self.assertEqual(
            [variant["id"] for variant in response.data["variants"]],
            [self.active_variant.id],
        )
        self.assertNotIn("product_code", response.data)
        self.assertNotIn("publication_status", response.data)

    def test_detail_is_hidden_for_unpublished_products_and_unapproved_roasteries(self):
        draft = RoasteryProduct.objects.create(roastery=self.roastery, name="پیش‌نویس")
        archived = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بایگانی‌شده",
            publication_status=RoasteryProduct.PublicationStatus.ARCHIVED,
        )
        self.roastery.status = Roastery.Status.SUSPENDED
        self.roastery.save(update_fields=["status"])

        for product in (self.published, draft, archived):
            with self.subTest(product=product.name):
                response = self.read_product(product.id)

                self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unknown_product_detail_is_not_found(self):
        response = self.read_product(self.published.id + 100)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_filters_by_coffee_type(self):
        self.published.coffee_type = RoasteryProduct.CoffeeType.ARABICA
        self.published.save(update_fields=["coffee_type"])
        self.create_published("روبوستا", coffee_type=RoasteryProduct.CoffeeType.ROBUSTA)

        response = self.list_products(coffee_type=RoasteryProduct.CoffeeType.ARABICA)

        self.assertEqual(
            [item["name"] for item in response.data["results"]], ["اتیوپی سیدامو"]
        )

    def test_products_are_sorted_by_newest_by_default(self):
        older = self.create_published("قدیمی")
        newer = self.create_published("جدید")

        response = self.list_products()

        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [newer.id, older.id, self.published.id],
        )

    def test_products_are_sorted_by_roast_date_with_undated_last(self):
        today = timezone.localdate()
        self.create_published("تازه", roasted_at=today)
        self.create_published("کهنه", roasted_at=today - timedelta(days=10))
        self.create_published("بی‌تاریخ")

        response = self.list_products(sort="roast")

        self.assertEqual(
            [item["name"] for item in response.data["results"]],
            ["تازه", "کهنه", "بی‌تاریخ", "اتیوپی سیدامو"],
        )

    def test_products_are_sorted_by_their_cheapest_active_package(self):
        cheap = self.create_published("ارزان")
        self.create_package(cheap, "300000.00")
        RoasteryProductVariant.objects.create(
            roastery_product=cheap, quantity=1000, unit="gram", price="1100000.00"
        )
        RoasteryProductVariant.objects.create(
            roastery_product=cheap,
            quantity=500,
            unit="gram",
            price="100000.00",
            is_active=False,
        )
        expensive = self.create_published("گران")
        self.create_package(expensive, "900000.00")
        self.create_published("بی‌بسته")

        ascending = self.list_products(sort="price_asc")
        descending = self.list_products(sort="price_desc")

        self.assertEqual(
            [item["name"] for item in ascending.data["results"]],
            ["ارزان", "اتیوپی سیدامو", "گران", "بی‌بسته"],
        )
        self.assertEqual(
            [item["name"] for item in descending.data["results"]],
            ["گران", "اتیوپی سیدامو", "ارزان", "بی‌بسته"],
        )

    def test_unknown_sort_is_rejected(self):
        response = self.list_products(sort="rating")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("sort", response.data)

    def test_in_stock_filter_keeps_products_with_an_available_package(self):
        sold_out = self.create_published("ناموجود")
        self.create_package(sold_out, "500000.00", stock_quantity=0)
        self.create_published("بی‌بسته")

        in_stock = self.list_products(in_stock="true")
        everything = self.list_products(in_stock="false")

        self.assertEqual(
            [item["name"] for item in in_stock.data["results"]], ["اتیوپی سیدامو"]
        )
        self.assertEqual(everything.data["count"], 3)

    def test_invalid_in_stock_filter_is_rejected(self):
        response = self.list_products(in_stock="maybe")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("in_stock", response.data)

    def test_price_range_must_match_one_and_the_same_active_package(self):
        cheap = self.create_published("ارزان")
        self.create_package(cheap, "300000.00")
        mixed = self.create_published("ترکیبی")
        self.create_package(mixed, "300000.00", stock_quantity=0)
        RoasteryProductVariant.objects.create(
            roastery_product=mixed,
            quantity=1000,
            unit="gram",
            price="2000000.00",
            stock_quantity=4,
        )

        in_range = self.list_products(min_price="600000", max_price="700000")
        affordable = self.list_products(min_price="200000", max_price="400000")
        affordable_in_stock = self.list_products(
            min_price="200000", max_price="400000", in_stock="true"
        )

        self.assertEqual(
            [item["name"] for item in in_range.data["results"]], ["اتیوپی سیدامو"]
        )
        self.assertEqual(
            [item["name"] for item in affordable.data["results"]], ["ترکیبی", "ارزان"]
        )
        self.assertEqual(
            [item["name"] for item in affordable_in_stock.data["results"]], ["ارزان"]
        )

    def test_invalid_price_filter_is_rejected(self):
        response = self.list_products(min_price="ارزان")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("min_price", response.data)


class PublicRoasteryTests(RoasteryApiTestCase):
    def setUp(self):
        super().setUp()
        self.roastery.city = "تهران"
        self.roastery.bio = "رستری تخصصی قهوه"
        self.roastery.landline_phone = "02188776655"
        self.roastery.mobile_phone = "09121234567"
        self.roastery.instagram_url = "https://instagram.com/sample.roastery"
        self.roastery.website_url = "https://sample-roastery.ir"
        self.roastery.save(
            update_fields=[
                "city",
                "bio",
                "landline_phone",
                "mobile_phone",
                "instagram_url",
                "website_url",
            ]
        )
        RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="اتیوپی سیدامو",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        RoasteryProduct.objects.create(roastery=self.roastery, name="پیش‌نویس")

    def list_roasteries(self, **params):
        return self.client.get(reverse("market-roastery-list"), params)

    def read_roastery(self, slug):
        return self.client.get(reverse("market-roastery-detail", args=[slug]))

    def test_anonymous_buyer_sees_active_roasteries_with_published_product_count(self):
        response = self.list_roasteries()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0],
            {
                "id": self.roastery.id,
                "name": "رستری نمونه",
                "slug": "sample-roastery",
                "city": "تهران",
                "bio": "رستری تخصصی قهوه",
                "avatar": None,
                "product_count": 1,
                "rating": {"average": None, "count": 0},
            },
        )

    def test_unapproved_roasteries_are_hidden(self):
        for index, roastery_status in enumerate(
            [
                Roastery.Status.PENDING,
                Roastery.Status.REJECTED,
                Roastery.Status.SUSPENDED,
            ]
        ):
            owner = User.objects.create_user(
                username=f"owner_{index}", password="Owner-pass-2026"
            )
            Roastery.objects.create(
                owner=owner,
                name=f"رستری {index}",
                slug=f"roastery-{index}",
                status=roastery_status,
            )

        response = self.list_roasteries()

        self.assertEqual(response.data["count"], 1)

    def test_search_matches_roastery_name_and_city(self):
        other_owner = User.objects.create_user(
            username="other_owner", password="Other-pass-2026"
        )
        Roastery.objects.create(
            owner=other_owner,
            name="رستری سپیده",
            slug="sepideh-roastery",
            city="اصفهان",
            status=Roastery.Status.ACTIVE,
        )

        by_name = self.list_roasteries(search="سپیده")
        by_city = self.list_roasteries(search="اصفهان")

        self.assertEqual(
            [item["slug"] for item in by_name.data["results"]], ["sepideh-roastery"]
        )
        self.assertEqual(
            [item["slug"] for item in by_city.data["results"]], ["sepideh-roastery"]
        )

    def test_buyer_reads_roastery_page_with_phone_numbers(self):
        response = self.read_roastery("sample-roastery")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["slug"], "sample-roastery")
        self.assertEqual(response.data["landline_phone"], "02188776655")
        self.assertEqual(response.data["mobile_phone"], "09121234567")
        self.assertEqual(
            response.data["instagram_url"],
            "https://instagram.com/sample.roastery",
        )
        self.assertEqual(
            response.data["website_url"], "https://sample-roastery.ir"
        )
        self.assertEqual(response.data["product_count"], 1)

    def test_roastery_page_is_read_by_persian_slug(self):
        owner = User.objects.create_user(
            username="persian_owner", password="Owner-pass-2026"
        )
        Roastery.objects.create(
            owner=owner,
            name="رستری پارسی",
            slug="رستری-پارسی",
            status=Roastery.Status.ACTIVE,
        )

        response = self.read_roastery("رستری-پارسی")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "رستری پارسی")

    def test_roastery_page_is_hidden_for_unapproved_and_unknown_slugs(self):
        self.roastery.status = Roastery.Status.SUSPENDED
        self.roastery.save(update_fields=["status"])

        suspended = self.read_roastery("sample-roastery")
        unknown = self.read_roastery("missing-roastery")

        self.assertEqual(suspended.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(unknown.status_code, status.HTTP_404_NOT_FOUND)


class PublicShippingMethodTests(RoasteryApiTestCase):
    def setUp(self):
        super().setUp()
        self.courier = RoasteryShippingMethod.objects.create(
            roastery=self.roastery,
            name="پیک شهری",
            method_type=RoasteryShippingMethod.MethodType.COURIER,
            shipping_cost="45000.00",
            estimated_delivery="همان روز",
        )
        self.post = RoasteryShippingMethod.objects.create(
            roastery=self.roastery,
            name="ارسال با پست",
            method_type=RoasteryShippingMethod.MethodType.POST,
            description="پست پیشتاز",
            shipping_cost="30000.00",
        )
        RoasteryShippingMethod.objects.create(
            roastery=self.roastery, name="روش غیرفعال", is_active=False
        )

    def list_methods(self, **params):
        return self.client.get(
            reverse("market-roastery-shipping-method-list"), params
        )

    def test_anonymous_buyer_sees_active_methods_with_their_type(self):
        response = self.list_methods(roastery_slug="sample-roastery")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        methods = {item["name"]: item for item in response.data["results"]}
        self.assertEqual(set(methods), {"پیک شهری", "ارسال با پست"})
        self.assertEqual(
            methods["پیک شهری"],
            {
                "id": self.courier.id,
                "name": "پیک شهری",
                "method_type": "courier",
                "description": "",
                "shipping_cost": "45000.00",
                "estimated_delivery": "همان روز",
            },
        )
        self.assertEqual(methods["ارسال با پست"]["method_type"], "post")
        self.assertEqual(methods["ارسال با پست"]["description"], "پست پیشتاز")

    def test_methods_are_listed_by_roastery_id(self):
        response = self.list_methods(roastery=self.roastery.id)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in response.data["results"]},
            {self.courier.id, self.post.id},
        )

    def test_methods_of_other_roasteries_are_hidden(self):
        other_owner = User.objects.create_user(
            username="other_owner", password="Other-pass-2026"
        )
        other = Roastery.objects.create(
            owner=other_owner,
            name="رستری دیگر",
            slug="other-roastery",
            status=Roastery.Status.ACTIVE,
        )
        RoasteryShippingMethod.objects.create(roastery=other, name="پست رستری دیگر")

        response = self.list_methods(roastery_slug="sample-roastery")

        self.assertEqual(response.data["count"], 2)

    def test_methods_of_unapproved_roasteries_are_hidden(self):
        self.roastery.status = Roastery.Status.SUSPENDED
        self.roastery.save(update_fields=["status"])

        response = self.list_methods(roastery_slug="sample-roastery")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)

    def test_missing_or_non_numeric_roastery_filter_is_rejected(self):
        missing = self.list_methods()
        non_numeric = self.list_methods(roastery="abc")

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("roastery", missing.data)
        self.assertEqual(non_numeric.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("roastery", non_numeric.data)


class PartnershipRequestSubmissionTests(RoasteryApiTestCase):
    url = reverse("roastery-partnership-request-create")
    me_url = reverse("roastery-partnership-request-me")
    payload = {
        "roastery_name": "رستری کوهستان",
        "manager_full_name": "سارا محمدی",
        "phone": "09121234567",
        "city": "تهران",
    }

    def setUp(self):
        super().setUp()
        cache.clear()
        self.applicant = User.objects.create_user(
            username="applicant_user",
            password="Applicant-pass-26",
            phone="09121234567",
        )
        self.authenticate(self.applicant)

    def submit(self, **overrides):
        return self.client.post(self.url, {**self.payload, **overrides}, format="json")

    def test_anonymous_applicant_is_rejected(self):
        self.authenticate(None)

        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(RoasteryPartnershipRequest.objects.exists())

    def test_registered_user_submits_request(self):
        self.assertEqual(self.applicant.role, User.Role.USER)

        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        partnership_request = RoasteryPartnershipRequest.objects.get()
        self.assertEqual(response.data["request_id"], partnership_request.id)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(partnership_request.applicant, self.applicant)
        self.assertEqual(
            partnership_request.status, RoasteryPartnershipRequest.Status.PENDING
        )
        self.assertIsNone(partnership_request.roastery)
        self.assertIsNone(partnership_request.reviewed_by)

    def test_submission_does_not_create_a_roastery(self):
        self.submit()

        self.assertFalse(Roastery.objects.filter(name="رستری کوهستان").exists())

    def test_phone_is_normalized(self):
        response = self.submit(phone="+98 ۹۱۲ ۱۲۳ ۴۵۶۷")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            RoasteryPartnershipRequest.objects.get().phone, "09121234567"
        )

    def test_phone_different_from_account_still_links_the_applicant(self):
        response = self.submit(phone="09351234567")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(
            RoasteryPartnershipRequest.objects.get().applicant, self.applicant
        )

    def test_invalid_phone_is_rejected(self):
        response = self.submit(phone="12345")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)
        self.assertFalse(RoasteryPartnershipRequest.objects.exists())

    def test_incomplete_fields_are_rejected(self):
        for field, value in [
            ("roastery_name", " "),
            ("manager_full_name", "س"),
            ("city", " "),
        ]:
            with self.subTest(field=field):
                response = self.submit(**{field: value})

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assertFalse(RoasteryPartnershipRequest.objects.exists())

    def test_duplicate_pending_request_is_rejected(self):
        first = self.submit()
        second = self.submit()

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RoasteryPartnershipRequest.objects.count(), 1)

    def test_rejected_request_allows_a_new_submission(self):
        RoasteryPartnershipRequest.objects.create(
            roastery_name="رستری قدیمی",
            manager_full_name="سارا محمدی",
            phone="09121234567",
            city="تهران",
            applicant=self.applicant,
            status=RoasteryPartnershipRequest.Status.REJECTED,
            reviewed_by=self.outsider,
            reviewed_at=timezone.now(),
        )

        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(RoasteryPartnershipRequest.objects.count(), 2)

    def test_me_returns_only_the_callers_latest_request(self):
        other = User.objects.create_user(
            username="other_applicant",
            password="Other-pass-2026",
            phone="09350000000",
        )
        RoasteryPartnershipRequest.objects.create(
            roastery_name="رستری دیگر",
            manager_full_name="علی رضایی",
            phone="09350000000",
            city="اصفهان",
            applicant=other,
        )
        RoasteryPartnershipRequest.objects.create(
            roastery_name="رستری قبلی",
            manager_full_name="سارا محمدی",
            phone="09121234567",
            city="تهران",
            applicant=self.applicant,
            status=RoasteryPartnershipRequest.Status.REJECTED,
            reviewed_by=self.outsider,
            reviewed_at=timezone.now() - timedelta(days=1),
        )
        latest = self.submit()
        latest_request = RoasteryPartnershipRequest.objects.get(
            pk=latest.data["request_id"]
        )

        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["has_request"])
        self.assertEqual(response.data["request"]["id"], latest_request.id)
        self.assertEqual(response.data["request"]["applicant"], "applicant_user")
        self.assertNotEqual(response.data["request"]["roastery_name"], "رستری دیگر")

    def test_me_without_a_request_returns_null(self):
        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["has_request"])
        self.assertIsNone(response.data["request"])

    def test_me_requires_authentication(self):
        self.authenticate(None)

        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_listing_requests_is_not_routed(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class PartnershipRequestAdminTests(RoasteryApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin_user = User.objects.create_user(
            username="platform_admin", password="Admin-pass-2026", is_staff=True
        )
        self.applicant = User.objects.create_user(
            username="applicant",
            password="Applicant-pass-26",
            phone="09121234567",
        )
        self.partnership_request = RoasteryPartnershipRequest.objects.create(
            roastery_name="رستری کوهستان",
            manager_full_name="سارا محمدی",
            phone="09121234567",
            city="تهران",
        )

    def list_requests(self, **params):
        return self.client.get(reverse("admin-partnership-request-list"), params)

    def approve(self, **payload):
        return self.client.post(
            reverse(
                "admin-partnership-request-approve",
                args=[self.partnership_request.id],
            ),
            payload,
            format="json",
        )

    def reject(self, **payload):
        return self.client.post(
            reverse(
                "admin-partnership-request-reject",
                args=[self.partnership_request.id],
            ),
            payload,
            format="json",
        )

    def assert_still_pending(self):
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, RoasteryPartnershipRequest.Status.PENDING
        )
        self.assertFalse(Roastery.objects.filter(name="رستری کوهستان").exists())

    def test_anonymous_and_non_staff_users_are_rejected(self):
        anonymous = self.list_requests()
        self.authenticate(self.outsider)
        forbidden = self.list_requests()

        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_lists_requests_with_status_filter_and_search(self):
        rejected = RoasteryPartnershipRequest.objects.create(
            roastery_name="رستری دشت",
            manager_full_name="علی رضایی",
            phone="09351234567",
            city="اصفهان",
            status=RoasteryPartnershipRequest.Status.REJECTED,
            reviewed_by=self.admin_user,
            reviewed_at=timezone.now(),
        )
        self.authenticate(self.admin_user)

        pending = self.list_requests(status="pending")
        searched = self.list_requests(search="رضایی")

        self.assertEqual(pending.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in pending.data["results"]],
            [self.partnership_request.id],
        )
        self.assertEqual(
            [item["id"] for item in searched.data["results"]], [rejected.id]
        )

    def test_staff_reads_request_detail(self):
        self.authenticate(self.admin_user)

        response = self.client.get(
            reverse(
                "admin-partnership-request-detail",
                args=[self.partnership_request.id],
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["roastery_name"], "رستری کوهستان")
        self.assertEqual(response.data["status"], "pending")
        self.assertIsNone(response.data["reviewed_by"])

    def test_approval_creates_active_roastery_with_owner_membership(self):
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        roastery = self.partnership_request.roastery
        self.assertEqual(
            self.partnership_request.status, RoasteryPartnershipRequest.Status.APPROVED
        )
        self.assertEqual(self.partnership_request.reviewed_by, self.admin_user)
        self.assertIsNotNone(self.partnership_request.reviewed_at)
        self.assertEqual(self.partnership_request.decision_reason, "")
        self.assertEqual(roastery.owner, self.applicant)
        self.assertEqual(roastery.name, "رستری کوهستان")
        self.assertEqual(roastery.city, "تهران")
        self.assertEqual(roastery.mobile_phone, "09121234567")
        self.assertEqual(roastery.status, Roastery.Status.ACTIVE)
        self.assertEqual(roastery.slug, "رستری-کوهستان")
        membership = RoasteryEmployee.objects.get(user=self.applicant)
        self.assertEqual(membership.roastery, roastery)
        self.assertEqual(membership.role, RoasteryEmployee.Role.ADMIN)
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["roastery"], roastery.id)
        self.assertEqual(response.data["reviewed_by"], "platform_admin")

    def test_approval_requires_registered_user_with_request_phone(self):
        self.authenticate(self.admin_user)
        User.objects.filter(pk=self.applicant.pk).update(phone="")

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)
        self.assert_still_pending()

    def test_approval_uses_the_linked_applicant_even_if_request_phone_differs(self):
        self.partnership_request.applicant = self.applicant
        self.partnership_request.phone = "09351234567"
        self.partnership_request.save(update_fields=["applicant", "phone", "updated_at"])
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.partnership_request.refresh_from_db()
        roastery = self.partnership_request.roastery
        self.assertEqual(roastery.owner, self.applicant)
        self.assertEqual(roastery.mobile_phone, "09351234567")

    def test_inactive_applicant_cannot_be_approved(self):
        self.partnership_request.applicant = self.applicant
        self.partnership_request.save(update_fields=["applicant", "updated_at"])
        User.objects.filter(pk=self.applicant.pk).update(is_active=False)
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("applicant", response.data)
        self.assert_still_pending()

    def test_approval_accepts_user_who_already_owns_a_roastery(self):
        User.objects.filter(pk=self.applicant.pk).update(phone="")
        self.owner.phone = "09121234567"
        self.owner.save(update_fields=["phone"])
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        roastery = self.partnership_request.roastery
        self.assertEqual(roastery.owner, self.owner)
        self.assertTrue(
            RoasteryEmployee.objects.filter(
                roastery=roastery, user=self.owner, role=RoasteryEmployee.Role.ADMIN
            ).exists()
        )
        # The first roastery and its membership stay intact.
        self.roastery.refresh_from_db()
        self.assertEqual(self.roastery.owner, self.owner)
        self.assertTrue(
            RoasteryEmployee.objects.filter(
                roastery=self.roastery, user=self.owner
            ).exists()
        )

    def test_approval_accepts_user_who_is_employee_of_another_roastery(self):
        User.objects.filter(pk=self.applicant.pk).update(phone="")
        self.staff.phone = "09121234567"
        self.staff.save(update_fields=["phone"])
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        roastery = self.partnership_request.roastery
        self.assertEqual(roastery.owner, self.staff)
        self.assertTrue(
            RoasteryEmployee.objects.filter(
                roastery=roastery, user=self.staff, role=RoasteryEmployee.Role.ADMIN
            ).exists()
        )
        # The employee membership in the first roastery is unchanged.
        self.assertTrue(
            RoasteryEmployee.objects.filter(
                roastery=self.roastery, user=self.staff
            ).exists()
        )

    def test_request_cannot_be_decided_twice(self):
        self.authenticate(self.admin_user)
        self.reject()

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, RoasteryPartnershipRequest.Status.REJECTED
        )
        self.assertFalse(Roastery.objects.filter(name="رستری کوهستان").exists())

    def test_rejection_keeps_request_without_roastery(self):
        self.authenticate(self.admin_user)

        response = self.reject()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, RoasteryPartnershipRequest.Status.REJECTED
        )
        self.assertIsNone(self.partnership_request.roastery)
        self.assertEqual(self.partnership_request.reviewed_by, self.admin_user)
        self.assertEqual(self.partnership_request.decision_reason, "")
        self.assertFalse(Roastery.objects.filter(name="رستری کوهستان").exists())

    def test_approval_generates_a_unique_slug(self):
        other_owner = User.objects.create_user(
            username="other_owner", password="Other-pass-2026"
        )
        Roastery.objects.create(
            owner=other_owner, name="رستری کوهستان", slug="رستری-کوهستان"
        )
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.roastery.slug, "رستری-کوهستان-2"
        )

    def test_approved_roastery_cannot_be_deleted(self):
        self.authenticate(self.admin_user)
        self.approve()
        self.partnership_request.refresh_from_db()

        with self.assertRaises(ProtectedError):
            self.partnership_request.roastery.delete()

    def test_database_rejects_decision_without_reviewer(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryPartnershipRequest.objects.filter(
                pk=self.partnership_request.pk
            ).update(status=RoasteryPartnershipRequest.Status.REJECTED)


class RoasteryCommerceTestCase(APITestCase):
    """Shared fixtures for the buyer cart and purchase order tests."""

    delivery = {
        "recipient_name": "سارا محمدی",
        "recipient_phone": "09121234567",
        "province": "تهران",
        "city": "تهران",
        "postal_code": "1234567890",
        "delivery_address": "خیابان ولیعصر، پلاک ۱۰",
        "notes": "در ساعات اداری",
        "payment_method": "cash-on-delivery",
    }

    def setUp(self):
        self.owner = User.objects.create_user(username="roastery_owner")
        self.staff = User.objects.create_user(username="roastery_staff")
        self.buyer = User.objects.create_user(username="buyer")
        self.other_buyer = User.objects.create_user(username="other_buyer")
        self.roastery = Roastery.objects.create(
            owner=self.owner,
            name="رستری نمونه",
            slug="sample-roastery",
            status=Roastery.Status.ACTIVE,
        )
        ensure_owner_membership(self.roastery)
        RoasteryEmployee.objects.create(roastery=self.roastery, user=self.staff)
        self.product = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بلند خانه",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        self.variant = RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=250,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("640000.00"),
            stock_quantity=10,
        )
        self.shipping_method = RoasteryShippingMethod.objects.create(
            roastery=self.roastery,
            name="پیک شهری",
            method_type=RoasteryShippingMethod.MethodType.COURIER,
            shipping_cost=Decimal("45000.00"),
        )
        self.cart = add_to_cart(user=self.buyer, roastery_product_variant=self.variant, quantity=2)
        self.client.force_authenticate(self.buyer)

    def create_other_roastery(self):
        owner = User.objects.create_user(username="other_owner")
        roastery = Roastery.objects.create(
            owner=owner,
            name="رستری دوم",
            slug="other-roastery",
            status=Roastery.Status.ACTIVE,
        )
        ensure_owner_membership(roastery)
        product = RoasteryProduct.objects.create(
            roastery=roastery,
            name="اتیوپی",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        variant = RoasteryProductVariant.objects.create(
            roastery_product=product,
            quantity=500,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("900000.00"),
            stock_quantity=5,
        )
        method = RoasteryShippingMethod.objects.create(
            roastery=roastery,
            name="پست پیشتاز",
            method_type=RoasteryShippingMethod.MethodType.POST,
            shipping_cost=Decimal("30000.00"),
        )
        return roastery, variant, method

    def checkout(self, remove=(), **overrides):
        payload = {
            "cart": self.cart.id,
            "shipping_method": self.shipping_method.id,
            **self.delivery,
            **overrides,
        }
        for field in remove:
            payload.pop(field)
        return self.client.post(reverse("market-order-list"), payload, format="json")


class CartTests(RoasteryCommerceTestCase):
    def add_item(self, variant=None, quantity=1):
        return self.client.post(
            reverse("market-cart-item-add"),
            {
                "roastery_product_variant": (variant or self.variant).id,
                "quantity": quantity,
            },
            format="json",
        )

    def test_first_item_creates_the_buyers_active_cart(self):
        self.client.force_authenticate(self.other_buyer)

        response = self.add_item()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        customer = Customer.objects.get(user=self.other_buyer)
        cart = RoasteryCart.objects.get(customer=customer)
        self.assertEqual(response.data["id"], cart.id)
        self.assertEqual(response.data["roastery"]["id"], self.roastery.id)
        self.assertEqual(response.data["status"], RoasteryCart.Status.ACTIVE)
        self.assertEqual(cart.created_by_user, self.other_buyer)
        item = response.data["items"][0]
        self.assertEqual(item["quantity"], 1)
        self.assertEqual(item["unit_price"], "640000.00")
        self.assertEqual(item["line_total"], "640000.00")
        self.assertEqual(item["variant"]["product_name"], "بلند خانه")
        self.assertEqual(item["variant"]["package_size"], "250 گرم")
        self.assertEqual(response.data["subtotal"], "640000.00")

    def test_items_of_two_roasteries_go_to_separate_carts(self):
        _, other_variant, _ = self.create_other_roastery()

        response = self.add_item(variant=other_variant)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(RoasteryCart.objects.filter(customer=self.cart.customer).count(), 2)
        listing = self.client.get(reverse("market-cart-list"))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 2)

    def test_adding_the_same_variant_twice_increases_quantity(self):
        response = self.add_item(quantity=3)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(self.cart.items.count(), 1)
        self.assertEqual(self.cart.items.get().quantity, 5)
        self.assertEqual(response.data["subtotal"], "3200000.00")

    def test_quantity_beyond_stock_is_rejected(self):
        response = self.add_item(quantity=9)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("quantity", response.data)
        self.assertEqual(self.cart.items.get().quantity, 2)

    def test_add_to_cart_uses_fresh_stock_and_rolls_back_on_rejection(self):
        stale_variant = RoasteryProductVariant.objects.get(pk=self.variant.pk)
        RoasteryProductVariant.objects.filter(pk=stale_variant.pk).update(
            stock_quantity=1
        )

        with self.assertRaises(ValidationError):
            add_to_cart(
                user=self.other_buyer,
                roastery_product_variant=stale_variant,
                quantity=5,
            )

        self.assertFalse(
            RoasteryCart.objects.filter(customer__user=self.other_buyer).exists()
        )
        self.assertFalse(
            RoasteryCartItem.objects.filter(
                roastery_product_variant=stale_variant,
                cart__customer__user=self.other_buyer,
            ).exists()
        )

    def test_set_cart_item_quantity_uses_fresh_stock(self):
        item = self.cart.items.get()
        stale_variant = item.roastery_product_variant
        RoasteryProductVariant.objects.filter(pk=stale_variant.pk).update(
            stock_quantity=1
        )

        with self.assertRaises(ValidationError):
            set_cart_item_quantity(item=item, quantity=5)

        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)

    def test_non_positive_quantity_is_rejected(self):
        response = self.add_item(quantity=0)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("quantity", response.data)

    def test_variants_that_cannot_be_ordered_are_rejected(self):
        inactive = RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=500,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("900000.00"),
            stock_quantity=5,
            is_active=False,
        )
        draft = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="پیش‌نویس",
            publication_status=RoasteryProduct.PublicationStatus.DRAFT,
        )
        draft_variant = RoasteryProductVariant.objects.create(
            roastery_product=draft,
            quantity=250,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("500000.00"),
            stock_quantity=5,
        )
        self.roastery.status = Roastery.Status.PENDING
        self.roastery.save(update_fields=["status"])

        for variant in (inactive, draft_variant, self.variant):
            with self.subTest(variant=variant.id):
                response = self.add_item(variant=variant)

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("roastery_product_variant", response.data)
        self.assertEqual(RoasteryCartItem.objects.count(), 1)

    def test_buyer_lists_only_own_active_carts(self):
        self.client.force_authenticate(self.other_buyer)
        other_cart = add_to_cart(user=self.other_buyer, roastery_product_variant=self.variant, quantity=1)
        self.client.force_authenticate(self.buyer)

        listing = self.client.get(reverse("market-cart-list"))

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in listing.data["results"]], [self.cart.id]
        )
        self.assertNotIn(other_cart.id, [item["id"] for item in listing.data["results"]])

    def test_anonymous_buyer_is_rejected(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(reverse("market-cart-list"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_buyer_updates_and_removes_item(self):
        item = self.cart.items.get()
        url = reverse("market-cart-item-detail", args=[item.id])

        updated = self.client.patch(url, {"quantity": 3}, format="json")
        removed = self.client.delete(url)

        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["items"][0]["quantity"], 3)
        self.assertEqual(updated.data["subtotal"], "1920000.00")
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.cart.items.count(), 0)

    def test_quantity_update_beyond_stock_is_rejected(self):
        item = self.cart.items.get()

        response = self.client.patch(
            reverse("market-cart-item-detail", args=[item.id]),
            {"quantity": 11},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("quantity", response.data)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)

    def test_buyer_cannot_touch_another_buyers_cart_item(self):
        item = self.cart.items.get()
        url = reverse("market-cart-item-detail", args=[item.id])
        self.client.force_authenticate(self.other_buyer)

        updated = self.client.patch(url, {"quantity": 1}, format="json")
        removed = self.client.delete(url)

        self.assertEqual(updated.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(removed.status_code, status.HTTP_404_NOT_FOUND)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)


class CheckoutTests(RoasteryCommerceTestCase):
    def assert_no_order(self):
        self.assertFalse(RoasteryPurchaseOrder.objects.exists())
        self.cart.refresh_from_db()
        self.assertEqual(self.cart.status, RoasteryCart.Status.ACTIVE)

    def test_checkout_creates_order_snapshots_and_deducts_stock(self):
        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(response.data["id"], order.id)
        self.assertEqual(order.order_number, f"RN-{order.pk:06d}")
        self.assertEqual(response.data["order_number"], order.order_number)
        self.assertEqual(order.roastery, self.roastery)
        self.assertEqual(order.customer, self.cart.customer)
        self.assertEqual(order.created_by_user, self.buyer)
        self.assertEqual(order.order_status, RoasteryPurchaseOrder.Status.REGISTERED)
        self.assertEqual(order.payment_method, "cash-on-delivery")
        self.assertEqual(order.payment_status, "unpaid")
        self.assertEqual(order.recipient_name, "سارا محمدی")
        self.assertEqual(order.recipient_phone, "09121234567")
        self.assertEqual(order.province, "تهران")
        self.assertEqual(order.city, "تهران")
        self.assertEqual(order.postal_code, "1234567890")
        self.assertEqual(order.delivery_address, "خیابان ولیعصر، پلاک ۱۰")
        self.assertEqual(order.notes, "در ساعات اداری")
        self.assertEqual(order.shipping_method, self.shipping_method)
        self.assertEqual(order.shipping_method_name, "پیک شهری")
        self.assertEqual(order.shipping_method_type, "courier")
        self.assertEqual(response.data["shipping_method_type"], "courier")
        self.assertEqual(order.shipping_cost, Decimal("45000.00"))
        self.assertEqual(order.subtotal, Decimal("1280000.00"))
        self.assertEqual(order.total_price, Decimal("1325000.00"))
        self.assertIsNotNone(order.inventory_deducted_at)
        self.assertIsNone(order.inventory_returned_at)

        line = order.items.get()
        self.assertEqual(line.roastery_product_variant, self.variant)
        self.assertEqual(line.product_name, "بلند خانه")
        self.assertEqual(line.package_size, "250 گرم")
        self.assertEqual(line.unit_price, Decimal("640000.00"))
        self.assertEqual(line.quantity, 2)
        self.assertEqual(line.total_price, Decimal("1280000.00"))

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 8)
        self.cart.refresh_from_db()
        self.assertEqual(self.cart.status, RoasteryCart.Status.CONVERTED)

    def test_order_snapshot_uses_the_display_unit(self):
        product = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بلند یک کیلویی",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        variant = RoasteryProductVariant.objects.create(
            roastery_product=product,
            quantity=1,
            unit=RoasteryProductVariant.Unit.KILOGRAM,
            price=Decimal("2400000.00"),
            stock_quantity=5,
        )
        add_to_cart(user=self.buyer, roastery_product_variant=variant, quantity=1)

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        line = order.items.get(roastery_product_variant=variant)
        self.assertEqual(line.package_size, "1 کیلوگرم")

    def test_checkout_uses_the_current_price_and_shipping_cost(self):
        self.variant.price = Decimal("700000.00")
        self.variant.save(update_fields=["price"])
        self.shipping_method.name = "پیک ویژه"
        self.shipping_method.shipping_cost = Decimal("60000.00")
        self.shipping_method.save(update_fields=["name", "shipping_cost"])

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(order.subtotal, Decimal("1400000.00"))
        self.assertEqual(order.total_price, Decimal("1460000.00"))
        self.assertEqual(order.shipping_method_name, "پیک ویژه")
        self.assertEqual(order.shipping_cost, Decimal("60000.00"))
        self.assertEqual(order.items.get().unit_price, Decimal("700000.00"))

    def test_order_keeps_its_shipping_type_when_the_method_changes(self):
        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(order.shipping_method_type, "courier")

        self.shipping_method.method_type = RoasteryShippingMethod.MethodType.POST
        self.shipping_method.save(update_fields=["method_type"])

        order.refresh_from_db()
        self.assertEqual(order.shipping_method_type, "courier")

    def test_checkout_rejects_stock_that_dropped_below_the_cart(self):
        self.variant.stock_quantity = 1
        self.variant.save(update_fields=["stock_quantity"])

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 1)
        self.assert_no_order()

    def test_checkout_rejects_a_product_that_left_publication(self):
        self.product.publication_status = RoasteryProduct.PublicationStatus.DRAFT
        self.product.save(update_fields=["publication_status"])

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)
        self.assert_no_order()

    def test_checkout_rejects_a_variant_that_became_inactive(self):
        self.variant.is_active = False
        self.variant.save(update_fields=["is_active"])

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)
        self.assert_no_order()

    def test_checkout_rejects_foreign_or_inactive_shipping_methods(self):
        _, _, other_method = self.create_other_roastery()
        self.shipping_method.is_active = False
        self.shipping_method.save(update_fields=["is_active"])

        for method in (other_method, self.shipping_method):
            with self.subTest(method=method.id):
                response = self.checkout(shipping_method=method.id)

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("shipping_method", response.data)
        self.assert_no_order()

    def test_checkout_rejects_an_empty_cart(self):
        self.cart.items.all().delete()

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assert_no_order()

    def test_checkout_rejects_another_buyers_cart(self):
        other_cart = add_to_cart(user=self.other_buyer, roastery_product_variant=self.variant, quantity=1)

        response = self.checkout(cart=other_cart.id)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cart", response.data)
        other_cart.refresh_from_db()
        self.assertEqual(other_cart.status, RoasteryCart.Status.ACTIVE)
        self.assert_no_order()

    def test_checkout_requires_delivery_fields(self):
        for field in (
            "recipient_name",
            "recipient_phone",
            "province",
            "city",
            "delivery_address",
        ):
            with self.subTest(field=field):
                response = self.checkout(remove=[field])

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assert_no_order()

    def test_checkout_normalizes_phone_and_postal_code(self):
        response = self.checkout(
            recipient_phone="+98 ۹۱۲ ۱۲۳ ۴۵۶۷", postal_code="۱۲۳۴۵ ۶۷۸۹۰"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(order.recipient_phone, "09121234567")
        self.assertEqual(order.postal_code, "1234567890")

    def test_postal_code_must_be_ten_digits(self):
        response = self.checkout(postal_code="123")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("postal_code", response.data)
        self.assert_no_order()

    def test_payment_method_defaults_to_cash_on_delivery(self):
        response = self.checkout(remove=["payment_method"])

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(order.payment_method, "cash-on-delivery")
        self.assertEqual(order.payment_status, "unpaid")

    def test_unknown_payment_method_is_rejected(self):
        response = self.checkout(payment_method="cheque")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment_method", response.data)
        self.assert_no_order()

    def test_online_payment_method_is_accepted_without_a_gateway(self):
        response = self.checkout(payment_method="online")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(order.payment_method, "online")
        self.assertEqual(order.payment_status, "unpaid")

    def test_pickup_checkout_does_not_require_an_address_and_costs_nothing(self):
        pickup = RoasteryShippingMethod.objects.create(
            roastery=self.roastery,
            name="تحویل حضوری",
            method_type=RoasteryShippingMethod.MethodType.PICKUP,
            shipping_cost=Decimal("0.00"),
        )

        response = self.checkout(
            remove=["province", "city", "postal_code", "delivery_address"],
            shipping_method=pickup.id,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        self.assertEqual(order.shipping_method_type, "pickup")
        self.assertEqual(order.shipping_cost, Decimal("0.00"))
        self.assertEqual(order.total_price, order.subtotal)
        self.assertEqual(order.province, "")
        self.assertEqual(order.delivery_address, "")

    def test_a_cart_can_only_be_checked_out_once(self):
        self.checkout()

        response = self.checkout()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cart", response.data)
        self.assertEqual(RoasteryPurchaseOrder.objects.count(), 1)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 8)

    def test_converted_cart_items_can_no_longer_be_changed(self):
        self.checkout()
        item_id = self.cart.items.get().id
        url = reverse("market-cart-item-detail", args=[item_id])

        updated = self.client.patch(url, {"quantity": 1}, format="json")
        removed = self.client.delete(url)

        self.assertEqual(updated.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(removed.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.cart.items.count(), 1)


class WishlistTests(RoasteryCommerceTestCase):
    def add_wishlist(self, product=None):
        return self.client.post(
            reverse("market-wishlist-list"),
            {"roastery_product": (product or self.product).id},
            format="json",
        )

    def test_anonymous_request_is_rejected(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(reverse("market-wishlist-list"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_buyer_can_save_list_and_remove_a_product(self):
        response = self.add_wishlist()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["product"]
        self.assertEqual(data["id"], self.product.id)
        self.assertEqual(data["name"], "بلند خانه")
        self.assertEqual(data["roastery"]["slug"], "sample-roastery")
        self.assertEqual(data["variant"]["id"], self.variant.id)
        self.assertEqual(data["variant"]["package_size"], "250 گرم")
        self.assertEqual(data["variant"]["weight_grams"], 250)
        self.assertEqual(Decimal(data["variant"]["price"]), Decimal("640000.00"))

        listing = self.client.get(reverse("market-wishlist-list"))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 1)

        deleted = self.client.delete(
            reverse("market-wishlist-product-detail", kwargs={"product_id": self.product.id})
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            self.client.get(reverse("market-wishlist-list")).data["count"], 0
        )

    def test_saving_the_same_product_twice_does_not_duplicate_it(self):
        first = self.add_wishlist()
        second = self.add_wishlist()

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get(reverse("market-wishlist-list")).data["count"], 1
        )

    def test_wishlist_is_private_to_each_buyer(self):
        self.add_wishlist()
        self.client.force_authenticate(self.other_buyer)

        listing = self.client.get(reverse("market-wishlist-list"))

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 0)

    def test_unpublished_product_or_inactive_variant_is_rejected(self):
        draft = RoasteryProduct.objects.create(roastery=self.roastery, name="پیش‌نویس")
        self.assertEqual(self.add_wishlist(draft).status_code, status.HTTP_400_BAD_REQUEST)

        empty = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="بدون بسته فعال",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        RoasteryProductVariant.objects.create(
            roastery_product=empty,
            quantity=250,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("500000.00"),
            stock_quantity=2,
            is_active=False,
        )
        self.assertEqual(self.add_wishlist(empty).status_code, status.HTTP_400_BAD_REQUEST)


class CustomerOrderTests(RoasteryCommerceTestCase):
    def setUp(self):
        super().setUp()
        self.order = RoasteryPurchaseOrder.objects.get(pk=self.checkout().data["id"])
        self.cancel_url = reverse("market-order-cancel", args=[self.order.id])

    def test_buyer_lists_and_reads_only_own_orders(self):
        other_cart = add_to_cart(user=self.other_buyer, roastery_product_variant=self.variant, quantity=1)
        self.client.force_authenticate(self.other_buyer)
        other_order_id = self.checkout(cart=other_cart.id).data["id"]
        self.client.force_authenticate(self.buyer)

        listing = self.client.get(reverse("market-order-list"))
        detail = self.client.get(reverse("market-order-detail", args=[other_order_id]))

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in listing.data["results"]], [self.order.id]
        )
        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_buyer_reads_order_with_its_items(self):
        response = self.client.get(reverse("market-order-detail", args=[self.order.id]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["order_number"], self.order.order_number)
        self.assertEqual(response.data["roastery"]["slug"], "sample-roastery")
        self.assertEqual(response.data["total_price"], "1325000.00")
        self.assertEqual(response.data["items"][0]["product_name"], "بلند خانه")
        self.assertEqual(response.data["items"][0]["package_size"], "250 گرم")

    def test_buyer_cancels_a_registered_order_and_stock_returns(self):
        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["order_status"], RoasteryPurchaseOrder.Status.CANCELLED)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.CANCELLED
        )
        self.assertIsNotNone(self.order.inventory_returned_at)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)

    def test_buyer_cannot_cancel_after_preparation_starts(self):
        advance_order_status(
            order=self.order, new_status=RoasteryPurchaseOrder.Status.PROCESSING
        )

        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.PROCESSING
        )
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 8)

    def test_cancelled_order_returns_stock_only_once(self):
        self.client.post(self.cancel_url)

        response = self.client.post(self.cancel_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)

    def test_anonymous_buyer_is_rejected(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(reverse("market-order-list"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class RoasteryOrderTests(RoasteryCommerceTestCase):
    def setUp(self):
        super().setUp()
        self.order = RoasteryPurchaseOrder.objects.get(pk=self.checkout().data["id"])

    def change_status(self, new_status):
        return self.client.post(
            reverse("roastery-order-status", args=[self.order.id]),
            {"status": new_status},
            format="json",
        )

    def test_user_without_membership_is_rejected(self):
        self.client.force_authenticate(self.other_buyer)

        response = self.client.get(reverse("roastery-order-list"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_roastery_lists_only_its_own_orders(self):
        _, other_variant, other_method = self.create_other_roastery()
        other_cart = add_to_cart(user=self.buyer, roastery_product_variant=other_variant, quantity=1)
        other_order_id = self.checkout(
            cart=other_cart.id, shipping_method=other_method.id
        ).data["id"]
        self.client.force_authenticate(self.owner)

        listing = self.client.get(reverse("roastery-order-list"))
        foreign = self.client.get(reverse("roastery-order-detail", args=[other_order_id]))

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in listing.data["results"]], [self.order.id]
        )
        self.assertEqual(foreign.status_code, status.HTTP_404_NOT_FOUND)

    def test_roastery_filters_orders_by_status_and_search(self):
        advance_order_status(
            order=self.order, new_status=RoasteryPurchaseOrder.Status.PROCESSING
        )
        self.client.force_authenticate(self.owner)

        processing = self.client.get(reverse("roastery-order-list"), {"status": "processing"})
        registered = self.client.get(reverse("roastery-order-list"), {"status": "registered"})
        by_recipient = self.client.get(reverse("roastery-order-list"), {"search": "محمدی"})
        by_number = self.client.get(
            reverse("roastery-order-list"), {"search": self.order.order_number}
        )

        self.assertEqual(
            [item["id"] for item in processing.data["results"]], [self.order.id]
        )
        self.assertEqual(registered.data["results"], [])
        self.assertEqual(
            [item["id"] for item in by_recipient.data["results"]], [self.order.id]
        )
        self.assertEqual(
            [item["id"] for item in by_number.data["results"]], [self.order.id]
        )

    def test_owner_advances_order_to_delivery(self):
        self.client.force_authenticate(self.owner)

        for new_status in ("processing", "shipped", "delivered"):
            with self.subTest(status=new_status):
                response = self.change_status(new_status)

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["order_status"], new_status)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.DELIVERED
        )

    def test_delivered_order_has_no_further_transition(self):
        self.client.force_authenticate(self.owner)
        for new_status in ("processing", "shipped", "delivered"):
            self.change_status(new_status)

        response = self.change_status("cancelled")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.DELIVERED
        )

    def test_invalid_transition_is_rejected(self):
        self.client.force_authenticate(self.owner)

        response = self.change_status("shipped")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.REGISTERED
        )

    def test_unknown_status_is_rejected(self):
        self.client.force_authenticate(self.owner)

        response = self.change_status("returned")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_owner_records_payment_status_and_others_cannot(self):
        url = reverse("roastery-order-payment", args=[self.order.id])
        self.client.force_authenticate(self.staff)

        denied = self.client.post(url, {"payment_status": "paid"}, format="json")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.owner)
        invalid = self.client.post(url, {"payment_status": "unknown"}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment_status", invalid.data)

        self.assertEqual(self.order.payment_status, "unpaid")
        refund_unpaid = self.client.post(
            url, {"payment_status": "refunded"}, format="json"
        )
        self.assertEqual(refund_unpaid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment_status", refund_unpaid.data)

        paid = self.client.post(url, {"payment_status": "paid"}, format="json")
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        self.assertEqual(paid.data["payment_status"], "paid")
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")

        # Repeating the same status is an idempotent no-op.
        same = self.client.post(url, {"payment_status": "paid"}, format="json")
        self.assertEqual(same.status_code, status.HTTP_200_OK)
        self.assertEqual(same.data["payment_status"], "paid")

        unpaid_again = self.client.post(
            url, {"payment_status": "unpaid"}, format="json"
        )
        self.assertEqual(unpaid_again.status_code, status.HTTP_400_BAD_REQUEST)

        refunded = self.client.post(
            url, {"payment_status": "refunded"}, format="json"
        )
        self.assertEqual(refunded.status_code, status.HTTP_200_OK)
        self.assertEqual(refunded.data["payment_status"], "refunded")

        # refunded is terminal.
        back_to_paid = self.client.post(
            url, {"payment_status": "paid"}, format="json"
        )
        self.assertEqual(back_to_paid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancelled_order_cannot_be_marked_paid(self):
        self.client.force_authenticate(self.owner)
        cancelled = self.change_status("cancelled")
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)

        response = self.client.post(
            reverse("roastery-order-payment", args=[self.order.id]),
            {"payment_status": "paid"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment_status", response.data)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "unpaid")

    def test_roastery_cancels_before_shipping_and_stock_returns(self):
        self.client.force_authenticate(self.owner)
        self.change_status("processing")

        response = self.change_status("cancelled")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.CANCELLED
        )
        self.assertIsNotNone(self.order.inventory_returned_at)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)

    def test_roastery_cannot_cancel_after_shipping(self):
        self.client.force_authenticate(self.owner)
        self.change_status("processing")
        self.change_status("shipped")

        response = self.change_status("cancelled")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 8)

    def test_employee_reads_orders_but_cannot_change_status(self):
        self.client.force_authenticate(self.staff)

        listing = self.client.get(reverse("roastery-order-list"))
        response = self.change_status("processing")

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.order.refresh_from_db()
        self.assertEqual(
            self.order.order_status, RoasteryPurchaseOrder.Status.REGISTERED
        )


class CommerceConstraintTests(RoasteryCommerceTestCase):
    def test_database_allows_only_one_active_cart_per_roastery_and_buyer(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryCart.objects.create(
                roastery=self.roastery,
                customer=self.cart.customer,
                created_by_user=self.buyer,
            )

    def test_converted_cart_frees_the_slot_for_a_new_active_cart(self):
        self.cart.status = RoasteryCart.Status.CONVERTED
        self.cart.save(update_fields=["status"])

        new_cart = RoasteryCart.objects.create(
            roastery=self.roastery,
            customer=self.cart.customer,
            created_by_user=self.buyer,
        )

        self.assertEqual(new_cart.status, RoasteryCart.Status.ACTIVE)

    def test_database_rejects_duplicate_variant_in_a_cart(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryCartItem.objects.create(
                cart=self.cart,
                roastery_product_variant=self.variant,
                quantity=1,
                unit_price=Decimal("640000.00"),
            )

    def test_database_rejects_non_positive_cart_item_quantity(self):
        other_variant = RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=500,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("900000.00"),
            stock_quantity=5,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryCartItem.objects.create(
                cart=self.cart,
                roastery_product_variant=other_variant,
                quantity=0,
                unit_price=Decimal("900000.00"),
            )

    def test_database_rejects_duplicate_order_number_in_a_roastery(self):
        self.checkout()
        order = RoasteryPurchaseOrder.objects.get()

        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryPurchaseOrder.objects.create(
                roastery=self.roastery,
                customer=order.customer,
                created_by_user=self.buyer,
                order_number=order.order_number,
                shipping_method=self.shipping_method,
                province="تهران",
                city="تهران",
                delivery_address="خیابان ولیعصر، پلاک ۱۰",
                subtotal=Decimal("0.00"),
                total_price=Decimal("0.00"),
            )

    def test_shipping_method_and_variant_of_an_order_cannot_be_deleted(self):
        self.checkout()

        with self.assertRaises(ProtectedError):
            self.shipping_method.delete()
        with self.assertRaises(ProtectedError):
            self.variant.delete()


class RoasteryProductReviewTests(RoasteryCommerceTestCase):
    def setUp(self):
        super().setUp()
        self.order = RoasteryPurchaseOrder.objects.get(pk=self.checkout().data["id"])
        self.list_url = reverse("market-roastery-review-list", args=[self.product.id])

    def deliver(self):
        for new_status in ("processing", "shipped", "delivered"):
            advance_order_status(order=self.order, new_status=new_status)

    def submit(self, **payload):
        return self.client.post(self.list_url, payload, format="json")

    def detail_url(self, review_id):
        return reverse(
            "market-roastery-review-detail", args=[self.product.id, review_id]
        )

    def test_buyer_cannot_review_before_delivery(self):
        response = self.submit(rating=5, comment="عالی")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RoasteryProductReview.objects.count(), 0)

    def test_buyer_without_any_order_cannot_review(self):
        self.client.force_authenticate(self.other_buyer)

        response = self.submit(rating=5)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RoasteryProductReview.objects.count(), 0)

    def test_buyer_of_another_product_cannot_review_this_one(self):
        other_product = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="اتیوپی",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        self.deliver()

        response = self.client.post(
            reverse("market-roastery-review-list", args=[other_product.id]),
            {"rating": 5},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RoasteryProductReview.objects.count(), 0)

    def test_anonymous_visitor_cannot_review(self):
        self.client.force_authenticate(user=None)

        response = self.submit(rating=5)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_buyer_reviews_a_delivered_product(self):
        self.deliver()

        response = self.submit(rating=5, comment="عطر و طعم عالی")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["author"], "buyer")
        self.assertEqual(response.data["rating"], 5)
        self.assertEqual(response.data["comment"], "عطر و طعم عالی")
        review = RoasteryProductReview.objects.get()
        self.assertEqual(review.user, self.buyer)
        self.assertEqual(review.roastery_product, self.product)

    def test_comment_is_optional(self):
        self.deliver()

        response = self.submit(rating=4)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["comment"], "")

    def test_rating_must_be_a_whole_number_between_one_and_five(self):
        self.deliver()

        for rating in (0, 6, "خوب", 4.5):
            with self.subTest(rating=rating):
                response = self.submit(rating=rating)

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("rating", response.data)
        self.assertEqual(RoasteryProductReview.objects.count(), 0)

    def test_a_second_review_for_the_same_product_is_rejected(self):
        self.deliver()
        self.submit(rating=5)

        response = self.submit(rating=2, comment="نظر دوم")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RoasteryProductReview.objects.count(), 1)
        self.assertEqual(RoasteryProductReview.objects.get().rating, 5)

    def test_author_edits_and_removes_own_review(self):
        self.deliver()
        review_id = self.submit(rating=5, comment="عالی").data["id"]

        edited = self.client.patch(
            self.detail_url(review_id), {"rating": 3}, format="json"
        )
        removed = self.client.delete(self.detail_url(review_id))

        self.assertEqual(edited.status_code, status.HTTP_200_OK)
        self.assertEqual(edited.data["rating"], 3)
        self.assertEqual(edited.data["comment"], "عالی")
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(RoasteryProductReview.objects.count(), 0)

    def test_editing_keeps_the_rating_inside_its_range(self):
        self.deliver()
        review_id = self.submit(rating=5).data["id"]

        response = self.client.patch(
            self.detail_url(review_id), {"rating": 6}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("rating", response.data)
        self.assertEqual(RoasteryProductReview.objects.get().rating, 5)

    def test_other_buyers_cannot_edit_or_remove_a_review(self):
        self.deliver()
        review_id = self.submit(rating=5).data["id"]
        self.client.force_authenticate(self.other_buyer)

        edited = self.client.patch(
            self.detail_url(review_id), {"rating": 1}, format="json"
        )
        removed = self.client.delete(self.detail_url(review_id))

        self.assertEqual(edited.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(removed.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(RoasteryProductReview.objects.get().rating, 5)

    def test_anyone_reads_the_reviews_of_a_product_newest_first(self):
        self.deliver()
        self.submit(rating=5, comment="اول")
        RoasteryProductReview.objects.filter(comment="اول").update(
            status=RoasteryProductReview.Status.APPROVED
        )
        RoasteryProductReview.objects.create(
            roastery_product=self.product,
            user=self.other_buyer,
            rating=3,
            comment="دوم",
            status=RoasteryProductReview.Status.APPROVED,
        )
        self.client.force_authenticate(user=None)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(
            [item["comment"] for item in response.data["results"]], ["دوم", "اول"]
        )
        self.assertEqual(
            [item["author"] for item in response.data["results"]],
            ["other_buyer", "buyer"],
        )

    def test_reviews_of_a_product_that_left_the_catalog_are_hidden(self):
        self.deliver()
        self.submit(rating=5)
        self.product.publication_status = RoasteryProduct.PublicationStatus.ARCHIVED
        self.product.save(update_fields=["publication_status"])

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_product_and_roastery_show_the_average_rating_and_its_count(self):
        self.deliver()
        self.submit(rating=5)
        RoasteryProductReview.objects.create(
            roastery_product=self.product, user=self.other_buyer, rating=4
        )
        RoasteryProductReview.objects.update(
            status=RoasteryProductReview.Status.APPROVED
        )

        product = self.client.get(
            reverse("market-roastery-product-detail", args=[self.product.id])
        )
        roastery = self.client.get(
            reverse("market-roastery-detail", args=["sample-roastery"])
        )

        self.assertEqual(product.data["rating"], {"average": Decimal("4.50"), "count": 2})
        self.assertEqual(roastery.data["rating"], {"average": Decimal("4.50"), "count": 2})

    def test_rating_count_stays_correct_when_products_are_sorted_by_price(self):
        self.deliver()
        self.submit(rating=5)
        RoasteryProductReview.objects.create(
            roastery_product=self.product, user=self.other_buyer, rating=2
        )
        RoasteryProductReview.objects.update(
            status=RoasteryProductReview.Status.APPROVED
        )
        RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=500,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("1200000.00"),
            stock_quantity=4,
        )

        response = self.client.get(
            reverse("market-roastery-product-list"), {"sort": "price_asc"}
        )

        self.assertEqual(
            response.data["results"][0]["rating"],
            {"average": Decimal("3.50"), "count": 2},
        )

    def test_roastery_rating_covers_all_its_products(self):
        second = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="اتیوپی",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        RoasteryProductReview.objects.create(
            roastery_product=self.product,
            user=self.buyer,
            rating=5,
            status=RoasteryProductReview.Status.APPROVED,
        )
        RoasteryProductReview.objects.create(
            roastery_product=second,
            user=self.other_buyer,
            rating=2,
            status=RoasteryProductReview.Status.APPROVED,
        )

        response = self.client.get(
            reverse("market-roastery-detail", args=["sample-roastery"])
        )

        self.assertEqual(response.data["product_count"], 2)
        self.assertEqual(response.data["rating"], {"average": Decimal("3.50"), "count": 2})

    def test_database_rejects_a_second_review_from_the_same_buyer(self):
        RoasteryProductReview.objects.create(
            roastery_product=self.product, user=self.buyer, rating=5
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            RoasteryProductReview.objects.create(
                roastery_product=self.product, user=self.buyer, rating=3
            )

    def test_database_rejects_a_rating_outside_one_to_five(self):
        for rating in (0, 6):
            with self.subTest(rating=rating), self.assertRaises(
                IntegrityError
            ), transaction.atomic():
                RoasteryProductReview.objects.create(
                    roastery_product=self.product, user=self.buyer, rating=rating
                )


class RoasteryReviewModerationTests(RoasteryCommerceTestCase):
    def setUp(self):
        super().setUp()
        self.order = RoasteryPurchaseOrder.objects.get(pk=self.checkout().data["id"])
        for new_status in ("processing", "shipped", "delivered"):
            advance_order_status(order=self.order, new_status=new_status)
        self.list_url = reverse("market-roastery-review-list", args=[self.product.id])
        created = self.client.post(
            self.list_url, {"rating": 5, "comment": "عالی"}, format="json"
        )
        self.review = RoasteryProductReview.objects.get(pk=created.data["id"])

    def test_new_review_is_pending_and_hidden_until_approved(self):
        self.assertEqual(self.review.status, RoasteryProductReview.Status.PENDING)
        self.client.force_authenticate(user=None)

        hidden = self.client.get(self.list_url)
        product = self.client.get(
            reverse("market-roastery-product-detail", args=[self.product.id])
        )

        self.assertEqual(hidden.data["count"], 0)
        self.assertEqual(product.data["rating"]["count"], 0)

        self.client.force_authenticate(self.owner)
        approved = self.client.post(
            reverse("roastery-review-approve", args=[self.review.id])
        )

        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        self.assertEqual(approved.data["status"], "approved")
        self.client.force_authenticate(user=None)
        visible = self.client.get(self.list_url)
        product = self.client.get(
            reverse("market-roastery-product-detail", args=[self.product.id])
        )
        self.assertEqual(visible.data["count"], 1)
        self.assertEqual(product.data["rating"]["count"], 1)

    def test_rejected_review_stays_hidden_and_author_sees_own_pending(self):
        self.client.force_authenticate(self.buyer)
        own = self.client.get(self.list_url)
        self.assertEqual(own.data["count"], 1)

        self.client.force_authenticate(self.owner)
        rejected = self.client.post(
            reverse("roastery-review-reject", args=[self.review.id])
        )
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(self.buyer)
        after = self.client.get(self.list_url)
        self.assertEqual(after.data["count"], 1)
        self.assertEqual(after.data["results"][0]["status"], "rejected")
        self.client.force_authenticate(self.other_buyer)
        self.assertEqual(self.client.get(self.list_url).data["count"], 0)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.list_url).data["count"], 0)

    def test_reply_is_rejected_unless_review_is_approved(self):
        self.client.force_authenticate(self.owner)
        reply_url = reverse("roastery-review-reply", args=[self.review.id])

        pending = self.client.post(
            reply_url, {"reply": "پاسخ زودهنگام"}, format="json"
        )
        self.assertEqual(pending.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reply", pending.data)

        self.client.post(reverse("roastery-review-reject", args=[self.review.id]))
        rejected = self.client.post(
            reply_url, {"reply": "پاسخ روی نظر ردشده"}, format="json"
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

        self.review.refresh_from_db()
        self.assertEqual(self.review.reply, "")
        self.assertIsNone(self.review.replied_at)

    def test_owner_replies_and_edit_resets_review_to_pending(self):
        self.client.force_authenticate(self.owner)
        self.client.post(reverse("roastery-review-approve", args=[self.review.id]))
        reply_url = reverse("roastery-review-reply", args=[self.review.id])

        blank = self.client.post(reply_url, {"reply": "   "}, format="json")
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)

        replied = self.client.post(
            reply_url, {"reply": "ممنون از خرید شما"}, format="json"
        )
        self.assertEqual(replied.status_code, status.HTTP_200_OK)
        self.assertEqual(replied.data["reply"], "ممنون از خرید شما")
        self.assertIsNotNone(replied.data["replied_at"])
        self.review.refresh_from_db()
        self.assertEqual(self.review.reply, "ممنون از خرید شما")

        self.client.force_authenticate(self.buyer)
        edited = self.client.patch(
            reverse("market-roastery-review-detail", args=[self.product.id, self.review.id]),
            {"rating": 4},
            format="json",
        )
        self.assertEqual(edited.status_code, status.HTTP_200_OK)
        self.assertEqual(edited.data["status"], "pending")
        self.assertEqual(edited.data["reply"], "")
        self.assertIsNone(edited.data["replied_at"])

    def test_review_management_is_limited_to_the_roastery_owner(self):
        self.client.force_authenticate(self.other_buyer)
        outsider = self.client.get(reverse("roastery-review-list"))
        self.assertEqual(outsider.status_code, status.HTTP_403_FORBIDDEN)

        other_owner = User.objects.create_user(username="other_roastery_owner")
        other_roastery = Roastery.objects.create(
            owner=other_owner, name="رستری دیگر", status=Roastery.Status.ACTIVE
        )
        ensure_owner_membership(other_roastery)
        self.client.force_authenticate(other_owner)
        foreign = self.client.post(
            reverse("roastery-review-approve", args=[self.review.id])
        )
        self.assertEqual(foreign.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(self.staff)
        denied = self.client.post(
            reverse("roastery-review-approve", args=[self.review.id])
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.owner)
        listed = self.client.get(reverse("roastery-review-list"), {"status": "pending"})
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in listed.data["results"]], [self.review.id]
        )


class RoasteryInventoryAndReportTests(RoasteryCommerceTestCase):
    def test_variant_create_and_edit_record_stock_movements(self):
        self.client.force_authenticate(self.owner)
        created = self.client.post(
            reverse("roastery-variant-list", args=[self.product.pk]),
            {
                "quantity": 500,
                "unit": RoasteryProductVariant.Unit.GRAM,
                "price": "700000.00",
                "stock_quantity": 7,
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        variant = RoasteryProductVariant.objects.get(pk=created.data["id"])
        opening = variant.movements.get()
        self.assertEqual(opening.movement_type, RoasteryInventoryMovement.Type.OPENING)
        self.assertEqual(opening.quantity_delta, 7)
        self.assertEqual(opening.stock_after, 7)
        self.assertEqual(opening.created_by, self.owner)
        self.assertEqual(opening.roastery, self.roastery)

        empty = self.client.post(
            reverse("roastery-variant-list", args=[self.product.pk]),
            {
                "quantity": 1000,
                "unit": RoasteryProductVariant.Unit.GRAM,
                "price": "900000.00",
                "stock_quantity": 0,
            },
            format="json",
        )
        self.assertEqual(empty.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            RoasteryProductVariant.objects.get(pk=empty.data["id"]).movements.count(), 0
        )

        unchanged = self.client.patch(
            reverse("roastery-variant-detail", args=[self.product.pk, variant.pk]),
            {"price": "710000.00"},
            format="json",
        )
        self.assertEqual(unchanged.status_code, status.HTTP_200_OK)
        self.assertEqual(variant.movements.count(), 1)

        changed = self.client.patch(
            reverse("roastery-variant-detail", args=[self.product.pk, variant.pk]),
            {"stock_quantity": 9},
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)
        edit = variant.movements.order_by("-id").first()
        self.assertEqual(edit.movement_type, RoasteryInventoryMovement.Type.ADJUSTMENT)
        self.assertEqual(edit.quantity_delta, 2)
        self.assertEqual(edit.stock_after, 9)

    def test_variant_edit_rolls_back_stock_when_ledger_write_fails(self):
        self.client.force_authenticate(self.owner)
        before = RoasteryInventoryMovement.objects.count()
        url = reverse("roastery-variant-detail", args=[self.product.pk, self.variant.pk])

        with mock.patch(
            "apps.roasteries.views.record_roastery_variant_stock_edit",
            side_effect=RuntimeError("ledger failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.patch(url, {"stock_quantity": 4}, format="json")

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)
        self.assertEqual(RoasteryInventoryMovement.objects.count(), before)

    def test_backfill_migration_gives_legacy_variants_an_opening_movement(self):
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        historical_apps = loader.project_state().apps
        module = importlib.import_module(
            "apps.roasteries.migrations.0018_backfill_variant_opening_movements"
        )

        # The shared fixture variant has stock 10 and no movements yet, like a
        # variant created before the ledger existed.
        zero = RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=500,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("900000.00"),
            stock_quantity=0,
        )
        recorded = RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=1000,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("1200000.00"),
            stock_quantity=3,
        )
        RoasteryInventoryMovement.objects.create(
            roastery=self.roastery,
            variant=recorded,
            movement_type=RoasteryInventoryMovement.Type.SALE,
            quantity_delta=-1,
            stock_after=3,
        )

        module.backfill_opening_stock(historical_apps, None)

        opening = self.variant.movements.get()
        self.assertEqual(opening.movement_type, RoasteryInventoryMovement.Type.OPENING)
        self.assertEqual(opening.quantity_delta, 10)
        self.assertEqual(opening.stock_after, 10)
        self.assertEqual(opening.roastery, self.roastery)
        self.assertIsNone(opening.created_by)
        self.assertFalse(zero.movements.exists())
        self.assertEqual(recorded.movements.count(), 1)

        # Running it again is a no-op for variants that already have a row.
        module.backfill_opening_stock(historical_apps, None)
        self.assertEqual(self.variant.movements.count(), 1)
        self.assertEqual(recorded.movements.count(), 1)
        self.assertFalse(zero.movements.exists())

    def test_checkout_and_cancel_record_sale_and_return_movements(self):
        checkout = self.checkout()
        self.assertEqual(checkout.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get()
        sale = self.variant.movements.get()
        self.assertEqual(sale.movement_type, RoasteryInventoryMovement.Type.SALE)
        self.assertEqual(sale.quantity_delta, -2)
        self.assertEqual(sale.stock_after, 8)
        self.assertEqual(sale.order, order)
        self.assertEqual(sale.reference, order.order_number)
        self.assertEqual(sale.created_by, self.buyer)

        self.client.force_authenticate(self.buyer)
        cancelled = self.client.post(reverse("market-order-cancel", args=[order.pk]))
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        movements = list(
            self.variant.movements.order_by("id").values_list(
                "movement_type", "quantity_delta", "stock_after"
            )
        )
        self.assertEqual(
            movements,
            [
                ("sale", -2, 8),
                ("cancel_return", 2, 10),
            ],
        )

    def test_adjust_stock_validates_input_and_is_admin_only(self):
        url = reverse("roastery-inventory-adjust", args=[self.variant.pk])
        self.client.force_authenticate(self.staff)
        denied = self.client.post(
            url, {"delta": 3, "note": "شمارش انبار"}, format="json"
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        outsider = User.objects.create_user(username="inventory_outsider")
        self.client.force_authenticate(outsider)
        self.assertEqual(
            self.client.get(reverse("roastery-inventory")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(self.owner)
        adjusted = self.client.post(
            url, {"delta": 5, "note": "شمارش انبار"}, format="json"
        )
        self.assertEqual(adjusted.status_code, status.HTTP_200_OK, adjusted.data)
        self.assertEqual(adjusted.data["stock_quantity"], 15)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 15)
        movement = self.variant.movements.get()
        self.assertEqual(
            movement.movement_type, RoasteryInventoryMovement.Type.ADJUSTMENT
        )
        self.assertEqual(movement.quantity_delta, 5)
        self.assertEqual(movement.stock_after, 15)
        self.assertEqual(movement.note, "شمارش انبار")
        self.assertEqual(movement.created_by, self.owner)

        for payload, field in (
            ({"delta": 0, "note": "صفر"}, "delta"),
            ({"delta": -16, "note": "بیش از موجودی"}, "delta"),
            ({"delta": "abc", "note": "نامعتبر"}, "delta"),
            ({"delta": 2.5, "note": "اعشار"}, "delta"),
            ({"delta": 2, "note": "  "}, "note"),
        ):
            response = self.client.post(url, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, payload)
            self.assertIn(field, response.data)
        self.assertEqual(self.variant.movements.count(), 1)

        _, other_variant, _ = self.create_other_roastery()
        missing = self.client.post(
            reverse("roastery-inventory-adjust", args=[other_variant.pk]),
            {"delta": 1, "note": "دیگری"},
            format="json",
        )
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)

    def test_stock_movements_endpoint_and_ledger_filters(self):
        self.checkout()
        order = RoasteryPurchaseOrder.objects.get()
        self.client.force_authenticate(self.buyer)
        self.client.post(reverse("market-order-cancel", args=[order.pk]))

        self.client.force_authenticate(self.staff)
        per_variant = self.client.get(
            reverse(
                "roastery-variant-stock-movements",
                args=[self.product.pk, self.variant.pk],
            )
        )
        self.assertEqual(per_variant.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row["movement_type"] for row in per_variant.data],
            ["cancel_return", "sale"],
        )
        self.assertEqual(per_variant.data[0]["created_by_name"], self.buyer.username)

        ledger = self.client.get(reverse("roastery-inventory-movements"))
        self.assertEqual(ledger.status_code, status.HTTP_200_OK)
        self.assertEqual(len(ledger.data), 2)
        filtered = self.client.get(
            reverse("roastery-inventory-movements"), {"type": "sale"}
        )
        self.assertEqual(len(filtered.data), 1)
        self.assertEqual(filtered.data[0]["movement_type"], "sale")
        invalid_type = self.client.get(
            reverse("roastery-inventory-movements"), {"type": "unknown"}
        )
        self.assertEqual(invalid_type.status_code, status.HTTP_400_BAD_REQUEST)
        invalid_variant = self.client.get(
            reverse("roastery-inventory-movements"), {"variant": "abc"}
        )
        self.assertEqual(invalid_variant.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inventory_report_filters_and_exports(self):
        self.client.force_authenticate(self.owner)
        report = self.client.get(reverse("roastery-inventory"))
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["low_stock_threshold"], 5)
        self.assertEqual(report.data["summary"]["variant_count"], 1)
        self.assertEqual(report.data["summary"]["total_units"], 10)
        self.assertEqual(report.data["summary"]["low_stock_count"], 0)
        self.assertEqual(
            report.data["summary"]["stock_value"], Decimal("6400000.00")
        )
        row = report.data["variants"][0]
        self.assertEqual(row["package_size"], "250 گرم")
        self.assertFalse(row["is_low_stock"])

        low = self.client.get(
            reverse("roastery-inventory"), {"low_stock": "true", "threshold": 10}
        )
        self.assertEqual(low.data["summary"]["variant_count"], 1)
        self.assertTrue(low.data["variants"][0]["is_low_stock"])
        high = self.client.get(
            reverse("roastery-inventory"), {"low_stock": "false", "threshold": 10}
        )
        self.assertEqual(high.data["summary"]["variant_count"], 0)
        self.assertEqual(
            self.client.get(
                reverse("roastery-inventory"), {"low_stock": "maybe"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(
                reverse("roastery-inventory"), {"threshold": "-1"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        searched = self.client.get(reverse("roastery-inventory"), {"search": "بلند"})
        self.assertEqual(searched.data["summary"]["variant_count"], 1)
        missing = self.client.get(reverse("roastery-inventory"), {"search": "چیزی"})
        self.assertEqual(missing.data["summary"]["variant_count"], 0)

        csv_response = self.client.get(reverse("roastery-inventory"), {"export": "csv"})
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        self.assertTrue(csv_response["Content-Type"].startswith("text/csv"))
        content = csv_response.content.decode("utf-8-sig")
        self.assertTrue(content.startswith("شناسه بسته,نام محصول,کد محصول,بسته,"))

        xlsx_response = self.client.get(
            reverse("roastery-inventory"), {"export": "xlsx"}
        )
        self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)
        from openpyxl import load_workbook

        workbook = load_workbook(BytesIO(xlsx_response.content))
        sheet = workbook.active
        self.assertEqual(sheet.cell(row=1, column=2).value, "نام محصول")
        self.assertEqual(sheet.cell(row=2, column=2).value, "بلند خانه")
        self.assertEqual(sheet.cell(row=2, column=5).value, 10)
        self.assertEqual(
            self.client.get(reverse("roastery-inventory"), {"export": "pdf"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_sales_report_uses_range_excludes_cancelled_and_exports(self):
        self.checkout()
        order = RoasteryPurchaseOrder.objects.get()
        self.client.force_authenticate(self.owner)
        self.client.post(
            reverse("roastery-order-status", args=[order.pk]),
            {"status": RoasteryPurchaseOrder.Status.PROCESSING},
            format="json",
        )
        self.client.post(
            reverse("roastery-order-status", args=[order.pk]),
            {"status": RoasteryPurchaseOrder.Status.SHIPPED},
            format="json",
        )
        self.client.post(
            reverse("roastery-order-status", args=[order.pk]),
            {"status": RoasteryPurchaseOrder.Status.DELIVERED},
            format="json",
        )

        add_to_cart(
            user=self.buyer, roastery_product_variant=self.variant, quantity=1
        )
        second_cart = RoasteryCart.objects.get(
            customer__user=self.buyer, status=RoasteryCart.Status.ACTIVE
        )
        self.client.force_authenticate(self.buyer)
        second = self.checkout(cart=second_cart.id)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        second_order = RoasteryPurchaseOrder.objects.exclude(pk=order.pk).get()
        self.client.force_authenticate(self.owner)
        cancel_response = self.client.post(
            reverse("roastery-order-status", args=[second_order.pk]),
            {"status": RoasteryPurchaseOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(cancel_response.status_code, status.HTTP_200_OK)

        today = timezone.localdate()
        report = self.client.get(
            reverse("roastery-report-sales"),
            {"from": today.isoformat(), "to": today.isoformat()},
        )
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["summary"]["order_count"], 1)
        self.assertEqual(report.data["summary"]["cancelled_count"], 1)
        self.assertEqual(report.data["summary"]["revenue"], Decimal("1280000.00"))
        self.assertEqual(report.data["summary"]["shipping"], Decimal("45000.00"))
        self.assertEqual(report.data["summary"]["total"], Decimal("1325000.00"))
        self.assertEqual(report.data["summary"]["item_quantity"], 2)
        line = report.data["products"][0]
        self.assertEqual(line["product_name"], "بلند خانه")
        self.assertEqual(line["package_size"], "250 گرم")
        self.assertEqual(line["quantity"], 2)
        self.assertEqual(line["revenue"], Decimal("1280000.00"))
        self.assertEqual(line["order_count"], 1)

        old = self.client.get(
            reverse("roastery-report-sales"),
            {"from": "2020-01-01", "to": "2020-01-31"},
        )
        self.assertEqual(old.data["summary"]["order_count"], 0)
        self.assertEqual(old.data["products"], [])

        invalid_range = self.client.get(
            reverse("roastery-report-sales"),
            {"from": today.isoformat(), "to": "2020-01-01"},
        )
        self.assertEqual(invalid_range.status_code, status.HTTP_400_BAD_REQUEST)
        invalid_date = self.client.get(
            reverse("roastery-report-sales"), {"from": "not-a-date"}
        )
        self.assertEqual(invalid_date.status_code, status.HTTP_400_BAD_REQUEST)

        csv_response = self.client.get(
            reverse("roastery-report-sales"), {"export": "csv"}
        )
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        content = csv_response.content.decode("utf-8-sig")
        self.assertIn("نام محصول,بسته,تعداد سفارش,تعداد فروش,درآمد", content)
        self.assertIn("بلند خانه,250 گرم,1,2,1280000.00", content)

        xlsx_response = self.client.get(
            reverse("roastery-report-sales"), {"export": "xlsx"}
        )
        self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)
        from openpyxl import load_workbook

        workbook = load_workbook(BytesIO(xlsx_response.content))
        sheet = workbook.active
        self.assertEqual(sheet.cell(row=1, column=1).value, "نام محصول")
        self.assertEqual(sheet.cell(row=2, column=1).value, "بلند خانه")
        self.assertEqual(sheet.cell(row=2, column=4).value, 2)

    def test_outstanding_report_tracks_unpaid_orders_and_buyers(self):
        self.checkout()
        order = RoasteryPurchaseOrder.objects.get()
        self.client.force_authenticate(self.owner)
        report = self.client.get(reverse("roastery-report-outstanding"))
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["summary"]["order_count"], 1)
        self.assertEqual(report.data["summary"]["buyer_count"], 1)
        self.assertEqual(report.data["summary"]["outstanding"], Decimal("1325000.00"))
        buyer = report.data["buyers"][0]
        self.assertEqual(buyer["buyer_type"], "customer")
        self.assertEqual(buyer["buyer_name"], "سارا محمدی")
        self.assertEqual(buyer["order_count"], 1)
        self.assertEqual(report.data["orders"][0]["order_number"], order.order_number)

        csv_response = self.client.get(
            reverse("roastery-report-outstanding"), {"export": "csv"}
        )
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        self.assertIn(
            "نوع خریدار,نام خریدار,تعداد سفارش,مبلغ بدهی",
            csv_response.content.decode("utf-8-sig"),
        )

        order.payment_status = "PAID"
        order.save(update_fields=["payment_status"])
        paid = self.client.get(reverse("roastery-report-outstanding"))
        self.assertEqual(paid.data["summary"]["order_count"], 0)
        self.assertEqual(paid.data["summary"]["outstanding"], Decimal("0.00"))
        xlsx_response = self.client.get(
            reverse("roastery-report-outstanding"), {"export": "xlsx"}
        )
        self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)

    def test_report_inventory_endpoint_matches_inventory_view(self):
        self.client.force_authenticate(self.staff)
        response = self.client.get(
            reverse("roastery-report-inventory"), {"low_stock": "false"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["summary"]["variant_count"], 1)
        csv_response = self.client.get(
            reverse("roastery-report-inventory"), {"export": "csv"}
        )
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        self.assertTrue(csv_response["Content-Type"].startswith("text/csv"))
