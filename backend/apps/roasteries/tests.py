from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    Roastery,
    RoasteryEmployee,
    RoasteryProduct,
    RoasteryProductVariant,
)
from .services import ensure_owner_membership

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

    def test_persian_slug_is_accepted(self):
        self.authenticate(self.owner)

        response = self.client.patch(
            reverse("roastery-me"), {"slug": "رستری-نمونه"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.roastery.refresh_from_db()
        self.assertEqual(self.roastery.slug, "رستری-نمونه")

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


class ProductTests(RoasteryApiTestCase):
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

    def test_owner_membership_conflict_is_rejected(self):
        new_owner = User.objects.create_user(
            username="new_owner", password="New-pass-2026"
        )
        RoasteryEmployee.objects.create(roastery=self.roastery, user=new_owner)
        second = Roastery.objects.create(
            owner=new_owner, name="رستری دوم", slug="second-roastery"
        )

        with self.assertRaises(ValidationError):
            ensure_owner_membership(second)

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
            {"name": "پیک شهری", "shipping_cost": "45000.00", "estimated_delivery": "همان روز"},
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
            {"name": "پست", "shipping_cost": "-1000.00"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("shipping_cost", response.data)
