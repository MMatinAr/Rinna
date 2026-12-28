import importlib
import threading
import time
from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from io import BytesIO, StringIO
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.models import ProtectedError
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import Customer
from apps.notifications.models import SmsMessage
from apps.roasteries.models import (
    Roastery,
    RoasteryCart,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryShippingMethod,
)
from apps.roasteries.services import ensure_owner_membership

from .models import (
    Addon,
    AddonRecipeItem,
    Cafe,
    CafeCart,
    CafeEmployee,
    CafeInvoice,
    CafeInvoiceItem,
    CafeInvoiceItemIngredient,
    CafeInvoiceRefund,
    CafeOperationalSettings,
    CafeShift,
    DigitalMenuPublication,
    DigitalMenuSettings,
    Expense,
    ExpenseCategory,
    CafePartnershipRequest,
    CafeProduct,
    CafeProductAddon,
    CafeProductCompanionGroup,
    CafeTable,
    CompanionGroup,
    CompanionGroupOption,
    Ingredient,
    InventoryTransaction,
    MenuPriceProposal,
    ProductCategory,
    ProductRecipeItem,
    PurchaseReceipt,
    PurchaseReceiptItem,
    RecipeImportJob,
    RecipeImportRow,
    Supplier,
    CafeOrder,
    CafeOrderItem,
)

from .services import publish_digital_menu

User = get_user_model()


class CafeApiTestCase(APITestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username="cafe_manager", password="Manager-pass-2026"
        )
        self.staff = User.objects.create_user(
            username="cafe_staff", password="Staff-pass-2026"
        )
        self.outsider = User.objects.create_user(
            username="outsider", password="Outsider-pass-26"
        )
        self.cafe = Cafe.objects.create(
            name="کافه نمونه", slug="sample-cafe", city="تهران"
        )
        self.manager_membership = CafeEmployee.objects.create(
            cafe=self.cafe, user=self.manager, role=CafeEmployee.Role.MANAGER
        )
        self.staff_membership = CafeEmployee.objects.create(
            cafe=self.cafe, user=self.staff
        )

    def authenticate(self, user):
        self.client.force_authenticate(user)

    def url(self, name, cafe=None, **kwargs):
        return reverse(name, kwargs={"cafe_slug": (cafe or self.cafe).slug, **kwargs})


class AccessTests(CafeApiTestCase):
    def test_anonymous_request_is_rejected(self):
        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_without_membership_is_rejected(self):
        self.authenticate(self.outsider)

        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("عضو این کافه نیستید", response.data["detail"])

    def test_member_can_read_profile(self):
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["slug"], "sample-cafe")

    def test_employee_cannot_write(self):
        self.authenticate(self.staff)

        response = self.client.post(
            self.url("cafe-table-list"), {"table_number": "1"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("فقط مدیر کافه", response.data["detail"])

    def test_manager_edits_profile_but_not_activation(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-me"),
            {"city": "اصفهان", "status": "suspended"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.city, "اصفهان")
        self.assertEqual(self.cafe.status, "active")

    def test_invalid_brand_color_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-me"), {"brand_color": "قرمز"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("brand_color", response.data)

    def test_slug_is_not_editable(self):
        self.authenticate(self.manager)
        original_slug = self.cafe.slug

        response = self.client.patch(
            self.url("cafe-me"), {"slug": "کافه-نمونه"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.slug, original_slug)

    def test_inactive_cafe_is_blocked(self):
        self.cafe.status = "suspended"
        self.cafe.save(update_fields=["status"])
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("فعال نیست", response.data["detail"])

    def test_inactive_membership_is_blocked(self):
        self.staff_membership.is_active = False
        self.staff_membership.save(update_fields=["is_active"])
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unknown_cafe_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.get(
            reverse("cafe-me", kwargs={"cafe_slug": "ghost-cafe"})
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_membership_of_another_cafe_grants_no_access(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeEmployee.objects.create(
            cafe=other_cafe, user=self.outsider, role=CafeEmployee.Role.MANAGER
        )
        self.authenticate(self.outsider)

        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_manager_of_two_cafes_targets_each_by_slug(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeEmployee.objects.create(
            cafe=other_cafe, user=self.manager, role=CafeEmployee.Role.MANAGER
        )
        self.authenticate(self.manager)

        first = self.client.get(self.url("cafe-me"))
        second = self.client.get(self.url("cafe-me", cafe=other_cafe))

        self.assertEqual(first.data["slug"], "sample-cafe")
        self.assertEqual(second.data["slug"], "second-cafe")

    def test_manager_of_one_cafe_cannot_write_in_another(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeEmployee.objects.create(cafe=other_cafe, user=self.manager)
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-table-list", cafe=other_cafe),
            {"table_number": "1"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class EmployeeTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()

    def test_manager_adds_employee(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-employee-list"),
            {"username": "outsider", "role": CafeEmployee.Role.CASHIER},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["username"], "outsider")
        self.assertEqual(response.data["role"], CafeEmployee.Role.CASHIER)
        self.assertTrue(
            CafeEmployee.objects.filter(cafe=self.cafe, user=self.outsider).exists()
        )

    def test_unknown_username_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-employee-list"), {"username": "ghost"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)

    def test_existing_member_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-employee-list"), {"username": "cafe_staff"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)

    def test_user_may_work_for_several_cafes(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeEmployee.objects.create(
            cafe=other_cafe, user=self.manager, role=CafeEmployee.Role.MANAGER
        )
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-employee-list"), {"username": "outsider"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CafeEmployee.objects.filter(user=self.outsider).count(), 1)

    def test_employee_list_shows_only_this_cafe(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeEmployee.objects.create(cafe=other_cafe, user=self.outsider)
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-employee-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["username"] for item in response.data["results"]],
            ["cafe_manager", "cafe_staff"],
        )

    def test_manager_changes_role(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-employee-detail", pk=self.staff_membership.pk),
            {"role": CafeEmployee.Role.MANAGER},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.staff_membership.refresh_from_db()
        self.assertEqual(self.staff_membership.role, CafeEmployee.Role.MANAGER)

    def test_last_manager_cannot_be_demoted(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-employee-detail", pk=self.manager_membership.pk),
            {"role": CafeEmployee.Role.EMPLOYEE},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.manager_membership.refresh_from_db()
        self.assertEqual(self.manager_membership.role, CafeEmployee.Role.MANAGER)

    def test_last_manager_cannot_be_deactivated(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-employee-detail", pk=self.manager_membership.pk),
            {"is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.manager_membership.refresh_from_db()
        self.assertTrue(self.manager_membership.is_active)

    def test_last_manager_cannot_be_removed(self):
        self.authenticate(self.manager)

        response = self.client.delete(
            self.url("cafe-employee-detail", pk=self.manager_membership.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(
            CafeEmployee.objects.filter(pk=self.manager_membership.pk).exists()
        )

    def test_manager_is_deactivated_when_another_manager_stays(self):
        self.staff_membership.role = CafeEmployee.Role.MANAGER
        self.staff_membership.save(update_fields=["role"])
        self.authenticate(self.manager)

        response = self.client.delete(
            self.url("cafe-employee-detail", pk=self.manager_membership.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.manager_membership.refresh_from_db()
        self.assertFalse(self.manager_membership.is_active)

    def test_phone_invitation_creates_inactive_account_and_accept_activates(self):
        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-employee-list"),
            {"phone": "09121112233", "role": CafeEmployee.Role.CASHIER},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("invitation_token", response.data)
        token = response.data["invitation_token"]
        link = f"{settings.FRONTEND_BASE_URL}/invite/{token}"
        self.assertEqual(response.data["invitation_link"], link)
        self.assertFalse(response.data["is_active"])
        self.assertEqual(response.data["phone"], "09121112233")
        invitee = User.objects.get(username="09121112233")
        self.assertFalse(invitee.is_active)
        self.assertFalse(invitee.has_usable_password())
        membership = CafeEmployee.objects.get(cafe=self.cafe, user=invitee)
        self.assertFalse(membership.is_active)
        self.assertEqual(membership.invitations.get().status, "pending")

        sms = SmsMessage.objects.get(phone="09121112233")
        self.assertEqual(sms.status, SmsMessage.Status.QUEUED)
        self.assertEqual(sms.purpose, SmsMessage.Purpose.CAFE_EMPLOYEE_INVITATION)
        self.assertIn("کافه کافه نمونه", sms.body)
        self.assertIn(CafeEmployee.Role.CASHIER.label, sms.body)
        self.assertIn("درخواست همکاری", sms.body)
        self.assertIn(link, sms.body)

        self.client.force_authenticate(user=None)
        accepted = self.client.post(
            reverse("cafe-employee-invite-accept"),
            {
                "token": token,
                "username": "new_cashier",
                "email": "New.Cashier@Example.com",
                "password": "StrongPass-2026",
                "password_confirm": "StrongPass-2026",
            },
            format="json",
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertIn("access", accepted.data)
        invitee.refresh_from_db()
        membership.refresh_from_db()
        self.assertEqual(invitee.username, "new_cashier")
        self.assertEqual(invitee.email, "new.cashier@example.com")
        self.assertTrue(invitee.is_active)
        self.assertTrue(invitee.check_password("StrongPass-2026"))
        self.assertTrue(membership.is_active)
        self.assertEqual(membership.invitations.get().status, "accepted")
        replay = self.client.post(
            reverse("cafe-employee-invite-accept"),
            {"token": token, "username": "other", "password": "StrongPass-2026"},
            format="json",
        )
        self.assertEqual(replay.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invite_detail_shows_register_or_login_mode(self):
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-employee-list"),
            {"phone": "09121112233", "role": CafeEmployee.Role.CASHIER},
            format="json",
        )
        token = created.data["invitation_token"]
        self.client.force_authenticate(user=None)
        detail = self.client.get(
            reverse("cafe-employee-invite-detail", kwargs={"token": token})
        )
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["cafe"]["name"], "کافه نمونه")
        self.assertEqual(detail.data["cafe"]["slug"], "sample-cafe")
        self.assertEqual(detail.data["role"], CafeEmployee.Role.CASHIER)
        self.assertEqual(
            detail.data["role_display"], CafeEmployee.Role.CASHIER.label
        )
        self.assertEqual(detail.data["phone"], "09121112233")
        self.assertEqual(detail.data["mode"], "register")
        invalid = self.client.get(
            reverse("cafe-employee-invite-detail", kwargs={"token": "bad-token"})
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        invitee = User.objects.get(username="09121112233")
        invitee.phone = "09121112233"
        invitee.set_password("Existing-pass-2026")
        invitee.save()
        login_detail = self.client.get(
            reverse("cafe-employee-invite-detail", kwargs={"token": token})
        )
        self.assertEqual(login_detail.data["mode"], "login")

    def test_accept_invite_validates_new_registration_fields(self):
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-employee-list"),
            {"phone": "09121112233"},
            format="json",
        )
        token = created.data["invitation_token"]
        uploader = User.objects.create_user(
            username="email_owner", password="Owner-pass-2026"
        )
        uploader.email = "taken@example.com"
        uploader.save(update_fields=["email"])
        self.client.force_authenticate(user=None)
        url = reverse("cafe-employee-invite-accept")
        missing_username = self.client.post(
            url, {"token": token, "password": "StrongPass-2026"}, format="json"
        )
        self.assertEqual(missing_username.status_code, status.HTTP_400_BAD_REQUEST)
        duplicate_username = self.client.post(
            url,
            {"token": token, "username": "outsider", "password": "StrongPass-2026"},
            format="json",
        )
        self.assertEqual(duplicate_username.status_code, status.HTTP_400_BAD_REQUEST)
        duplicate_email = self.client.post(
            url,
            {
                "token": token,
                "username": "fresh_user",
                "email": "TAKEN@example.com",
                "password": "StrongPass-2026",
            },
            format="json",
        )
        self.assertEqual(duplicate_email.status_code, status.HTTP_400_BAD_REQUEST)
        weak_password = self.client.post(
            url, {"token": token, "username": "fresh_user", "password": "123"}, format="json"
        )
        self.assertEqual(weak_password.status_code, status.HTTP_400_BAD_REQUEST)
        mismatch = self.client.post(
            url,
            {
                "token": token,
                "username": "fresh_user",
                "password": "StrongPass-2026",
                "password_confirm": "Different-pass-2026",
            },
            format="json",
        )
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(CafeEmployee.objects.get(
            cafe=self.cafe, user__phone="09121112233"
        ).is_active)

    def test_accept_invite_for_existing_account_requires_credentials(self):
        existing = User.objects.create_user(
            username="existing_barista",
            phone="09121112255",
            password="Existing-pass-2026",
        )
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-employee-list"),
            {"phone": "09121112255", "role": CafeEmployee.Role.ACCOUNTANT},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        token = created.data["invitation_token"]
        sms = SmsMessage.objects.get(phone="09121112255")
        self.assertIn(CafeEmployee.Role.ACCOUNTANT.label, sms.body)
        self.assertIn(f"{settings.FRONTEND_BASE_URL}/invite/{token}", sms.body)
        membership = CafeEmployee.objects.get(cafe=self.cafe, user=existing)
        self.assertFalse(membership.is_active)

        self.client.force_authenticate(user=None)
        url = reverse("cafe-employee-invite-accept")
        without_password = self.client.post(
            url, {"token": token, "username": "existing_barista"}, format="json"
        )
        self.assertEqual(without_password.status_code, status.HTTP_400_BAD_REQUEST)
        wrong_password = self.client.post(
            url,
            {"token": token, "username": "existing_barista", "password": "Wrong-pass-2026"},
            format="json",
        )
        self.assertEqual(wrong_password.status_code, status.HTTP_400_BAD_REQUEST)
        wrong_identifier = self.client.post(
            url,
            {"token": token, "username": "outsider", "password": "Existing-pass-2026"},
            format="json",
        )
        self.assertEqual(wrong_identifier.status_code, status.HTTP_400_BAD_REQUEST)
        accepted = self.client.post(
            url,
            {"token": token, "username": "09121112255", "password": "Existing-pass-2026"},
            format="json",
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        existing.refresh_from_db()
        membership.refresh_from_db()
        self.assertTrue(membership.is_active)
        self.assertEqual(membership.role, CafeEmployee.Role.ACCOUNTANT)
        self.assertTrue(existing.check_password("Existing-pass-2026"))
        self.assertEqual(accepted.data["cafe"]["role"], CafeEmployee.Role.ACCOUNTANT)

    def test_resend_invitation_revokes_old_token(self):
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-employee-list"),
            {"phone": "09121112244"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        membership_id = created.data["id"]
        old_token = created.data["invitation_token"]
        resent = self.client.post(
            self.url("cafe-employee-resend-invite", pk=membership_id)
        )
        self.assertEqual(resent.status_code, status.HTTP_200_OK)
        self.assertNotEqual(resent.data["invitation_token"], old_token)
        new_token = resent.data["invitation_token"]
        self.assertEqual(
            resent.data["invitation_link"],
            f"{settings.FRONTEND_BASE_URL}/invite/{new_token}",
        )
        messages = SmsMessage.objects.filter(phone="09121112244")
        self.assertEqual(messages.count(), 2)
        self.assertIn(
            f"{settings.FRONTEND_BASE_URL}/invite/{new_token}",
            messages.order_by("-id").first().body,
        )
        self.client.force_authenticate(user=None)
        old = self.client.post(
            reverse("cafe-employee-invite-accept"),
            {"token": old_token, "username": "new_user", "password": "StrongPass-2026"},
            format="json",
        )
        self.assertEqual(old.status_code, status.HTTP_400_BAD_REQUEST)

    def test_removing_employee_deactivates_and_revokes_sessions(self):
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
        from rest_framework_simplejwt.tokens import RefreshToken

        self.staff_membership.role = CafeEmployee.Role.CASHIER
        self.staff_membership.save(update_fields=["role"])
        RefreshToken.for_user(self.staff)
        self.authenticate(self.manager)
        response = self.client.delete(
            self.url("cafe-employee-detail", pk=self.staff_membership.pk)
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.staff_membership.refresh_from_db()
        self.assertFalse(self.staff_membership.is_active)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__user=self.staff).exists()
        )
        self.assertTrue(
            self.staff_membership.activities.filter(
                action="removed", actor=self.manager
            ).exists()
        )
        reactivated = self.client.patch(
            self.url("cafe-employee-detail", pk=self.staff_membership.pk),
            {"is_active": True},
            format="json",
        )
        self.assertEqual(reactivated.status_code, status.HTTP_200_OK)
        self.staff_membership.refresh_from_db()
        self.assertTrue(self.staff_membership.is_active)

    def test_revoke_sessions_and_activity_list_manager_only(self):
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
        from rest_framework_simplejwt.tokens import RefreshToken

        RefreshToken.for_user(self.staff)
        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-employee-revoke-sessions", pk=self.staff_membership.pk)
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data["revoked"], 1)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__user=self.staff).exists()
        )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-employee-activity")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.manager)
        activities = self.client.get(
            self.url("cafe-employee-activity"),
            {"employeeId": self.staff_membership.pk},
        )
        self.assertEqual(activities.status_code, status.HTTP_200_OK)
        rows = (
            activities.data["results"]
            if isinstance(activities.data, dict)
            else activities.data
        )
        self.assertEqual(rows[0]["action"], "sessions_revoked")
        self.assertEqual(rows[0]["actor_username"], "cafe_manager")

    def test_revoke_sessions_invalidates_active_access_tokens_immediately(self):
        from apps.accounts.views import build_token_payload

        payload = build_token_payload(self.staff)
        old_access = payload["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(
            self.client.get(reverse("auth-me")).status_code, status.HTTP_200_OK
        )

        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-employee-revoke-sessions", pk=self.staff_membership.pk)
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.staff.refresh_from_db()
        self.assertIsNotNone(self.staff.tokens_revoked_at)

        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        rejected = self.client.get(reverse("auth-me"))
        self.assertEqual(rejected.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials()
        fresh_login = self.client.post(
            reverse("auth-login"),
            {"username": "cafe_staff", "password": "Staff-pass-2026"},
            format="json",
        )
        self.assertEqual(fresh_login.status_code, status.HTTP_200_OK)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {fresh_login.data['access']}"
        )
        accepted = self.client.get(reverse("auth-me"))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)

    def test_revoked_check_handles_tokens_without_iat_us_and_corrupt_claim(self):
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(self.staff)
        iat = int(refresh["iat"])
        legacy_access = str(refresh.access_token)

        # A token without iat_us issued in the same second as the revocation
        # (i.e. a fresh login) must stay valid.
        self.staff.tokens_revoked_at = datetime.fromtimestamp(
            iat, tz=dt_timezone.utc
        ) + timedelta(milliseconds=500)
        self.staff.save(update_fields=["tokens_revoked_at"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {legacy_access}")
        self.assertEqual(
            self.client.get(reverse("auth-me")).status_code,
            status.HTTP_200_OK,
        )

        # A token issued in an earlier second than the revocation is rejected.
        self.staff.tokens_revoked_at = datetime.fromtimestamp(
            iat + 1, tz=dt_timezone.utc
        )
        self.staff.save(update_fields=["tokens_revoked_at"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {legacy_access}")
        self.assertEqual(
            self.client.get(reverse("auth-me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        corrupt_refresh = RefreshToken.for_user(self.staff)
        corrupt_refresh["iat_us"] = "not-an-integer"
        corrupt_access = str(corrupt_refresh.access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {corrupt_access}")
        corrupt = self.client.get(reverse("auth-me"))
        self.assertEqual(corrupt.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_role_matrix_for_sensitive_reads_and_writes(self):
        cashier = User.objects.create_user(
            username="cafe_cashier_matrix", password="Cashier-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=cashier, role=CafeEmployee.Role.CASHIER
        )
        CafeShift.objects.create(
            cafe=self.cafe,
            cashier=cashier,
            opening_cash=Decimal("0.00"),
            started_at=timezone.now(),
        )
        accountant = User.objects.create_user(
            username="cafe_accountant_matrix", password="Accountant-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=accountant, role=CafeEmployee.Role.ACCOUNTANT
        )
        self.authenticate(cashier)
        self.assertEqual(
            self.client.get(self.url("cafe-expense-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-report-sales")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-dashboard")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-invoice-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-shift-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-employee-detail", pk=self.staff_membership.pk),
                {"role": CafeEmployee.Role.MANAGER},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(accountant)
        self.assertEqual(
            self.client.get(self.url("cafe-expense-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-report-sales")).status_code,
            status.HTTP_200_OK,
        )

    def test_employee_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_membership = CafeEmployee.objects.create(
            cafe=other_cafe, user=self.outsider
        )
        self.authenticate(self.manager)

        response = self.client.get(
            self.url("cafe-employee-detail", pk=other_membership.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_database_rejects_duplicate_membership(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CafeEmployee.objects.create(cafe=self.cafe, user=self.staff)


class TableTests(CafeApiTestCase):
    def test_manager_creates_table(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-table-list"),
            {"table_number": "1", "name": "تراس", "capacity": 4},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        table = CafeTable.objects.get(cafe=self.cafe, table_number="1")
        self.assertEqual(response.data["id"], table.id)
        self.assertEqual(response.data["qr_token"], str(table.qr_token))
        self.assertTrue(table.is_active)

    def test_qr_token_cannot_be_chosen(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-table-list"),
            {"table_number": "1", "qr_token": "00000000-0000-0000-0000-000000000000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(
            response.data["qr_token"], "00000000-0000-0000-0000-000000000000"
        )

    def test_duplicate_table_number_is_rejected(self):
        CafeTable.objects.create(cafe=self.cafe, table_number="1")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-table-list"), {"table_number": "1"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("table_number", response.data)

    def test_same_number_in_another_cafe_is_allowed(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeTable.objects.create(cafe=other_cafe, table_number="1")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-table-list"), {"table_number": "1"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_table_list_shows_only_this_cafe_sorted_by_number(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeTable.objects.create(cafe=other_cafe, table_number="1")
        second_table = CafeTable.objects.create(cafe=self.cafe, table_number="2")
        first_table = CafeTable.objects.create(cafe=self.cafe, table_number="1")
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-table-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [first_table.id, second_table.id],
        )

    def test_manager_edits_table(self):
        table = CafeTable.objects.create(cafe=self.cafe, table_number="1")
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-table-detail", pk=table.pk),
            {"capacity": 6, "is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        table.refresh_from_db()
        self.assertEqual(table.capacity, 6)
        self.assertFalse(table.is_active)

    def test_deleting_a_table_deactivates_it(self):
        table = CafeTable.objects.create(cafe=self.cafe, table_number="1")
        self.authenticate(self.manager)

        response = self.client.delete(self.url("cafe-table-detail", pk=table.pk))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        table.refresh_from_db()
        self.assertFalse(table.is_active)

    def test_table_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_table = CafeTable.objects.create(cafe=other_cafe, table_number="1")
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-table-detail", pk=other_table.pk))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_database_rejects_duplicate_table_number(self):
        CafeTable.objects.create(cafe=self.cafe, table_number="1")

        with self.assertRaises(IntegrityError), transaction.atomic():
            CafeTable.objects.create(cafe=self.cafe, table_number="1")


class PartnershipRequestSubmissionTests(CafeApiTestCase):
    url = reverse("cafe-partnership-request-create")
    me_url = reverse("cafe-partnership-request-me")
    payload = {
        "cafe_name": "کافه کوهستان",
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
        self.assertFalse(CafePartnershipRequest.objects.exists())

    def test_registered_user_submits_request(self):
        self.assertEqual(self.applicant.role, User.Role.USER)

        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        partnership_request = CafePartnershipRequest.objects.get()
        self.assertEqual(response.data["request_id"], partnership_request.id)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(partnership_request.applicant, self.applicant)
        self.assertEqual(
            partnership_request.status, CafePartnershipRequest.Status.PENDING
        )
        self.assertIsNone(partnership_request.cafe)
        self.assertIsNone(partnership_request.reviewed_by)

    def test_submission_does_not_create_a_cafe(self):
        self.submit()

        self.assertFalse(Cafe.objects.filter(name="کافه کوهستان").exists())

    def test_phone_is_normalized(self):
        response = self.submit(phone="+98 ۹۱۲ ۱۲۳ ۴۵۶۷")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CafePartnershipRequest.objects.get().phone, "09121234567")

    def test_phone_different_from_account_still_links_the_applicant(self):
        response = self.submit(phone="09351234567")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(CafePartnershipRequest.objects.get().applicant, self.applicant)

    def test_invalid_phone_is_rejected(self):
        response = self.submit(phone="12345")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)
        self.assertFalse(CafePartnershipRequest.objects.exists())

    def test_incomplete_fields_are_rejected(self):
        for field, value in [
            ("cafe_name", " "),
            ("manager_full_name", "س"),
            ("city", " "),
        ]:
            with self.subTest(field=field):
                response = self.submit(**{field: value})

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assertFalse(CafePartnershipRequest.objects.exists())

    def test_duplicate_pending_request_is_rejected(self):
        first = self.submit()
        second = self.submit()

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CafePartnershipRequest.objects.count(), 1)

    def test_rejected_request_allows_a_new_submission(self):
        rejected = CafePartnershipRequest.objects.create(
            cafe_name="کافه قدیمی",
            manager_full_name="سارا محمدی",
            phone="09121234567",
            city="تهران",
            applicant=self.applicant,
            status=CafePartnershipRequest.Status.REJECTED,
            reviewed_by=self.outsider,
            reviewed_at=timezone.now(),
        )
        self.assertTrue(rejected.pk)

        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(CafePartnershipRequest.objects.count(), 2)

    def test_me_returns_only_the_callers_latest_request(self):
        other = User.objects.create_user(
            username="other_applicant",
            password="Other-pass-2026",
            phone="09350000000",
        )
        CafePartnershipRequest.objects.create(
            cafe_name="کافه دیگر",
            manager_full_name="علی رضایی",
            phone="09350000000",
            city="اصفهان",
            applicant=other,
        )
        CafePartnershipRequest.objects.create(
            cafe_name="کافه قبلی",
            manager_full_name="سارا محمدی",
            phone="09121234567",
            city="تهران",
            applicant=self.applicant,
            status=CafePartnershipRequest.Status.REJECTED,
            reviewed_by=self.outsider,
            reviewed_at=timezone.now() - timedelta(days=1),
        )
        latest = self.submit()
        latest_request = CafePartnershipRequest.objects.get(pk=latest.data["request_id"])

        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["has_request"])
        self.assertEqual(response.data["request"]["id"], latest_request.id)
        self.assertEqual(response.data["request"]["applicant"], "applicant_user")
        self.assertNotEqual(response.data["request"]["cafe_name"], "کافه دیگر")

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


class PartnershipRequestAdminTests(CafeApiTestCase):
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
        self.partnership_request = CafePartnershipRequest.objects.create(
            cafe_name="کافه کوهستان",
            manager_full_name="سارا محمدی",
            phone="09121234567",
            city="تهران",
        )

    def list_requests(self, **params):
        return self.client.get(
            reverse("admin-cafe-partnership-request-list"), params
        )

    def approve(self, **payload):
        return self.client.post(
            reverse(
                "admin-cafe-partnership-request-approve",
                args=[self.partnership_request.id],
            ),
            payload,
            format="json",
        )

    def reject(self, **payload):
        return self.client.post(
            reverse(
                "admin-cafe-partnership-request-reject",
                args=[self.partnership_request.id],
            ),
            payload,
            format="json",
        )

    def assert_still_pending(self):
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.PENDING
        )
        self.assertFalse(Cafe.objects.filter(name="کافه کوهستان").exists())

    def test_anonymous_and_non_staff_users_are_rejected(self):
        anonymous = self.list_requests()
        self.authenticate(self.outsider)
        forbidden = self.list_requests()

        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_lists_requests_with_status_filter_and_search(self):
        rejected = CafePartnershipRequest.objects.create(
            cafe_name="کافه دشت",
            manager_full_name="علی رضایی",
            phone="09351234567",
            city="اصفهان",
            status=CafePartnershipRequest.Status.REJECTED,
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
                "admin-cafe-partnership-request-detail",
                args=[self.partnership_request.id],
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cafe_name"], "کافه کوهستان")
        self.assertEqual(response.data["status"], "pending")
        self.assertIsNone(response.data["reviewed_by"])

    def test_approval_creates_active_cafe_with_manager_membership(self):
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        cafe = self.partnership_request.cafe
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.APPROVED
        )
        self.assertEqual(self.partnership_request.reviewed_by, self.admin_user)
        self.assertIsNotNone(self.partnership_request.reviewed_at)
        self.assertEqual(self.partnership_request.decision_reason, "")
        self.assertEqual(cafe.name, "کافه کوهستان")
        self.assertEqual(cafe.city, "تهران")
        self.assertEqual(cafe.status, "active")
        self.assertEqual(cafe.slug, "کافه-کوهستان")
        membership = CafeEmployee.objects.get(user=self.applicant)
        self.assertEqual(membership.cafe, cafe)
        self.assertEqual(membership.role, CafeEmployee.Role.MANAGER)
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["cafe"], cafe.id)
        self.assertEqual(response.data["reviewed_by"], "platform_admin")

    def test_approved_manager_can_open_the_workspace(self):
        self.authenticate(self.admin_user)
        self.approve()
        self.partnership_request.refresh_from_db()

        self.authenticate(self.applicant)
        response = self.client.get(
            reverse("cafe-me", kwargs={"cafe_slug": self.partnership_request.cafe.slug})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "کافه کوهستان")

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
        cafe = self.partnership_request.cafe
        self.assertEqual(cafe.mobile_phone, "09351234567")
        membership = CafeEmployee.objects.get(cafe=cafe)
        self.assertEqual(membership.user, self.applicant)
        self.assertEqual(membership.role, CafeEmployee.Role.MANAGER)

    def test_inactive_applicant_cannot_be_approved(self):
        self.partnership_request.applicant = self.applicant
        self.partnership_request.save(update_fields=["applicant", "updated_at"])
        User.objects.filter(pk=self.applicant.pk).update(is_active=False)
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("applicant", response.data)
        self.assert_still_pending()

    def test_request_cannot_be_decided_twice(self):
        self.authenticate(self.admin_user)
        self.reject()

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.REJECTED
        )
        self.assertFalse(Cafe.objects.filter(name="کافه کوهستان").exists())

    def test_rejection_keeps_request_without_cafe(self):
        self.authenticate(self.admin_user)

        response = self.reject()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.REJECTED
        )
        self.assertIsNone(self.partnership_request.cafe)
        self.assertEqual(self.partnership_request.reviewed_by, self.admin_user)
        self.assertEqual(self.partnership_request.decision_reason, "")
        self.assertFalse(Cafe.objects.filter(name="کافه کوهستان").exists())

    def test_approval_generates_a_unique_slug(self):
        Cafe.objects.create(name="کافه کوهستان", slug="کافه-کوهستان")
        self.authenticate(self.admin_user)

        response = self.approve()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        self.assertEqual(self.partnership_request.cafe.slug, "کافه-کوهستان-2")

    def test_approved_cafe_cannot_be_deleted(self):
        self.authenticate(self.admin_user)
        self.approve()
        self.partnership_request.refresh_from_db()

        with self.assertRaises(ProtectedError):
            self.partnership_request.cafe.delete()

    def test_database_rejects_decision_without_reviewer(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CafePartnershipRequest.objects.filter(
                pk=self.partnership_request.pk
            ).update(status=CafePartnershipRequest.Status.REJECTED)

    def test_django_admin_change_page_has_only_decision_buttons(self):
        self.admin_user.is_superuser = True
        self.admin_user.save(update_fields=["is_superuser"])
        self.client.force_login(self.admin_user)

        response = self.client.get(
            reverse(
                "admin:cafes_cafepartnershiprequest_change",
                args=[self.partnership_request.id],
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, "قبول درخواست")
        self.assertContains(response, "رد درخواست")
        self.assertNotContains(response, 'name="cafe_name"')

    def test_django_admin_approve_view_decides_request(self):
        self.admin_user.is_superuser = True
        self.admin_user.save(update_fields=["is_superuser"])
        self.client.force_login(self.admin_user)

        response = self.client.post(
            reverse(
                "admin:cafes_cafepartnershiprequest_approve",
                args=[self.partnership_request.id],
            )
        )

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.APPROVED
        )

    def test_database_rejects_approval_without_cafe(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CafePartnershipRequest.objects.filter(
                pk=self.partnership_request.pk
            ).update(
                status=CafePartnershipRequest.Status.APPROVED,
                reviewed_by=self.admin_user,
                reviewed_at=timezone.now(),
            )


class CategoryTests(CafeApiTestCase):
    def test_manager_creates_category(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-category-list"),
            {"name": "قهوه گرم", "sort_order": 2},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        category = ProductCategory.objects.get(cafe=self.cafe, name="قهوه گرم")
        self.assertEqual(response.data["id"], category.id)
        self.assertEqual(category.sort_order, 2)
        self.assertTrue(category.is_active)

    def test_duplicate_name_is_rejected(self):
        ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-category-list"), {"name": "قهوه گرم"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)

    def test_same_name_in_another_cafe_is_allowed(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        ProductCategory.objects.create(cafe=other_cafe, name="قهوه گرم")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-category-list"), {"name": "قهوه گرم"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_category_list_shows_only_this_cafe_sorted_by_order(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        ProductCategory.objects.create(cafe=other_cafe, name="قهوه سرد")
        second = ProductCategory.objects.create(
            cafe=self.cafe, name="قهوه گرم", sort_order=2
        )
        first = ProductCategory.objects.create(
            cafe=self.cafe, name="دسر", sort_order=1
        )
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-category-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [first.id, second.id],
        )

    def test_manager_edits_category(self):
        category = ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-category-detail", pk=category.pk),
            {"name": "قهوه گرم و سرد", "is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        category.refresh_from_db()
        self.assertEqual(category.name, "قهوه گرم و سرد")
        self.assertFalse(category.is_active)

    def test_renaming_to_an_existing_name_is_rejected(self):
        ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        category = ProductCategory.objects.create(cafe=self.cafe, name="دسر")
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-category-detail", pk=category.pk),
            {"name": "قهوه گرم"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)
        category.refresh_from_db()
        self.assertEqual(category.name, "دسر")

    def test_empty_category_is_deleted(self):
        category = ProductCategory.objects.create(cafe=self.cafe, name="دسر")
        self.authenticate(self.manager)

        response = self.client.delete(self.url("cafe-category-detail", pk=category.pk))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(ProductCategory.objects.filter(pk=category.pk).exists())

    def test_category_with_products_is_not_deleted(self):
        category = ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        CafeProduct.objects.create(
            cafe=self.cafe, category=category, name="اسپرسو", price=85000
        )
        self.authenticate(self.manager)

        response = self.client.delete(self.url("cafe-category-detail", pk=category.pk))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(ProductCategory.objects.filter(pk=category.pk).exists())

    def test_category_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_category = ProductCategory.objects.create(cafe=other_cafe, name="دسر")
        self.authenticate(self.manager)

        response = self.client.get(
            self.url("cafe-category-detail", pk=other_category.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_cannot_write(self):
        self.authenticate(self.staff)

        response = self.client.post(
            self.url("cafe-category-list"), {"name": "دسر"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_request_is_rejected(self):
        response = self.client.get(self.url("cafe-category-list"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_database_rejects_duplicate_name(self):
        ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")

        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")


class ProductTests(CafeApiTestCase):
    def test_manager_creates_product(self):
        category = ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-list"),
            {"name": "اسپرسو", "category": category.id, "price": "85000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        product = CafeProduct.objects.get(cafe=self.cafe, name="اسپرسو")
        self.assertEqual(response.data["id"], product.id)
        self.assertEqual(response.data["category_name"], "قهوه گرم")
        self.assertEqual(product.price, Decimal("85000.00"))
        self.assertEqual(product.status, CafeProduct.Status.DRAFT)

    def test_product_without_category_is_created(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-list"),
            {"name": "چای", "price": "0"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["category"])
        self.assertIsNone(response.data["category_name"])

    def test_category_of_another_cafe_is_rejected(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_category = ProductCategory.objects.create(cafe=other_cafe, name="دسر")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-list"),
            {"name": "اسپرسو", "category": other_category.id, "price": "85000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category", response.data)
        self.assertFalse(CafeProduct.objects.exists())

    def test_negative_price_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-list"),
            {"name": "اسپرسو", "price": "-1000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", response.data)
        self.assertFalse(CafeProduct.objects.exists())

    def test_unknown_status_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-list"),
            {"name": "اسپرسو", "price": "85000", "status": "sold_out"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_manager_publishes_product(self):
        product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=85000
        )
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-product-detail", pk=product.pk),
            {"status": CafeProduct.Status.PUBLISHED},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(product.status, CafeProduct.Status.PUBLISHED)

    def test_product_list_shows_only_this_cafe(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeProduct.objects.create(cafe=other_cafe, name="چای", price=40000)
        product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=85000
        )
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-product-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]], [product.id]
        )

    def test_product_carries_its_addons(self):
        product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=85000
        )
        addon = Addon.objects.create(cafe=self.cafe, name="شیر", price=15000)
        link = CafeProductAddon.objects.create(cafe_product=product, addon=addon)
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-product-detail", pk=product.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["addons"],
            [
                {
                    "id": link.id,
                    "addon": addon.id,
                    "addon_name": "شیر",
                    "addon_price": "15000.00",
                    "addon_status": "active",
                }
            ],
        )

    def test_deleting_a_product_archives_it(self):
        product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=85000
        )
        self.authenticate(self.manager)

        response = self.client.delete(self.url("cafe-product-detail", pk=product.pk))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        product.refresh_from_db()
        self.assertEqual(product.status, CafeProduct.Status.ARCHIVED)

    def test_product_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_product = CafeProduct.objects.create(
            cafe=other_cafe, name="چای", price=40000
        )
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-product-detail", pk=other_product.pk))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_cannot_write(self):
        self.authenticate(self.staff)

        response = self.client.post(
            self.url("cafe-product-list"),
            {"name": "اسپرسو", "price": "85000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_database_rejects_negative_price(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CafeProduct.objects.create(cafe=self.cafe, name="اسپرسو", price=-1)

    def test_products_follow_sort_order_in_admin_list_and_public_menu(self):
        from apps.cafes.services import public_menu

        category = ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        second = CafeProduct.objects.create(
            cafe=self.cafe,
            category=category,
            name="دوم",
            price=90000,
            status=CafeProduct.Status.PUBLISHED,
            sort_order=2,
        )
        first = CafeProduct.objects.create(
            cafe=self.cafe,
            category=category,
            name="اول",
            price=80000,
            status=CafeProduct.Status.PUBLISHED,
            sort_order=1,
        )
        self.authenticate(self.manager)

        listing = self.client.get(self.url("cafe-product-list"))
        menu = public_menu(self.cafe)

        self.assertEqual(
            [item["id"] for item in listing.data["results"]], [first.id, second.id]
        )
        self.assertEqual(
            [product.id for product in menu["categories"][0].menu_products],
            [first.id, second.id],
        )

        patched = self.client.patch(
            self.url("cafe-product-detail", pk=second.pk),
            {"sort_order": 0},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(patched.data["sort_order"], 0)
        menu = public_menu(self.cafe)
        self.assertEqual(
            [product.id for product in menu["categories"][0].menu_products],
            [second.id, first.id],
        )


class AddonTests(CafeApiTestCase):
    def test_manager_creates_addon(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-addon-list"), {"name": "شیر"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        addon = Addon.objects.get(cafe=self.cafe, name="شیر")
        self.assertEqual(response.data["id"], addon.id)
        self.assertEqual(addon.price, Decimal("0.00"))
        self.assertEqual(addon.status, Addon.Status.ACTIVE)

    def test_manager_creates_addon_with_price(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-addon-list"),
            {"name": "شیر", "price": "15000", "description": "شیر تازه"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["price"], "15000.00")

    def test_negative_price_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-addon-list"),
            {"name": "شیر", "price": "-1000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", response.data)
        self.assertFalse(Addon.objects.exists())

    def test_manager_deactivates_addon(self):
        addon = Addon.objects.create(cafe=self.cafe, name="شیر", price=15000)
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-addon-detail", pk=addon.pk),
            {"status": Addon.Status.INACTIVE},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        addon.refresh_from_db()
        self.assertEqual(addon.status, Addon.Status.INACTIVE)

    def test_addon_list_shows_only_this_cafe(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        Addon.objects.create(cafe=other_cafe, name="عسل")
        addon = Addon.objects.create(cafe=self.cafe, name="شیر")
        self.authenticate(self.staff)

        response = self.client.get(self.url("cafe-addon-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]], [addon.id]
        )

    def test_deleting_an_addon_deactivates_it(self):
        addon = Addon.objects.create(cafe=self.cafe, name="شیر")
        self.authenticate(self.manager)

        response = self.client.delete(self.url("cafe-addon-detail", pk=addon.pk))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        addon.refresh_from_db()
        self.assertEqual(addon.status, Addon.Status.INACTIVE)

    def test_addon_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_addon = Addon.objects.create(cafe=other_cafe, name="عسل")
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-addon-detail", pk=other_addon.pk))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_cannot_write(self):
        self.authenticate(self.staff)

        response = self.client.post(
            self.url("cafe-addon-list"), {"name": "شیر"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_database_rejects_negative_price(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Addon.objects.create(cafe=self.cafe, name="شیر", price=-1)


class ProductAddonLinkTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=85000
        )
        self.addon = Addon.objects.create(cafe=self.cafe, name="شیر", price=15000)

    def test_manager_attaches_addon(self):
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-addon-list", product_pk=self.product.pk),
            {"addon": self.addon.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        link = CafeProductAddon.objects.get(
            cafe_product=self.product, addon=self.addon
        )
        self.assertEqual(response.data["id"], link.id)
        self.assertEqual(response.data["addon_name"], "شیر")
        self.assertEqual(response.data["addon_price"], "15000.00")

    def test_duplicate_link_is_rejected(self):
        CafeProductAddon.objects.create(
            cafe_product=self.product, addon=self.addon
        )
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-addon-list", product_pk=self.product.pk),
            {"addon": self.addon.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("addon", response.data)
        self.assertEqual(CafeProductAddon.objects.count(), 1)

    def test_addon_of_another_cafe_is_rejected(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_addon = Addon.objects.create(cafe=other_cafe, name="عسل")
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-product-addon-list", product_pk=self.product.pk),
            {"addon": other_addon.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("addon", response.data)
        self.assertFalse(CafeProductAddon.objects.exists())

    def test_link_list_shows_only_this_product(self):
        other_product = CafeProduct.objects.create(
            cafe=self.cafe, name="لاته", price=110000
        )
        other_addon = Addon.objects.create(cafe=self.cafe, name="عسل")
        link = CafeProductAddon.objects.create(
            cafe_product=self.product, addon=self.addon
        )
        CafeProductAddon.objects.create(
            cafe_product=other_product, addon=other_addon
        )
        self.authenticate(self.staff)

        response = self.client.get(
            self.url("cafe-product-addon-list", product_pk=self.product.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]], [link.id]
        )

    def test_manager_detaches_addon(self):
        CafeProductAddon.objects.create(
            cafe_product=self.product, addon=self.addon
        )
        self.authenticate(self.manager)

        response = self.client.delete(
            self.url(
                "cafe-product-addon-detail",
                product_pk=self.product.pk,
                addon_pk=self.addon.pk,
            )
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CafeProductAddon.objects.exists())
        self.assertTrue(Addon.objects.filter(pk=self.addon.pk).exists())

    def test_detaching_an_addon_that_is_not_attached_is_not_found(self):
        self.authenticate(self.manager)

        response = self.client.delete(
            self.url(
                "cafe-product-addon-detail",
                product_pk=self.product.pk,
                addon_pk=self.addon.pk,
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_product_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_product = CafeProduct.objects.create(
            cafe=other_cafe, name="چای", price=40000
        )
        self.authenticate(self.manager)

        response = self.client.get(
            self.url("cafe-product-addon-list", product_pk=other_product.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_cannot_write(self):
        self.authenticate(self.staff)

        response = self.client.post(
            self.url("cafe-product-addon-list", product_pk=self.product.pk),
            {"addon": self.addon.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_database_rejects_duplicate_link(self):
        CafeProductAddon.objects.create(
            cafe_product=self.product, addon=self.addon
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            CafeProductAddon.objects.create(
                cafe_product=self.product, addon=self.addon
            )


class PublicMenuTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.hot = ProductCategory.objects.create(
            cafe=self.cafe, name="قهوه گرم", sort_order=1
        )
        self.cold = ProductCategory.objects.create(
            cafe=self.cafe, name="قهوه سرد", sort_order=2
        )
        self.hidden = ProductCategory.objects.create(
            cafe=self.cafe, name="مخفی", is_active=False
        )
        ProductCategory.objects.create(cafe=self.cafe, name="دسر", sort_order=3)
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.hot,
            name="اسپرسو",
            price=85000,
            status=CafeProduct.Status.PUBLISHED,
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.hot,
            name="لاته",
            price=110000,
            status=CafeProduct.Status.UNAVAILABLE,
        )
        CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.hot,
            name="پیش‌نویس",
            price=60000,
            status=CafeProduct.Status.DRAFT,
        )
        CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.hot,
            name="بایگانی",
            price=60000,
            status=CafeProduct.Status.ARCHIVED,
        )
        CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.cold,
            name="آیس لاته",
            price=120000,
            status=CafeProduct.Status.PUBLISHED,
        )
        CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.hidden,
            name="محصول مخفی",
            price=60000,
            status=CafeProduct.Status.PUBLISHED,
        )
        self.tea = CafeProduct.objects.create(
            cafe=self.cafe,
            name="چای",
            price=40000,
            status=CafeProduct.Status.PUBLISHED,
        )
        self.milk = Addon.objects.create(cafe=self.cafe, name="شیر", price=15000)
        self.syrup = Addon.objects.create(
            cafe=self.cafe,
            name="سیروپ",
            price=20000,
            status=Addon.Status.INACTIVE,
        )
        CafeProductAddon.objects.create(cafe_product=self.espresso, addon=self.milk)
        CafeProductAddon.objects.create(cafe_product=self.espresso, addon=self.syrup)
        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)

    def test_anonymous_customer_reads_the_menu(self):
        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cafe"]["slug"], "sample-cafe")
        self.assertEqual(
            [category["name"] for category in response.data["categories"]],
            ["قهوه گرم", "قهوه سرد"],
        )
        self.assertEqual(
            [
                product["name"]
                for product in response.data["categories"][0]["products"]
            ],
            ["اسپرسو", "لاته"],
        )
        self.assertEqual(
            [
                product["name"]
                for product in response.data["categories"][1]["products"]
            ],
            ["آیس لاته"],
        )
        self.assertEqual(
            [product["name"] for product in response.data["uncategorized_products"]],
            ["چای"],
        )

    def test_unavailable_product_is_visible_but_not_orderable(self):
        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        products = {
            product["name"]: product
            for product in response.data["categories"][0]["products"]
        }
        self.assertTrue(products["اسپرسو"]["is_orderable"])
        self.assertFalse(products["لاته"]["is_orderable"])
        self.assertEqual(products["لاته"]["status"], CafeProduct.Status.UNAVAILABLE)

    def test_only_active_addons_are_offered(self):
        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        espresso = response.data["categories"][0]["products"][0]
        self.assertEqual(
            espresso["addons"],
            [
                {
                    "id": self.milk.id,
                    "name": "شیر",
                    "description": "",
                    "price": "15000.00",
                }
            ],
        )

    def test_menu_shows_only_this_cafe(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_category = ProductCategory.objects.create(
            cafe=other_cafe, name="قهوه گرم"
        )
        CafeProduct.objects.create(
            cafe=other_cafe,
            category=other_category,
            name="موکا",
            price=90000,
            status=CafeProduct.Status.PUBLISHED,
        )

        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [
                product["name"]
                for product in response.data["categories"][0]["products"]
            ],
            ["اسپرسو", "لاته"],
        )
        self.assertEqual(
            [product["name"] for product in response.data["uncategorized_products"]],
            ["چای"],
        )

    def test_deactivating_a_category_hides_its_products(self):
        self.hot.is_active = False
        self.hot.save(update_fields=["is_active"])

        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)
        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [category["name"] for category in response.data["categories"]],
            ["قهوه سرد"],
        )
        self.assertEqual(
            [product["name"] for product in response.data["uncategorized_products"]],
            ["چای"],
        )

    def test_inactive_cafe_is_not_found(self):
        self.cafe.status = "suspended"
        self.cafe.save(update_fields=["status"])

        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unknown_cafe_is_not_found(self):
        response = self.client.get(
            reverse("cafe-public-menu", kwargs={"cafe_slug": "no-such-cafe"})
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_manager_saves_shop_contact_fields(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-me"),
            {
                "province": "تهران",
                "address_text": "خیابان ولیعصر، پلاک ۱۰",
                "landline_phone": "02188776655",
                "mobile_phone": "09121234567",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.province, "تهران")
        self.assertEqual(self.cafe.address_text, "خیابان ولیعصر، پلاک ۱۰")
        self.assertEqual(self.cafe.landline_phone, "02188776655")
        self.assertEqual(self.cafe.mobile_phone, "09121234567")

class TableQrTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="7")

    def test_manager_downloads_qr_image(self):
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-table-qr", pk=self.table.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))

    def test_manager_downloads_public_menu_qr_with_saved_background(self):
        self.authenticate(self.manager)
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            qr_background_mode=DigitalMenuSettings.QrBackgroundMode.TRANSPARENT,
            qr_color_mode=DigitalMenuSettings.QrColorMode.BRAND,
        )

        response = self.client.get(self.url("cafe-digital-menu-qr"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(bytes([137, 80, 78, 71])))

    def _qr_colors(self, response):
        from PIL import Image

        image = Image.open(BytesIO(response.content)).convert("RGB")
        return {color for _, color in image.getcolors(maxcolors=image.width * image.height)}

    def test_custom_qr_color_and_background_are_saved_and_rendered(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {
                "qr_color_mode": "custom",
                "qr_custom_color": "#123456",
                "qr_background_mode": "custom",
                "qr_custom_background": "#f5f5f5",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        settings_obj = DigitalMenuSettings.objects.get(cafe=self.cafe)
        self.assertEqual(settings_obj.qr_custom_color, "#123456")
        self.assertEqual(settings_obj.qr_custom_background, "#f5f5f5")
        qr_response = self.client.get(self.url("cafe-digital-menu-qr"))
        colors = self._qr_colors(qr_response)
        self.assertIn((0x12, 0x34, 0x56), colors)
        self.assertIn((0xF5, 0xF5, 0xF5), colors)

    def test_custom_qr_color_must_be_dark_enough(self):
        self.authenticate(self.manager)

        for color in ("#ffffff", "#fff59d"):
            with self.subTest(color=color):
                response = self.client.patch(
                    self.url("cafe-digital-menu-settings"),
                    {"qr_color_mode": "custom", "qr_custom_color": color},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("qr_custom_color", response.data)

    def test_switching_to_custom_rejects_low_contrast_saved_color(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            qr_color_mode=DigitalMenuSettings.QrColorMode.BRAND,
            qr_custom_color="#ffffff",
        )
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"qr_color_mode": "custom"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("qr_custom_color", response.data)

    def test_custom_qr_background_must_be_hex(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"qr_background_mode": "custom", "qr_custom_background": "white"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("qr_custom_background", response.data)

    def test_dark_qr_background_uses_white_modules(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            qr_background_mode=DigitalMenuSettings.QrBackgroundMode.BLACK,
            qr_color_mode=DigitalMenuSettings.QrColorMode.BLACK,
        )
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-digital-menu-qr"))

        colors = self._qr_colors(response)
        self.assertIn((0x17, 0x17, 0x17), colors)
        self.assertIn((255, 255, 255), colors)

    def test_transparent_qr_background_has_alpha(self):
        from PIL import Image

        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            qr_background_mode=DigitalMenuSettings.QrBackgroundMode.TRANSPARENT,
            qr_color_mode=DigitalMenuSettings.QrColorMode.CUSTOM,
            qr_custom_color="#123456",
        )
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-digital-menu-qr"))

        image = Image.open(BytesIO(response.content)).convert("RGBA")
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        self.assertIn((0x12, 0x34, 0x56, 255), set(image.getdata()))

    def test_qr_address_points_at_the_front_end_page(self):
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-table-detail", pk=self.table.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["qr_url"],
            f"{settings.FRONTEND_BASE_URL}/menu/{self.cafe.slug}"
            f"?tableToken={self.table.qr_token}",
        )

    def test_each_table_gets_its_own_token(self):
        other = CafeTable.objects.create(cafe=self.cafe, table_number="8")

        self.assertNotEqual(self.table.qr_token, other.qr_token)

    def test_manager_can_preview_unpublished_menu(self):
        product = CafeProduct.objects.create(
            cafe=self.cafe,
            name="اسپرسو پیش‌نویس",
            price=80000,
            status=CafeProduct.Status.PUBLISHED,
        )
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-digital-menu-preview"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["uncategorized_products"][0]["name"],
            product.name,
        )

    def test_manager_updates_digital_menu_settings(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {
                "theme": "editorial",
                "appearance": "dark",
                "show_images": True,
                "ordering_enabled": True,
                "is_published": True,
                "qr_mode": "per_table",
                "complementary_color": "#c9a66b",
                "qr_background_mode": "transparent",
                "qr_custom_background": "#ffffff",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["theme"], "editorial")
        self.assertTrue(response.data["show_images"])
        self.assertTrue(response.data["is_published"])
        self.assertEqual(response.data["complementary_color"], "#c9a66b")
        self.assertEqual(response.data["qr_background_mode"], "transparent")

    def test_public_order_waits_for_cashier_approval(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            is_published=True,
            ordering_enabled=True,
            qr_mode=DigitalMenuSettings.QrMode.SINGLE,
            require_table_number=True,
        )
        product = CafeProduct.objects.create(
            cafe=self.cafe,
            name="اسپرسو",
            price=80000,
            status=CafeProduct.Status.PUBLISHED,
        )
        publish_digital_menu(self.cafe, user=self.manager)

        response = self.client.post(
            reverse("cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}),
            {
                "table_number": "7",
                "items": [{"cafe_product": product.pk, "quantity": 2}],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "pending_approval")
        self.assertEqual(response.data["payment_status"], "unpaid")
        self.assertEqual(response.data["total_price"], "160000.00")
        self.assertEqual(response.data["table"]["table_number"], "7")

    def test_per_table_public_order_uses_qr_token(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            is_published=True,
            ordering_enabled=True,
            qr_mode=DigitalMenuSettings.QrMode.PER_TABLE,
            require_table_number=False,
        )
        product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=80000,
            status=CafeProduct.Status.PUBLISHED,
        )
        publish_digital_menu(self.cafe, user=self.manager)
        response = self.client.post(
            reverse("cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}),
            {"table_token": str(self.table.qr_token), "items": [{"cafe_product": product.pk, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["table"]["table_number"], "7")
        self.assertEqual(response.data["status"], "pending_approval")

    def test_public_order_rejects_unknown_table(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            is_published=True,
            ordering_enabled=True,
            qr_mode=DigitalMenuSettings.QrMode.SINGLE,
            require_table_number=True,
        )
        product = CafeProduct.objects.create(
            cafe=self.cafe, name="اسپرسو", price=80000,
            status=CafeProduct.Status.PUBLISHED,
        )
        publish_digital_menu(self.cafe, user=self.manager)
        response = self.client.post(
            reverse("cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}),
            {"table_number": "999", "items": [{"cafe_product": product.pk, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cashier_can_accept_online_order(self):
        order = CafeOrder.objects.create(
            cafe=self.cafe,
            table=self.table,
            session_token=uuid4(),
            order_number="CF-CASHIER-1",
            subtotal=Decimal("0.00"),
            total_price=Decimal("0.00"),
        )
        self.staff_membership.role = CafeEmployee.Role.CASHIER
        self.staff_membership.save(update_fields=["role"])
        shift = CafeShift.objects.create(
            cafe=self.cafe,
            cashier=self.staff,
            opening_cash=Decimal("0.00"),
            started_at=timezone.now(),
        )
        self.authenticate(self.staff)

        response = self.client.post(self.url("cafe-order-accept", pk=order.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["order"]["status"], "registered")
        self.assertEqual(response.data["status"], "pending_payment")
        order.refresh_from_db()
        self.assertEqual(order.shift_id, shift.id)

    def test_guest_opens_the_menu_from_the_token(self):
        category = ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        CafeProduct.objects.create(
            cafe=self.cafe,
            category=category,
            name="اسپرسو",
            price=80000,
            status=CafeProduct.Status.PUBLISHED,
        )

        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)
        response = self.client.get(
            reverse("cafe-table-qr-menu", kwargs={"qr_token": self.table.qr_token})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cafe"]["slug"], self.cafe.slug)
        self.assertEqual(response.data["table"]["table_number"], "7")
        self.assertEqual(
            response.data["categories"][0]["products"][0]["name"], "اسپرسو"
        )

    def test_inactive_table_token_is_rejected(self):
        self.table.is_active = False
        self.table.save(update_fields=["is_active"])

        response = self.client.get(
            reverse("cafe-table-qr-menu", kwargs={"qr_token": self.table.qr_token})
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inactive_cafe_token_is_rejected(self):
        self.cafe.status = Cafe.Status.SUSPENDED
        self.cafe.save(update_fields=["status"])

        response = self.client.get(
            reverse("cafe-table-qr-menu", kwargs={"qr_token": self.table.qr_token})
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_token_is_rejected(self):
        response = self.client.get(
            reverse("cafe-table-qr-menu", kwargs={"qr_token": uuid4()})
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rotating_the_token_stops_the_old_qr(self):
        self.authenticate(self.manager)
        old_token = self.table.qr_token

        response = self.client.post(self.url("cafe-table-qr-rotate", pk=self.table.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.table.refresh_from_db()
        self.assertNotEqual(self.table.qr_token, old_token)
        self.assertEqual(response.data["qr_token"], str(self.table.qr_token))
        old_response = self.client.get(
            reverse("cafe-table-qr-menu", kwargs={"qr_token": old_token})
        )
        self.assertEqual(old_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_employee_cannot_rotate_the_token(self):
        self.authenticate(self.staff)

        response = self.client.post(self.url("cafe-table-qr-rotate", pk=self.table.pk))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_table_of_another_cafe_is_not_reachable(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_table = CafeTable.objects.create(cafe=other_cafe, table_number="1")
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-table-qr", pk=other_table.pk))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)



class CartOrderTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="7")
        category = ProductCategory.objects.create(cafe=self.cafe, name="قهوه گرم")
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=category,
            name="اسپرسو",
            price=Decimal("80000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=category,
            name="لاته",
            price=Decimal("95000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.milk = Addon.objects.create(
            cafe=self.cafe, name="شیر بادام", price=Decimal("15000")
        )
        CafeProductAddon.objects.create(cafe_product=self.espresso, addon=self.milk)
        publish_digital_menu(self.cafe, user=self.manager)

    def table_url(self, name, **kwargs):
        return reverse(name, kwargs={"qr_token": self.table.qr_token, **kwargs})

    def start_cart(self):
        response = self.client.post(self.table_url("cafe-table-cart"))

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["session_token"]

    def add_item(self, session_token, product=None, quantity=1, addon_ids=None):
        return self.client.post(
            self.table_url("cafe-table-cart-item-list"),
            {
                "session_token": session_token,
                "cafe_product": (product or self.espresso).pk,
                "quantity": quantity,
                "addon_ids": addon_ids or [],
            },
            format="json",
        )

    def test_guest_gets_a_cart_with_a_session_token(self):
        session_token = self.start_cart()

        self.assertTrue(session_token)

    def test_each_phone_gets_its_own_cart(self):
        first = self.start_cart()
        second = self.start_cart()

        self.assertNotEqual(first, second)

    def test_adding_an_item_prices_product_and_addon(self):
        session_token = self.start_cart()

        response = self.add_item(session_token, addon_ids=[self.milk.pk])

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        item = response.data["items"][0]
        self.assertEqual(item["product_name"], "اسپرسو")
        self.assertEqual(item["unit_price"], "95000.00")
        self.assertEqual(item["addons"][0]["addon_title"], "شیر بادام")
        self.assertEqual(str(response.data["subtotal"]), "95000.00")

    def test_same_product_and_addons_merge_into_one_line(self):
        session_token = self.start_cart()
        self.add_item(session_token, quantity=1, addon_ids=[self.milk.pk])

        response = self.add_item(session_token, quantity=2, addon_ids=[self.milk.pk])

        self.assertEqual(len(response.data["items"]), 1)
        self.assertEqual(response.data["items"][0]["quantity"], 3)

    def test_same_product_with_other_addons_is_a_separate_line(self):
        session_token = self.start_cart()
        self.add_item(session_token, quantity=1, addon_ids=[self.milk.pk])

        response = self.add_item(session_token, quantity=1)

        self.assertEqual(len(response.data["items"]), 2)

    def test_addon_of_another_product_is_rejected(self):
        session_token = self.start_cart()

        response = self.add_item(session_token, product=self.latte, addon_ids=[self.milk.pk])

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unavailable_product_is_rejected(self):
        self.espresso.status = CafeProduct.Status.UNAVAILABLE
        self.espresso.save(update_fields=["status"])
        session_token = self.start_cart()

        response = self.add_item(session_token)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_guest_changes_quantity_and_removes_a_line(self):
        session_token = self.start_cart()
        response = self.add_item(session_token)
        item_id = response.data["items"][0]["id"]

        changed = self.client.patch(
            self.table_url("cafe-table-cart-item-detail", pk=item_id),
            {"session_token": session_token, "quantity": 4},
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)
        self.assertEqual(changed.data["items"][0]["quantity"], 4)

        removed = self.client.delete(
            self.table_url("cafe-table-cart-item-detail", pk=item_id),
            {"session_token": session_token},
            format="json",
        )
        self.assertEqual(removed.status_code, status.HTTP_200_OK)
        self.assertEqual(removed.data["items"], [])

    def test_placing_an_order_snapshots_the_lines(self):
        session_token = self.start_cart()
        self.add_item(session_token, quantity=2, addon_ids=[self.milk.pk])

        response = self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": session_token, "notes": "بدون شکر"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "pending_approval")
        self.assertEqual(response.data["payment_status"], "unpaid")
        self.assertEqual(response.data["total_price"], "190000.00")
        item = response.data["items"][0]
        self.assertEqual(item["product_title"], "اسپرسو")
        self.assertEqual(item["addons"][0]["price"], "15000.00")
        order = CafeOrder.objects.get(order_number=response.data["order_number"])
        self.assertEqual(order.table, self.table)

    def test_empty_cart_cannot_place_an_order(self):
        session_token = self.start_cart()

        response = self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": session_token},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_guest_follows_only_its_own_order(self):
        session_token = self.start_cart()
        self.add_item(session_token)
        order_number = self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": session_token},
            format="json",
        ).data["order_number"]

        response = self.client.get(
            self.table_url("cafe-table-order-detail", order_number=order_number),
            {"session_token": session_token},
        )
        other = self.client.get(
            self.table_url("cafe-table-order-detail", order_number=order_number),
            {"session_token": self.start_cart()},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["order_number"], order_number)
        self.assertEqual(other.status_code, status.HTTP_400_BAD_REQUEST)

    def test_manager_sees_the_orders_of_the_cafe(self):
        session_token = self.start_cart()
        self.add_item(session_token)
        self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": session_token},
            format="json",
        )
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-order-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["table"]["table_number"], "7")

    def test_manager_moves_the_order_forward(self):
        order = self._place_order()
        self.authenticate(self.manager)

        accepted = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        first = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "preparing"},
            format="json",
        )
        second = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "served"},
            format="json",
        )
        skipped = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "registered"},
            format="json",
        )

        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertEqual(accepted.data["order"]["status"], "registered")
        self.assertEqual(accepted.data["status"], "pending_payment")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.data["status"], "served")
        self.assertEqual(skipped.status_code, status.HTTP_400_BAD_REQUEST)

    def _advance_to_served(self, order):
        self.authenticate(self.manager)
        self.client.post(self.url("cafe-order-accept", pk=order.pk))
        self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "preparing"},
            format="json",
        )
        response = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "served"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return order

    def test_unpaid_served_order_can_be_cancelled_and_restores_inventory(self):
        ingredient = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit="gram",
            current_stock=Decimal("100"),
            low_stock_threshold=Decimal("1"),
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.espresso,
            ingredient=ingredient,
            quantity=Decimal("10"),
        )
        order = self._place_order()
        self._advance_to_served(order)
        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("90.000"))

        cancelled = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "cancelled"},
            format="json",
        )

        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data["status"], "cancelled")
        self.assertEqual(cancelled.data["payment_status"], "unpaid")
        order.refresh_from_db()
        self.assertEqual(order.status, CafeOrder.Status.CANCELLED)
        self.assertIsNotNone(order.inventory_returned_at)
        invoice = CafeInvoice.objects.get(order=order)
        self.assertEqual(invoice.status, CafeInvoice.Status.CANCELLED)
        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("100.000"))

    def test_paid_served_order_cannot_be_cancelled(self):
        order = self._place_order()
        self._advance_to_served(order)
        paid = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": True},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)

        blocked = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "cancelled"},
            format="json",
        )

        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("مرجوعی", str(blocked.data))
        order.refresh_from_db()
        self.assertEqual(order.status, CafeOrder.Status.SERVED)
        self.assertEqual(order.payment_status, CafeOrder.PaymentStatus.PAID)

    def test_cashier_can_cancel_unpaid_served_order(self):
        cashier = User.objects.create_user(
            username="served_cashier", password="Cashier-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=cashier, role=CafeEmployee.Role.CASHIER
        )
        CafeShift.objects.create(
            cafe=self.cafe,
            cashier=cashier,
            opening_cash=Decimal("0.00"),
            started_at=timezone.now(),
        )
        order = self._place_order()
        self._advance_to_served(order)
        self.authenticate(cashier)

        cancelled = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "cancelled"},
            format="json",
        )

        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data["status"], "cancelled")

    def test_direct_invoice_void_respects_served_payment_rule(self):
        order = self._place_order()
        self._advance_to_served(order)
        invoice = CafeInvoice.objects.get(order=order)
        voided = self.client.post(
            self.url("cafe-invoice-void", pk=invoice.pk),
            {"reason": "لغو مستقیم"},
            format="json",
        )
        self.assertEqual(voided.status_code, status.HTTP_200_OK)
        self.assertEqual(voided.data["status"], "cancelled")
        order.refresh_from_db()
        self.assertEqual(order.status, CafeOrder.Status.CANCELLED)

        paid_order = self._place_order()
        self._advance_to_served(paid_order)
        paid_invoice = CafeInvoice.objects.get(order=paid_order)
        paid = self.client.post(
            self.url("cafe-order-payment", pk=paid_order.pk),
            {"paid": True},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        blocked = self.client.post(
            self.url("cafe-invoice-void", pk=paid_invoice.pk),
            {"reason": "تلاش برای ابطال"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        paid_invoice.refresh_from_db()
        self.assertEqual(paid_invoice.status, CafeInvoice.Status.PAID)
        paid_order.refresh_from_db()
        self.assertEqual(paid_order.status, CafeOrder.Status.SERVED)

    def test_employee_cannot_change_the_order(self):
        order = self._place_order()
        self.authenticate(self.staff)

        response = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": "preparing"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_accepting_same_order_twice_returns_one_invoice(self):
        order = CafeOrder.objects.create(
            cafe=self.cafe,
            table=self.table,
            session_token=uuid4(),
            order_number="CF-IDEMPOTENT-1",
            subtotal=Decimal("100.00"),
            total_price=Decimal("100.00"),
        )
        self.authenticate(self.manager)

        first = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        second = self.client.post(self.url("cafe-order-accept", pk=order.pk))

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(CafeInvoice.objects.filter(order=order).count(), 1)
        self.assertEqual(first.data["status"], "pending_payment")

    def test_manager_records_the_payment(self):
        order = self._place_order()
        self.authenticate(self.manager)

        self.client.post(self.url("cafe-order-accept", pk=order.pk))
        response = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": True},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["payment_status"], "paid")
        invoice = CafeInvoice.objects.get(order=order)
        self.assertEqual(invoice.status, CafeInvoice.Status.PAID)
        self.assertIsNotNone(invoice.paid_at)

    def test_cancelled_order_takes_no_payment(self):
        order = self._place_order()
        order.status = CafeOrder.Status.CANCELLED
        order.save(update_fields=["status"])
        self.authenticate(self.manager)

        response = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": True},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_order_of_another_cafe_is_not_reachable(self):
        order = self._place_order()
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        CafeEmployee.objects.create(
            cafe=other_cafe, user=self.manager, role=CafeEmployee.Role.MANAGER
        )
        self.authenticate(self.manager)

        response = self.client.get(
            reverse(
                "cafe-order-detail",
                kwargs={"cafe_slug": other_cafe.slug, "pk": order.pk},
            )
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_guest_tracking_without_or_with_invalid_session_token_is_rejected(self):
        order = self._place_order()

        missing = self.client.get(
            self.table_url("cafe-table-order-detail", order_number=order.order_number)
        )
        malformed = self.client.get(
            self.table_url("cafe-table-order-detail", order_number=order.order_number),
            {"session_token": "not-a-uuid"},
        )

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("session_token", missing.data)
        self.assertEqual(malformed.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("session_token", malformed.data)

    def test_removing_cart_item_without_session_token_is_rejected(self):
        session_token = self.start_cart()
        item_id = self.add_item(session_token).data["items"][0]["id"]

        response = self.client.delete(
            self.table_url("cafe-table-cart-item-detail", pk=item_id)
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("session_token", response.data)

    def test_manager_order_list_rejects_invalid_status_filter(self):
        self._place_order()
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-order-list"), {"status": "unknown"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_expired_cart_becomes_abandoned_on_access(self):
        session_token = self.start_cart()
        old_time = timezone.now() - timedelta(hours=3, minutes=1)
        CafeCart.objects.filter(session_token=session_token).update(updated_at=old_time)

        response = self.client.get(
            self.table_url("cafe-table-cart-detail", session_token=session_token)
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        cart = CafeCart.objects.get(session_token=session_token)
        self.assertEqual(cart.status, CafeCart.Status.ABANDONED)

    def test_recent_cart_stays_active_and_refreshes_updated_at(self):
        session_token = self.start_cart()
        two_hours_ago = timezone.now() - timedelta(hours=2)
        CafeCart.objects.filter(session_token=session_token).update(
            updated_at=two_hours_ago
        )

        response = self.add_item(session_token)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        cart = CafeCart.objects.get(session_token=session_token)
        self.assertEqual(cart.status, CafeCart.Status.ACTIVE)
        self.assertGreater(cart.updated_at, two_hours_ago)

    def test_abandon_expired_carts_command_only_marks_old_active_carts(self):
        old_token = self.start_cart()
        fresh_token = self.start_cart()
        converted_token = self.start_cart()
        self.add_item(converted_token)
        self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": converted_token},
            format="json",
        )
        old_time = timezone.now() - timedelta(hours=4)
        CafeCart.objects.filter(
            session_token__in=[old_token, converted_token]
        ).update(updated_at=old_time)

        out = StringIO()
        call_command("abandon_expired_carts", stdout=out)

        self.assertEqual(
            CafeCart.objects.get(session_token=old_token).status,
            CafeCart.Status.ABANDONED,
        )
        self.assertEqual(
            CafeCart.objects.get(session_token=fresh_token).status,
            CafeCart.Status.ACTIVE,
        )
        self.assertEqual(
            CafeCart.objects.get(session_token=converted_token).status,
            CafeCart.Status.CONVERTED,
        )
        self.assertIn("1", out.getvalue())

    @override_settings(CAFE_TABLE_MAX_ACTIVE_CARTS=2)
    def test_table_active_cart_cap_rejects_excess_and_frees_expired(self):
        first = self.start_cart()
        self.start_cart()

        blocked = self.client.post(self.table_url("cafe-table-cart"))
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

        old_time = timezone.now() - timedelta(hours=4)
        CafeCart.objects.filter(session_token=first).update(updated_at=old_time)

        allowed = self.client.post(self.table_url("cafe-table-cart"))
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            CafeCart.objects.get(session_token=first).status,
            CafeCart.Status.ABANDONED,
        )

    def test_guest_read_and_write_throttles_use_separate_buckets(self):
        with patch.dict(
            ScopedRateThrottle.THROTTLE_RATES,
            {"cafe-qr": "1/min", "cafe-qr-write": "5/min"},
        ):
            first_menu = self.client.get(self.table_url("cafe-table-qr-menu"))
            second_menu = self.client.get(self.table_url("cafe-table-qr-menu"))
            cart_write = self.client.post(self.table_url("cafe-table-cart"))

        self.assertEqual(first_menu.status_code, status.HTTP_200_OK)
        self.assertEqual(second_menu.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(cart_write.status_code, status.HTTP_201_CREATED)

    def _place_order(self):
        session_token = self.start_cart()
        self.add_item(session_token)
        response = self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": session_token},
            format="json",
        )
        return CafeOrder.objects.get(order_number=response.data["order_number"])


class CafeRoasteryBuyerTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.cafe.mobile_phone = "09123456789"
        self.cafe.province = "تهران"
        self.cafe.city = "تهران"
        self.cafe.address_text = "خیابان ولیعصر، پلاک ۱۰"
        self.cafe.save()

        self.roastery_owner = User.objects.create_user(
            username="roastery_owner_for_cafe", password="Owner-pass-2026"
        )
        self.roastery = Roastery.objects.create(
            owner=self.roastery_owner,
            name="رستری بهار",
            slug="bahar-roastery",
            status=Roastery.Status.ACTIVE,
        )
        ensure_owner_membership(self.roastery)
        self.product = RoasteryProduct.objects.create(
            roastery=self.roastery,
            name="قهوه کلمبیا",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        self.variant = RoasteryProductVariant.objects.create(
            roastery_product=self.product,
            quantity=1000,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=Decimal("1200000.00"),
            stock_quantity=10,
        )
        self.shipping_method = RoasteryShippingMethod.objects.create(
            roastery=self.roastery,
            name="پیک اختصاصی",
            method_type=RoasteryShippingMethod.MethodType.COURIER,
            shipping_cost=Decimal("50000.00"),
        )

    def add_cart_item(self, quantity=2, cafe=None):
        return self.client.post(
            self.url("cafe-roastery-cart-item-add", cafe=cafe),
            {
                "roastery_product_variant": self.variant.id,
                "quantity": quantity,
            },
            format="json",
        )

    def test_manager_can_manage_cart_items_and_staff_can_only_read(self):
        self.authenticate(self.manager)
        added = self.add_cart_item(quantity=2)
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        self.assertEqual(added.data["cafe"], self.cafe.id)
        item_id = added.data["items"][0]["id"]

        self.authenticate(self.staff)
        listed = self.client.get(self.url("cafe-roastery-cart-list"))
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listed.data["results"]), 1)
        self.assertEqual(listed.data["results"][0]["cafe"], self.cafe.id)

        self.assertEqual(
            self.add_cart_item(quantity=1).status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-roastery-cart-item-detail", pk=item_id),
                {"quantity": 3},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(
                self.url("cafe-roastery-cart-item-detail", pk=item_id)
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        patched = self.client.patch(
            self.url("cafe-roastery-cart-item-detail", pk=item_id),
            {"quantity": 3},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(patched.data["subtotal"]), Decimal("3600000.00"))

        deleted = self.client.delete(
            self.url("cafe-roastery-cart-item-detail", pk=item_id)
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_manager_can_manage_wishlist_and_staff_can_only_read(self):
        self.authenticate(self.manager)
        added = self.client.post(
            self.url("cafe-roastery-wishlist-list"),
            {"roastery_product": self.product.id},
            format="json",
        )
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        self.assertEqual(added.data["product"]["id"], self.product.id)
        self.assertEqual(
            self.client.post(
                self.url("cafe-roastery-wishlist-list"),
                {"roastery_product": self.product.id},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        self.authenticate(self.staff)
        listed = self.client.get(self.url("cafe-roastery-wishlist-list"))
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data["count"], 1)
        self.assertEqual(
            self.client.post(
                self.url("cafe-roastery-wishlist-list"),
                {"roastery_product": self.product.id},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(
                self.url(
                    "cafe-roastery-wishlist-product-detail",
                    product_id=self.product.id,
                )
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        self.assertEqual(
            self.client.delete(
                self.url(
                    "cafe-roastery-wishlist-product-detail",
                    product_id=self.product.id,
                )
            ).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-roastery-wishlist-list")).data["count"], 0
        )

    def test_pickup_order_does_not_require_cafe_address_and_is_free(self):
        self.cafe.province = ""
        self.cafe.city = ""
        self.cafe.address_text = ""
        self.cafe.save()
        pickup = RoasteryShippingMethod.objects.create(
            roastery=self.roastery,
            name="تحویل حضوری",
            method_type=RoasteryShippingMethod.MethodType.PICKUP,
            shipping_cost=Decimal("0.00"),
        )
        self.authenticate(self.manager)
        cart_id = self.add_cart_item(quantity=2).data["id"]

        response = self.client.post(
            self.url("cafe-roastery-order-list"),
            {
                "cart": cart_id,
                "shipping_method": pickup.id,
                "payment_method": "online",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["shipping_method_type"], "pickup")
        self.assertEqual(Decimal(response.data["shipping_cost"]), Decimal("0.00"))
        self.assertEqual(Decimal(response.data["total_price"]), Decimal("2400000.00"))
        self.assertEqual(response.data["province"], "")
        self.assertEqual(response.data["payment_method"], "online")
        self.assertEqual(response.data["payment_status"], "unpaid")

    def test_place_order_uses_cafe_profile_defaults_and_deducts_stock(self):
        self.authenticate(self.manager)
        cart_id = self.add_cart_item(quantity=2).data["id"]

        response = self.client.post(
            self.url("cafe-roastery-order-list"),
            {"cart": cart_id, "shipping_method": self.shipping_method.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["cafe"], self.cafe.id)
        self.assertIsNone(response.data["customer"])
        self.assertEqual(response.data["recipient_name"], self.cafe.name)
        self.assertEqual(response.data["recipient_phone"], "09123456789")
        self.assertEqual(response.data["province"], "تهران")
        self.assertEqual(response.data["city"], "تهران")
        self.assertEqual(response.data["delivery_address"], "خیابان ولیعصر، پلاک ۱۰")
        self.assertEqual(Decimal(response.data["total_price"]), Decimal("2450000.00"))

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 8)
        self.assertEqual(
            RoasteryCart.objects.get(pk=cart_id).status,
            RoasteryCart.Status.CONVERTED,
        )

    def test_place_order_allows_per_order_delivery_overrides(self):
        self.authenticate(self.manager)
        cart_id = self.add_cart_item(quantity=1).data["id"]

        response = self.client.post(
            self.url("cafe-roastery-order-list"),
            {
                "cart": cart_id,
                "shipping_method": self.shipping_method.id,
                "recipient_name": "انبار مرکزی",
                "recipient_phone": "09120001122",
                "province": "البرز",
                "city": "کرج",
                "postal_code": "3149712345",
                "delivery_address": "بلوار طالقانی، پلاک ۵",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["recipient_name"], "انبار مرکزی")
        self.assertEqual(response.data["recipient_phone"], "09120001122")
        self.assertEqual(response.data["province"], "البرز")
        self.assertEqual(response.data["city"], "کرج")
        self.assertEqual(response.data["postal_code"], "3149712345")
        self.assertEqual(response.data["delivery_address"], "بلوار طالقانی، پلاک ۵")

    def test_place_order_rejects_missing_delivery_fields_when_profile_is_blank(self):
        self.cafe.mobile_phone = ""
        self.cafe.province = ""
        self.cafe.city = ""
        self.cafe.address_text = ""
        self.cafe.save()

        self.authenticate(self.manager)
        cart_id = self.add_cart_item(quantity=1).data["id"]

        response = self.client.post(
            self.url("cafe-roastery-order-list"),
            {"cart": cart_id, "shipping_method": self.shipping_method.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        for field in ("recipient_phone", "province", "city", "delivery_address"):
            self.assertIn(field, response.data)

    def test_staff_can_read_orders_but_only_manager_can_place_or_cancel(self):
        self.authenticate(self.manager)
        cart_id = self.add_cart_item(quantity=2).data["id"]
        created = self.client.post(
            self.url("cafe-roastery-order-list"),
            {"cart": cart_id, "shipping_method": self.shipping_method.id},
            format="json",
        )
        order_id = created.data["id"]

        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-roastery-order-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-roastery-order-detail", pk=order_id)
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-roastery-order-list"),
                {"cart": cart_id, "shipping_method": self.shipping_method.id},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-roastery-order-cancel", pk=order_id)
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        cancelled = self.client.post(
            self.url("cafe-roastery-order-cancel", pk=order_id)
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(
            cancelled.data["order_status"],
            RoasteryPurchaseOrder.Status.CANCELLED,
        )
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 10)

    def test_isolation_from_personal_market_other_cafes_and_outsiders(self):
        # Anonymous and outsider access checks
        self.assertEqual(
            self.client.get(self.url("cafe-roastery-cart-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.authenticate(self.outsider)
        self.assertEqual(
            self.client.get(self.url("cafe-roastery-cart-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Create a cafe cart and order as self.manager
        self.authenticate(self.manager)
        cart_resp = self.add_cart_item(quantity=1)
        cart_id = cart_resp.data["id"]
        item_id = cart_resp.data["items"][0]["id"]

        # Personal /market/cart/ must not include the cafe's cart
        personal_carts = self.client.get(reverse("market-cart-list"))
        self.assertEqual(personal_carts.status_code, status.HTTP_200_OK)
        self.assertEqual(personal_carts.data["results"], [])

        # Another cafe managed by the same user cannot see or touch self.cafe's cart
        other_cafe = Cafe.objects.create(
            name="کافه دوم", slug="second-cafe", city="تهران"
        )
        CafeEmployee.objects.create(
            cafe=other_cafe, user=self.manager, role=CafeEmployee.Role.MANAGER
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-roastery-cart-list", cafe=other_cafe)
            ).data["results"],
            [],
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-roastery-cart-item-detail", cafe=other_cafe, pk=item_id),
                {"quantity": 2},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        order_id = self.client.post(
            self.url("cafe-roastery-order-list"),
            {"cart": cart_id, "shipping_method": self.shipping_method.id},
            format="json",
        ).data["id"]

        # Personal /market/orders/ and other cafe must not see the order
        self.assertEqual(
            self.client.get(reverse("market-order-list")).data["results"], []
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-roastery-order-detail", cafe=other_cafe, pk=order_id)
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Roastery workspace sees the cafe order cleanly
        self.authenticate(self.roastery_owner)
        roastery_orders = self.client.get(reverse("roastery-order-list"))
        self.assertEqual(roastery_orders.status_code, status.HTTP_200_OK)
        self.assertEqual(len(roastery_orders.data["results"]), 1)
        self.assertEqual(roastery_orders.data["results"][0]["cafe"], self.cafe.id)
        self.assertIsNone(roastery_orders.data["results"][0]["customer"])

    def test_database_constraints_enforce_buyer_xor_and_active_cafe_cart_uniqueness(self):
        customer = Customer.objects.create(user=self.manager)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RoasteryCart.objects.create(
                    roastery=self.roastery,
                    customer=customer,
                    cafe=self.cafe,
                    created_by_user=self.manager,
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RoasteryCart.objects.create(
                    roastery=self.roastery,
                    customer=None,
                    cafe=None,
                    created_by_user=self.manager,
                )

        RoasteryCart.objects.create(
            roastery=self.roastery,
            cafe=self.cafe,
            created_by_user=self.manager,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RoasteryCart.objects.create(
                    roastery=self.roastery,
                    cafe=self.cafe,
                    created_by_user=self.manager,
                )

        order_fields = dict(
            roastery=self.roastery,
            created_by_user=self.manager,
            order_number="RST-XOR-1",
            recipient_name="گیرنده",
            recipient_phone="09123456789",
            province="تهران",
            city="تهران",
            delivery_address="نشانی",
            shipping_method_name="پیک",
            shipping_cost=Decimal("0.00"),
            subtotal=Decimal("1000.00"),
            total_price=Decimal("1000.00"),
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RoasteryPurchaseOrder.objects.create(
                    customer=customer, cafe=self.cafe, **order_fields
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RoasteryPurchaseOrder.objects.create(
                    customer=None, cafe=None, **{**order_fields, "order_number": "RST-XOR-2"}
                )


class InventoryAndRecipeTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.category = ProductCategory.objects.create(
            cafe=self.cafe, name="نوشیدنی گرم"
        )
        self.product = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="لاته",
            price=Decimal("120000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.plain_product = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="آب معدنی",
            price=Decimal("20000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.addon = Addon.objects.create(
            cafe=self.cafe,
            name="شات اضافه",
            price=Decimal("35000.00"),
        )
        CafeProductAddon.objects.create(cafe_product=self.product, addon=self.addon)
        self.table = CafeTable.objects.create(
            cafe=self.cafe, table_number="1"
        )

    def _place_guest_order(self, *, product=None, quantity=1, addons=None):
        table_cart_url = reverse(
            "cafe-table-cart", kwargs={"qr_token": self.table.qr_token}
        )
        token = self.client.post(table_cart_url).data["session_token"]
        self.client.post(
            reverse(
                "cafe-table-cart-item-list", kwargs={"qr_token": self.table.qr_token}
            ),
            {
                "session_token": token,
                "cafe_product": (product or self.product).id,
                "quantity": quantity,
                "addon_ids": [a.id for a in (addons or [])],
            },
            format="json",
        )
        resp = self.client.post(
            reverse(
                "cafe-table-order-list", kwargs={"qr_token": self.table.qr_token}
            ),
            {"session_token": token},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        return CafeOrder.objects.get(order_number=resp.data["order_number"])

    def test_ingredient_catalog_link_uses_compatible_units_and_recipe_exposes_catalog_item(self):
        from apps.commerce.models import CatalogItem

        coffee_catalog = CatalogItem.objects.create(
            name="دانه قهوه مرجع", base_unit="kilogram", kind=CatalogItem.Kind.INGREDIENT,
        )
        milk_catalog = CatalogItem.objects.create(
            name="شیر مرجع", base_unit="milliliter", kind=CatalogItem.Kind.INGREDIENT,
        )
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-ingredient-list"),
            {"name": "قهوه کیلویی", "unit": Ingredient.Unit.GRAM, "catalog_item": coffee_catalog.pk},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["catalog_item"], coffee_catalog.pk)
        rejected = self.client.post(
            self.url("cafe-ingredient-list"),
            {"name": "شیر گرمی", "unit": Ingredient.Unit.GRAM, "catalog_item": milk_catalog.pk},
            format="json",
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

        ingredient = Ingredient.objects.get(pk=created.data["id"])
        ingredient.average_cost = Decimal("120.0000")
        ingredient.save(update_fields=["average_cost"])
        recipe = ProductRecipeItem.objects.create(
            cafe_product=self.product, ingredient=ingredient, quantity=Decimal("10.000"),
        )
        recipe_response = self.client.get(
            self.url("cafe-product-recipe-list", product_pk=self.product.pk)
        )
        self.assertEqual(recipe_response.status_code, status.HTTP_200_OK)
        rows = recipe_response.data["results"] if isinstance(recipe_response.data, dict) else recipe_response.data
        row = next(r for r in rows if r["id"] == recipe.id)
        self.assertEqual(row["catalog_item_id"], coffee_catalog.pk)
        self.assertEqual(row["catalog_item_name"], "دانه قهوه مرجع")
        self.assertEqual(row["catalog_item_unit"], "kilogram")

        preview = self.client.get(
            self.url("cafe-product-cost-preview", pk=self.product.pk), {"margin": "50"},
        )
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        line = next(l for l in preview.data["lines"] if l["ingredient_id"] == ingredient.pk)
        self.assertEqual(Decimal(str(line["line_cost"])), Decimal("1200.00"))
        self.assertEqual(line["catalog_item_name"], "دانه قهوه مرجع")
        self.assertEqual(line["catalog_item_unit"], "kilogram")

        bad_ingredient = Ingredient.objects.create(
            cafe=self.cafe, name="ماده ناسازگار", unit=Ingredient.Unit.GRAM, catalog_item=milk_catalog,
        )
        bad_recipe = self.client.post(
            self.url("cafe-product-recipe-list", product_pk=self.product.pk),
            {"ingredient": bad_ingredient.pk, "quantity": "5.000"},
            format="json",
        )
        self.assertEqual(bad_recipe.status_code, status.HTTP_400_BAD_REQUEST)

    def test_ingredient_crud_soft_delete_low_stock_filter_and_unit_lock(self):
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-ingredient-list"),
            {
                "name": "دانه قهوه",
                "unit": Ingredient.Unit.GRAM,
                "low_stock_threshold": "100.000",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        ing_id = created.data["id"]
        self.assertTrue(created.data["is_low_stock"])

        # Duplicate name in same cafe rejected
        dup = self.client.post(
            self.url("cafe-ingredient-list"),
            {"name": "دانه قهوه", "unit": Ingredient.Unit.GRAM},
            format="json",
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

        # Staff can read, cannot write
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-ingredient-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-ingredient-list"),
                {"name": "شیر", "unit": Ingredient.Unit.MILLILITER},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Low-stock filter and invalid filter
        self.authenticate(self.manager)
        low_list = self.client.get(
            self.url("cafe-ingredient-list"), {"low_stock": "true"}
        )
        self.assertEqual(len(low_list.data["results"]), 1)
        self.assertEqual(
            self.client.get(
                self.url("cafe-ingredient-list"), {"low_stock": "maybe"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Unit cannot change once a transaction exists
        self.client.post(
            self.url("cafe-inventory-transaction-list"),
            {
                "ingredient": ing_id,
                "transaction_type": InventoryTransaction.TransactionType.PURCHASE,
                "quantity": "500.000",
            },
            format="json",
        )
        unit_change = self.client.patch(
            self.url("cafe-ingredient-detail", pk=ing_id),
            {"unit": Ingredient.Unit.PIECE},
            format="json",
        )
        self.assertEqual(unit_change.status_code, status.HTTP_400_BAD_REQUEST)

        # DELETE soft-deactivates
        deleted = self.client.delete(self.url("cafe-ingredient-detail", pk=ing_id))
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Ingredient.objects.get(pk=ing_id).is_active)
        active_list = self.client.get(
            self.url("cafe-ingredient-list"), {"active": "true"}
        )
        self.assertEqual(active_list.data["results"], [])

    def test_manual_inventory_transactions_and_validation(self):
        coffee = Ingredient.objects.create(
            cafe=self.cafe, name="دانه قهوه", unit=Ingredient.Unit.GRAM
        )
        self.authenticate(self.manager)

        purchase = self.client.post(
            self.url("cafe-inventory-transaction-list"),
            {
                "ingredient": coffee.id,
                "transaction_type": InventoryTransaction.TransactionType.PURCHASE,
                "quantity": "500.000",
                "notes": "خرید هفتگی",
            },
            format="json",
        )
        self.assertEqual(purchase.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(purchase.data["quantity_delta"]), Decimal("500.000"))
        self.assertEqual(Decimal(purchase.data["balance_after"]), Decimal("500.000"))

        waste = self.client.post(
            self.url("cafe-inventory-transaction-list"),
            {
                "ingredient": coffee.id,
                "transaction_type": InventoryTransaction.TransactionType.WASTE,
                "quantity": "50.000",
            },
            format="json",
        )
        self.assertEqual(waste.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(waste.data["quantity_delta"]), Decimal("-50.000"))
        self.assertEqual(Decimal(waste.data["balance_after"]), Decimal("450.000"))

        adjust = self.client.post(
            self.url("cafe-inventory-transaction-list"),
            {
                "ingredient": coffee.id,
                "transaction_type": InventoryTransaction.TransactionType.ADJUSTMENT,
                "quantity": "-20.000",
            },
            format="json",
        )
        self.assertEqual(adjust.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(adjust.data["balance_after"]), Decimal("430.000"))

        # System-only transaction types rejected on manual POST
        for sys_type in (
            InventoryTransaction.TransactionType.ORDER_DEDUCTION,
            InventoryTransaction.TransactionType.ORDER_RETURN,
        ):
            resp = self.client.post(
                self.url("cafe-inventory-transaction-list"),
                {
                    "ingredient": coffee.id,
                    "transaction_type": sys_type,
                    "quantity": "10.000",
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid signs rejected
        self.assertEqual(
            self.client.post(
                self.url("cafe-inventory-transaction-list"),
                {
                    "ingredient": coffee.id,
                    "transaction_type": InventoryTransaction.TransactionType.PURCHASE,
                    "quantity": "0.000",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-inventory-transaction-list"),
                {
                    "ingredient": coffee.id,
                    "transaction_type": InventoryTransaction.TransactionType.ADJUSTMENT,
                    "quantity": "0.000",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Filters on list
        filtered = self.client.get(
            self.url("cafe-inventory-transaction-list"),
            {"ingredient": coffee.id, "type": InventoryTransaction.TransactionType.WASTE},
        )
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered.data["results"]), 1)
        self.assertEqual(
            self.client.get(
                self.url("cafe-inventory-transaction-list"), {"type": "invalid"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_product_and_addon_recipe_crud_and_isolation(self):
        coffee = Ingredient.objects.create(
            cafe=self.cafe, name="دانه قهوه", unit=Ingredient.Unit.GRAM
        )
        other_cafe = Cafe.objects.create(name="کافه دیگر", slug="other-cafe-inv")
        other_ing = Ingredient.objects.create(
            cafe=other_cafe, name="شیر", unit=Ingredient.Unit.MILLILITER
        )

        # Anonymous and outsider rejected
        self.assertEqual(
            self.client.get(
                self.url("cafe-product-recipe-list", product_pk=self.product.id)
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.authenticate(self.outsider)
        self.assertEqual(
            self.client.get(
                self.url("cafe-product-recipe-list", product_pk=self.product.id)
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Manager CRUD on product recipe
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-product-recipe-list", product_pk=self.product.id),
            {"ingredient": coffee.id, "quantity": "18.000"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        recipe_id = created.data["id"]

        # Duplicate and cross-cafe ingredient rejected
        self.assertEqual(
            self.client.post(
                self.url("cafe-product-recipe-list", product_pk=self.product.id),
                {"ingredient": coffee.id, "quantity": "10.000"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-product-recipe-list", product_pk=self.product.id),
                {"ingredient": other_ing.id, "quantity": "10.000"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Patch and delete product recipe
        patched = self.client.patch(
            self.url(
                "cafe-product-recipe-detail",
                product_pk=self.product.id,
                pk=recipe_id,
            ),
            {"quantity": "20.000"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(patched.data["quantity"]), Decimal("20.000"))
        self.assertEqual(
            self.client.delete(
                self.url(
                    "cafe-product-recipe-detail",
                    product_pk=self.product.id,
                    pk=recipe_id,
                )
            ).status_code,
            status.HTTP_204_NO_CONTENT,
        )

        # Addon recipe CRUD
        addon_created = self.client.post(
            self.url("cafe-addon-recipe-list", addon_pk=self.addon.id),
            {"ingredient": coffee.id, "quantity": "9.000"},
            format="json",
        )
        self.assertEqual(addon_created.status_code, status.HTTP_201_CREATED)
        addon_recipe_id = addon_created.data["id"]
        self.assertEqual(
            self.client.delete(
                self.url(
                    "cafe-addon-recipe-detail",
                    addon_pk=self.addon.id,
                    pk=addon_recipe_id,
                )
            ).status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_order_deducts_product_and_addon_recipes_on_preparing_and_returns_on_cancel(
        self,
    ):
        coffee = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            current_stock=Decimal("100.000"),
            low_stock_threshold=Decimal("50.000"),
        )
        milk = Ingredient.objects.create(
            cafe=self.cafe,
            name="شیر",
            unit=Ingredient.Unit.MILLILITER,
            current_stock=Decimal("500.000"),
            low_stock_threshold=Decimal("100.000"),
        )
        coffee_recipe = ProductRecipeItem.objects.create(
            cafe_product=self.product, ingredient=coffee, quantity=Decimal("18.000")
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.product, ingredient=milk, quantity=Decimal("200.000")
        )
        AddonRecipeItem.objects.create(
            addon=self.addon, ingredient=coffee, quantity=Decimal("9.000")
        )

        # Guest places order: 2 × (Latte + Extra Shot) -> no deduction yet while REGISTERED
        order = self._place_guest_order(quantity=2, addons=[self.addon])
        coffee.refresh_from_db()
        milk.refresh_from_db()
        self.assertEqual(coffee.current_stock, Decimal("100.000"))
        self.assertEqual(milk.current_stock, Decimal("500.000"))
        self.assertIsNone(order.inventory_deducted_at)

        # Accept order then move to PREPARING -> deducts (18+9)*2 = 54g coffee, 200*2 = 400ml milk
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.post(
                self.url("cafe-order-accept", pk=order.id)
            ).status_code,
            status.HTTP_200_OK,
        )
        prep = self.client.post(
            self.url("cafe-order-status", pk=order.id),
            {"status": CafeOrder.Status.PREPARING},
            format="json",
        )
        self.assertEqual(prep.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(prep.data["inventory_deducted_at"])
        self.assertIsNone(prep.data["inventory_returned_at"])

        coffee.refresh_from_db()
        milk.refresh_from_db()
        self.assertEqual(coffee.current_stock, Decimal("46.000"))
        self.assertEqual(milk.current_stock, Decimal("100.000"))
        self.assertEqual(
            InventoryTransaction.objects.filter(
                order=order,
                transaction_type=InventoryTransaction.TransactionType.ORDER_DEDUCTION,
            ).count(),
            2,
        )

        # Edit recipe after PREPARING; cancelling must return the exact deducted amounts
        coffee_recipe.quantity = Decimal("25.000")
        coffee_recipe.save()

        cancelled = self.client.post(
            self.url("cafe-order-status", pk=order.id),
            {"status": CafeOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(cancelled.data["inventory_returned_at"])

        coffee.refresh_from_db()
        milk.refresh_from_db()
        self.assertEqual(coffee.current_stock, Decimal("100.000"))
        self.assertEqual(milk.current_stock, Decimal("500.000"))
        self.assertEqual(
            InventoryTransaction.objects.filter(
                order=order,
                transaction_type=InventoryTransaction.TransactionType.ORDER_RETURN,
            ).count(),
            2,
        )

    def test_cancel_registered_order_no_return_and_negative_stock_allowed(self):
        coffee = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            current_stock=Decimal("10.000"),
            low_stock_threshold=Decimal("20.000"),
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.product, ingredient=coffee, quantity=Decimal("18.000")
        )

        # Cancelling a registered order cancels its invoice without touching inventory
        order_one = self._place_guest_order(quantity=1)
        self.authenticate(self.manager)
        accepted = self.client.post(self.url("cafe-order-accept", pk=order_one.id))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        cancelled = self.client.post(
            self.url("cafe-order-status", pk=order_one.id),
            {"status": CafeOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data["status"], CafeOrder.Status.CANCELLED)
        order_one.refresh_from_db()
        coffee.refresh_from_db()
        invoice = CafeInvoice.objects.get(order=order_one)
        self.assertEqual(invoice.status, CafeInvoice.Status.CANCELLED)
        self.assertEqual(order_one.payment_status, CafeOrder.PaymentStatus.UNPAID)
        self.assertIsNone(order_one.inventory_deducted_at)
        self.assertIsNone(order_one.inventory_returned_at)
        self.assertEqual(coffee.current_stock, Decimal("10.000"))

        # Preparing with insufficient stock goes negative and triggers low-stock alert
        self.client.force_authenticate(None)
        order_two = self._place_guest_order(quantity=1)
        self.authenticate(self.manager)
        self.client.post(self.url("cafe-order-accept", pk=order_two.id))
        prep = self.client.post(
            self.url("cafe-order-status", pk=order_two.id),
            {"status": CafeOrder.Status.PREPARING},
            format="json",
        )
        self.assertEqual(prep.status_code, status.HTTP_200_OK)
        coffee.refresh_from_db()
        self.assertEqual(coffee.current_stock, Decimal("-8.000"))
        self.assertTrue(coffee.is_low_stock)

        # Product without recipe prepares cleanly without creating transactions
        self.client.force_authenticate(None)
        order_three = self._place_guest_order(product=self.plain_product, quantity=2)
        self.authenticate(self.manager)
        self.client.post(self.url("cafe-order-accept", pk=order_three.id))
        prep_plain = self.client.post(
            self.url("cafe-order-status", pk=order_three.id),
            {"status": CafeOrder.Status.PREPARING},
            format="json",
        )
        self.assertEqual(prep_plain.status_code, status.HTTP_200_OK)
        self.assertEqual(
            InventoryTransaction.objects.filter(order=order_three).count(), 0
        )

    def test_database_constraints_for_inventory_and_recipes(self):
        coffee = Ingredient.objects.create(
            cafe=self.cafe, name="دانه قهوه", unit=Ingredient.Unit.GRAM
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Ingredient.objects.create(
                    cafe=self.cafe, name="دانه قهوه", unit=Ingredient.Unit.GRAM
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Ingredient.objects.create(
                    cafe=self.cafe,
                    name="شکر",
                    unit=Ingredient.Unit.GRAM,
                    low_stock_threshold=Decimal("-1.000"),
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProductRecipeItem.objects.create(
                    cafe_product=self.product,
                    ingredient=coffee,
                    quantity=Decimal("0.000"),
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AddonRecipeItem.objects.create(
                    addon=self.addon,
                    ingredient=coffee,
                    quantity=Decimal("-5.000"),
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryTransaction.objects.create(
                    cafe=self.cafe,
                    ingredient=coffee,
                    transaction_type=InventoryTransaction.TransactionType.ADJUSTMENT,
                    quantity_delta=Decimal("0.000"),
                    balance_after=Decimal("0.000"),
                )

class ShiftExpenseReportTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.cashier = User.objects.create_user(
            username="cafe_cashier", password="Cashier-pass-2026"
        )
        self.accountant = User.objects.create_user(
            username="cafe_accountant", password="Accountant-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cashier, role=CafeEmployee.Role.CASHIER
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.accountant, role=CafeEmployee.Role.ACCOUNTANT
        )
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="2")
        self.category = ProductCategory.objects.create(
            cafe=self.cafe, name="نوشیدنی گرم"
        )
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="اسپرسو",
            price=Decimal("30000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="لاته",
            price=Decimal("40000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )

    def _order(self, total="60000.00", number=None):
        return CafeOrder.objects.create(
            cafe=self.cafe,
            table=self.table,
            session_token=uuid4(),
            order_number=number or f"CF-{uuid4().hex[:10]}",
            subtotal=Decimal(total),
            total_price=Decimal(total),
        )

    def _accept_and_pay(self, order, method=None, payer=None):
        self.authenticate(payer or self.cashier)
        accepted = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        payload = {"paid": True}
        if method:
            payload["payment_method"] = method
        response = self.client.post(
            self.url("cafe-order-payment", pk=order.pk), payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return CafeInvoice.objects.get(order=order)

    def _invoice(
        self,
        total,
        *,
        method=CafeInvoice.PaymentMethod.CASH,
        paid_at=None,
        shift=None,
        invoice_status=CafeInvoice.Status.PAID,
        product=None,
        quantity=1,
    ):
        amount = Decimal(total)
        order = CafeOrder.objects.create(
            cafe=self.cafe,
            table=self.table,
            session_token=uuid4(),
            order_number=f"CF-{uuid4().hex[:10]}",
            status=CafeOrder.Status.REGISTERED,
            payment_status=(
                CafeOrder.PaymentStatus.PAID
                if invoice_status == CafeInvoice.Status.PAID
                else CafeOrder.PaymentStatus.UNPAID
            ),
            subtotal=amount,
            total_price=amount,
        )
        if product is not None:
            CafeOrderItem.objects.create(
                order=order,
                cafe_product=product,
                product_title=product.name,
                unit_price=product.price,
                quantity=quantity,
                total_price=amount,
            )
        return CafeInvoice.objects.create(
            cafe=self.cafe,
            order=order,
            shift=shift,
            invoice_number=f"RIN-T{uuid4().hex[:10]}",
            status=invoice_status,
            payment_method=method,
            subtotal=amount,
            total_price=amount,
            paid_at=(
                (paid_at or timezone.now())
                if invoice_status == CafeInvoice.Status.PAID
                else None
            ),
        )

    def test_shift_lifecycle_payment_attachment_and_immutability(self):
        # Only manager/cashier may open a shift.
        for user in (self.staff, self.accountant):
            self.authenticate(user)
            denied = self.client.post(
                self.url("cafe-shift-list"),
                {"opening_cash": "100000.00"},
                format="json",
            )
            self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate(self.cashier)
        opened = self.client.post(
            self.url("cafe-shift-list"),
            {"opening_cash": "100000.00", "register_label": "صندوق ۱"},
            format="json",
        )
        self.assertEqual(opened.status_code, status.HTTP_201_CREATED)
        self.assertEqual(opened.data["status"], CafeShift.Status.OPEN)
        self.assertEqual(opened.data["cashier"], self.cashier.id)
        shift_id = opened.data["id"]

        duplicate = self.client.post(
            self.url("cafe-shift-list"), {"opening_cash": "0"}, format="json"
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        current = self.client.get(self.url("cafe-shift-current"))
        self.assertEqual(current.status_code, status.HTTP_200_OK)
        self.assertEqual(current.data["id"], shift_id)

        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-shift-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-shift-current")).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        cash_invoice = self._accept_and_pay(self._order("60000.00"), "cash")
        card_invoice = self._accept_and_pay(self._order("40000.00"), "card")
        self.assertEqual(cash_invoice.shift_id, shift_id)
        self.assertEqual(card_invoice.shift_id, shift_id)
        self.assertEqual(cash_invoice.payment_method, CafeInvoice.PaymentMethod.CASH)
        self.assertEqual(card_invoice.payment_method, CafeInvoice.PaymentMethod.CARD)

        detail = self.client.get(self.url("cafe-shift-detail", pk=shift_id))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)

        self.authenticate(self.cashier)
        closed = self.client.post(
            self.url("cafe-shift-close", pk=shift_id),
            {
                "counted_cash": "155000.00",
                "card_batch_total": "40000.00",
                "card_reference": "BATCH-7",
                "transfer_total": "0.00",
                "notes": "پایان شیفت صبح",
                "declaration": "تأیید صندوق‌دار",
            },
            format="json",
        )
        self.assertEqual(closed.status_code, status.HTTP_200_OK)
        self.assertEqual(closed.data["status"], CafeShift.Status.CLOSED)
        self.assertEqual(Decimal(str(closed.data["expected_cash"])), Decimal("160000.00"))
        self.assertEqual(Decimal(str(closed.data["cash_variance"])), Decimal("-5000.00"))
        self.assertEqual(closed.data["card_reference"], "BATCH-7")
        self.assertEqual(
            Decimal(str(closed.data["payment_summary"]["total_sales"])),
            Decimal("100000.00"),
        )
        self.assertEqual(closed.data["payment_summary"]["invoice_count"], 2)

        reopen_close = self.client.post(
            self.url("cafe-shift-close", pk=shift_id),
            {"counted_cash": "160000.00"},
            format="json",
        )
        self.assertEqual(reopen_close.status_code, status.HTTP_403_FORBIDDEN)

        cashier_finalize = self.client.post(
            self.url("cafe-shift-finalize", pk=shift_id)
        )
        self.assertEqual(cashier_finalize.status_code, status.HTTP_403_FORBIDDEN)

        # A paid invoice inside a closed shift cannot be toggled anymore.
        self.authenticate(self.manager)
        locked_payment = self.client.post(
            self.url("cafe-order-payment", pk=cash_invoice.order_id),
            {"paid": False},
            format="json",
        )
        self.assertEqual(locked_payment.status_code, status.HTTP_400_BAD_REQUEST)

        finalized = self.client.post(self.url("cafe-shift-finalize", pk=shift_id))
        self.assertEqual(finalized.status_code, status.HTTP_200_OK)
        self.assertEqual(finalized.data["status"], CafeShift.Status.FINALIZED)
        self.assertEqual(finalized.data["finalized_by"], self.manager.id)
        again = self.client.post(self.url("cafe-shift-finalize", pk=shift_id))
        self.assertEqual(again.status_code, status.HTTP_400_BAD_REQUEST)

        # With no open shift, manager payment stays unlinked, while cashier is locked out.
        self.authenticate(self.cashier)
        no_shift_order = self._order("20000.00")
        self.assertEqual(
            self.client.post(self.url("cafe-order-accept", pk=no_shift_order.pk)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        unlinked = self._accept_and_pay(no_shift_order, "card", payer=self.manager)
        self.assertIsNone(unlinked.shift_id)

    def test_payment_without_payment_method_defaults_to_cash_and_validates_method(self):
        shift = CafeShift.objects.create(
            cafe=self.cafe,
            cashier=self.cashier,
            opening_cash=Decimal("0.00"),
            started_at=timezone.now(),
        )
        order = self._order("50000.00")
        self.authenticate(self.cashier)
        self.client.post(self.url("cafe-order-accept", pk=order.pk))
        response = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": True},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        invoice = CafeInvoice.objects.get(order=order)
        self.assertEqual(invoice.payment_method, CafeInvoice.PaymentMethod.CASH)
        self.assertEqual(invoice.shift_id, shift.id)

        invalid = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": True, "payment_method": "bitcoin"},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reverting_order_payment_keeps_invoice_shift(self):
        shift = CafeShift.objects.create(
            cafe=self.cafe,
            cashier=self.cashier,
            opening_cash=Decimal("0.00"),
            started_at=timezone.now(),
        )
        order = self._order("50000.00")
        invoice = self._accept_and_pay(order, "cash", payer=self.cashier)
        self.assertEqual(invoice.shift_id, shift.id)

        self.authenticate(self.cashier)
        response = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, CafeInvoice.Status.PENDING_PAYMENT)
        self.assertEqual(invoice.shift_id, shift.id)

    def test_cashier_panel_locked_without_open_shift_and_orders_attach_to_shift(self):
        guest_order = self._order("45000.00")
        rejected_order = self._order("25000.00")
        other_order = self._order("15000.00")

        self.authenticate(self.cashier)
        # Before opening a shift, only current/create on shifts are accessible.
        self.assertEqual(
            self.client.get(self.url("cafe-shift-current")).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        # Reading the order queue is allowed before the shift opens; writes remain locked.
        self.assertEqual(
            self.client.get(self.url("cafe-order-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-order-detail", pk=guest_order.pk)
            ).status_code,
            status.HTTP_200_OK,
        )
        for locked_url in (
            self.url("cafe-invoice-list"),
            self.url("cafe-shift-list"),
        ):
            self.assertEqual(
                self.client.get(locked_url).status_code,
                status.HTTP_403_FORBIDDEN,
            )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-list"), {"notes": "قبل از شیفت"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-order-accept", pk=guest_order.pk)
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Start shift -> panel unlocks and orders/invoices attach to this shift.
        opened = self.client.post(
            self.url("cafe-shift-list"),
            {"opening_cash": "50000.00", "register_label": "صندوق اصلی"},
            format="json",
        )
        self.assertEqual(opened.status_code, status.HTTP_201_CREATED)
        shift_id = opened.data["id"]
        self.assertEqual(
            self.client.get(self.url("cafe-shift-current")).data["id"],
            shift_id,
        )

        accepted = self.client.post(self.url("cafe-order-accept", pk=guest_order.pk))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertEqual(accepted.data["shift"], shift_id)
        guest_order.refresh_from_db()
        self.assertEqual(guest_order.shift_id, shift_id)

        rejected = self.client.post(self.url("cafe-order-reject", pk=rejected_order.pk))
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.assertEqual(rejected.data["shift"], shift_id)
        rejected_order.refresh_from_db()
        self.assertEqual(rejected_order.shift_id, shift_id)

        manual_invoice = self.client.post(
            self.url("cafe-invoice-list"), {"notes": "فاکتور حین شیفت"}, format="json"
        )
        self.assertEqual(manual_invoice.status_code, status.HTTP_201_CREATED)
        self.assertEqual(manual_invoice.data["shift"], shift_id)

        filtered = self.client.get(
            self.url("cafe-order-list"), {"shiftId": shift_id}
        )
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in filtered.data["results"]}
        self.assertEqual(returned_ids, {guest_order.pk, rejected_order.pk})
        self.assertNotIn(other_order.pk, returned_ids)

        # End shift -> all panel read/write access closes immediately.
        closed = self.client.post(
            self.url("cafe-shift-close", pk=shift_id),
            {"counted_cash": "50000.00"},
            format="json",
        )
        self.assertEqual(closed.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get(self.url("cafe-shift-current")).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-order-list")).status_code,
            status.HTTP_200_OK,
        )
        for locked_url in (
            self.url("cafe-invoice-list"),
            self.url("cafe-shift-list"),
            self.url("cafe-shift-detail", pk=shift_id),
        ):
            self.assertEqual(
                self.client.get(locked_url).status_code,
                status.HTTP_403_FORBIDDEN,
            )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-list"), {"notes": "بعد از شیفت"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-order-status", pk=guest_order.pk),
                {"status": CafeOrder.Status.PREPARING},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-order-payment", pk=guest_order.pk),
                {"paid": True},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # A pending invoice left from the closed shift cannot be settled without
        # a new open shift, even by the manager.
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.post(
                self.url("cafe-order-payment", pk=guest_order.pk),
                {"paid": True, "payment_method": "cash"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Starting a new shift unlocks the panel again.
        self.authenticate(self.cashier)
        reopened = self.client.post(
            self.url("cafe-shift-list"),
            {"opening_cash": "20000.00", "register_label": "شیفت دوم"},
            format="json",
        )
        self.assertEqual(reopened.status_code, status.HTTP_201_CREATED)
        new_shift_id = reopened.data["id"]
        self.assertNotEqual(new_shift_id, shift_id)
        self.assertEqual(
            self.client.get(self.url("cafe-order-list")).status_code,
            status.HTTP_200_OK,
        )

        # The unpaid invoice from the closed shift is settled in the new shift
        # and belongs to the new shift, while the order stays with its own shift.
        paid = self.client.post(
            self.url("cafe-order-payment", pk=guest_order.pk),
            {"paid": True, "payment_method": "cash"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        invoice = CafeInvoice.objects.get(order=guest_order)
        self.assertEqual(invoice.status, CafeInvoice.Status.PAID)
        self.assertEqual(invoice.shift_id, new_shift_id)
        guest_order.refresh_from_db()
        self.assertEqual(guest_order.shift_id, shift_id)

        # An unpaid manual invoice from the closed shift can still be voided.
        voided = self.client.post(
            self.url("cafe-invoice-void", pk=manual_invoice.data["id"]),
            {"reason": "باقی‌مانده شیفت قبل"},
            format="json",
        )
        self.assertEqual(voided.status_code, status.HTTP_200_OK)
        self.assertEqual(voided.data["status"], CafeInvoice.Status.CANCELLED)

    def test_expense_categories_and_void_preserving_original(self):
        self.authenticate(self.accountant)
        created_cat = self.client.post(
            self.url("cafe-expense-category-list"),
            {"name": "اجاره"},
            format="json",
        )
        self.assertEqual(created_cat.status_code, status.HTTP_201_CREATED)
        cat_id = created_cat.data["id"]

        duplicate = self.client.post(
            self.url("cafe-expense-category-list"),
            {"name": " اجاره "},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        renamed = self.client.patch(
            self.url("cafe-expense-category-detail", pk=cat_id),
            {"name": "اجاره و شارژ"},
            format="json",
        )
        self.assertEqual(renamed.status_code, status.HTTP_200_OK)
        self.assertEqual(renamed.data["name"], "اجاره و شارژ")

        for user in (self.staff, self.cashier):
            self.authenticate(user)
            denied = self.client.post(
                self.url("cafe-expense-list"),
                {
                    "title": "برق",
                    "amount": "100000.00",
                    "spent_at": timezone.localdate().isoformat(),
                },
                format="json",
            )
            self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        other_cafe = Cafe.objects.create(name="کافه دیگر", slug="other-expense-cafe")
        other_cat = ExpenseCategory.objects.create(cafe=other_cafe, name="دیگر")
        self.authenticate(self.accountant)

        created = self.client.post(
            self.url("cafe-expense-list"),
            {
                "category": cat_id,
                "title": "اجاره ماه",
                "amount": "500000.00",
                "spent_at": timezone.localdate().isoformat(),
                "notes": "پرداخت به مالک",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        expense_id = created.data["id"]
        self.assertEqual(created.data["created_by"], self.accountant.id)
        self.assertEqual(created.data["status"], Expense.Status.ACTIVE)

        zero = self.client.post(
            self.url("cafe-expense-list"),
            {"title": "اشتباه", "amount": "0", "spent_at": "2026-12-01"},
            format="json",
        )
        self.assertEqual(zero.status_code, status.HTTP_400_BAD_REQUEST)

        wrong_category = self.client.post(
            self.url("cafe-expense-list"),
            {"category": other_cat.id, "title": "اشتباه", "amount": "1000.00"},
            format="json",
        )
        self.assertEqual(wrong_category.status_code, status.HTTP_400_BAD_REQUEST)

        self.authenticate(self.manager)
        edited = self.client.patch(
            self.url("cafe-expense-detail", pk=expense_id),
            {"amount": "550000.00", "title": "اجاره ماه جدید"},
            format="json",
        )
        self.assertEqual(edited.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(edited.data["amount"])), Decimal("550000.00"))

        self.authenticate(self.accountant)
        voided = self.client.post(self.url("cafe-expense-void", pk=expense_id))
        self.assertEqual(voided.status_code, status.HTTP_200_OK)
        self.assertEqual(voided.data["status"], Expense.Status.VOIDED)
        self.assertEqual(voided.data["voided_by"], self.accountant.id)
        self.assertIsNotNone(voided.data["voided_at"])

        patch_voided = self.client.patch(
            self.url("cafe-expense-detail", pk=expense_id),
            {"amount": "1.00"},
            format="json",
        )
        self.assertEqual(patch_voided.status_code, status.HTTP_400_BAD_REQUEST)
        void_again = self.client.post(self.url("cafe-expense-void", pk=expense_id))
        self.assertEqual(void_again.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Expense.objects.filter(pk=expense_id).exists())

        deleted_cat = self.client.delete(
            self.url("cafe-expense-category-detail", pk=cat_id)
        )
        self.assertEqual(deleted_cat.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(ExpenseCategory.objects.get(pk=cat_id).is_active)
        active_cats = self.client.get(
            self.url("cafe-expense-category-list"), {"active": "true"}
        )
        self.assertEqual(active_cats.data["results"], [])

    def test_reports_use_cafe_timezone_for_ranges_and_buckets(self):
        from zoneinfo import ZoneInfo

        CafeOperationalSettings.objects.update_or_create(
            cafe=self.cafe, defaults={"timezone": "America/New_York"}
        )
        # 22:30 UTC is 17:30 in New York on Jan 15, but already 02:00 on Jan 16
        # in Tehran; the old server-timezone logic would miss this invoice.
        paid_at = datetime(2026, 1, 15, 22, 30, tzinfo=dt_timezone.utc)
        self._invoice("42000.00", paid_at=paid_at)
        self.authenticate(self.manager)
        response = self.client.get(
            self.url("cafe-report-sales"),
            {"from": "2026-01-15", "to": "2026-01-16", "groupBy": "day"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(str(response.data["revenue"])), Decimal("42000.00")
        )
        self.assertEqual(response.data["buckets"][0]["period"], "2026-01-15")
        next_day = self.client.get(
            self.url("cafe-report-sales"),
            {"from": "2026-01-16", "to": "2026-01-17"},
        )
        self.assertEqual(
            Decimal(str(next_day.data["revenue"])), Decimal("0.00")
        )
        today = timezone.localdate(timezone=ZoneInfo("America/New_York"))
        default_response = self.client.get(self.url("cafe-report-sales"))
        self.assertEqual(default_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            default_response.data["to"],
            (today + timedelta(days=1)).isoformat(),
        )

    def test_cafe_timezone_is_loaded_once_per_cafe_instance(self):
        from zoneinfo import ZoneInfo

        from apps.cafes.services import _cafe_timezone

        CafeOperationalSettings.objects.update_or_create(
            cafe=self.cafe, defaults={"timezone": "America/New_York"}
        )
        fresh = Cafe.objects.get(pk=self.cafe.pk)
        with self.assertNumQueries(1):
            first = _cafe_timezone(fresh)
            second = _cafe_timezone(fresh)
        self.assertEqual(first, ZoneInfo("America/New_York"))
        self.assertEqual(second, first)

    def test_dashboard_and_reports_use_real_data(self):
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)
        old_day = today - timedelta(days=2)

        shift = CafeShift.objects.create(
            cafe=self.cafe,
            cashier=self.cashier,
            status=CafeShift.Status.CLOSED,
            opening_cash=Decimal("50000.00"),
            expected_cash=Decimal("110000.00"),
            counted_cash=Decimal("110000.00"),
            cash_variance=Decimal("0.00"),
            closed_by=self.cashier,
            closed_at=timezone.now(),
        )
        self._invoice(
            "60000.00",
            method=CafeInvoice.PaymentMethod.CASH,
            shift=shift,
            product=self.espresso,
            quantity=2,
        )
        self._invoice(
            "40000.00",
            method=CafeInvoice.PaymentMethod.CARD,
            shift=shift,
            product=self.latte,
            quantity=1,
        )
        self._invoice("30000.00", paid_at=timezone.now() - timedelta(days=2))
        self._invoice(
            "15000.00",
            invoice_status=CafeInvoice.Status.PENDING_PAYMENT,
        )

        Expense.objects.create(
            cafe=self.cafe,
            category=None,
            title="برق",
            amount=Decimal("15000.00"),
            spent_at=today,
            created_by=self.manager,
        )
        Expense.objects.create(
            cafe=self.cafe,
            title="اینترنت",
            amount=Decimal("20000.00"),
            spent_at=old_day,
            created_by=self.manager,
        )
        voided = Expense.objects.create(
            cafe=self.cafe,
            title="اشتباه",
            amount=Decimal("5000.00"),
            spent_at=today,
            created_by=self.manager,
        )
        voided.status = Expense.Status.VOIDED
        voided.voided_at = timezone.now()
        voided.voided_by = self.manager
        voided.save()

        low = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            current_stock=Decimal("0.000"),
            low_stock_threshold=Decimal("10.000"),
        )
        coffee = Ingredient.objects.create(
            cafe=self.cafe,
            name="شیر",
            unit=Ingredient.Unit.MILLILITER,
            current_stock=Decimal("500.000"),
            low_stock_threshold=Decimal("100.000"),
        )
        InventoryTransaction.objects.create(
            cafe=self.cafe,
            ingredient=coffee,
            transaction_type=InventoryTransaction.TransactionType.PURCHASE,
            quantity_delta=Decimal("500.000"),
            balance_after=Decimal("500.000"),
            created_by=self.manager,
        )

        self.authenticate(self.manager)
        dashboard = self.client.get(self.url("cafe-dashboard"))
        self.assertEqual(dashboard.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(dashboard.data["sales_total"])), Decimal("100000.00"))
        self.assertEqual(dashboard.data["paid_invoice_count"], 2)
        self.assertEqual(dashboard.data["pending_invoice_count"], 1)
        self.assertEqual(Decimal(str(dashboard.data["expense_total"])), Decimal("15000.00"))
        self.assertEqual(Decimal(str(dashboard.data["net_balance"])), Decimal("85000.00"))
        self.assertEqual(Decimal(str(dashboard.data["average_ticket"])), Decimal("50000.00"))
        breakdown = dashboard.data["payment_breakdown"]
        self.assertEqual(Decimal(str(breakdown["cash"]["total"])), Decimal("60000.00"))
        self.assertEqual(breakdown["cash"]["count"], 1)
        self.assertEqual(Decimal(str(breakdown["card"]["total"])), Decimal("40000.00"))
        self.assertEqual(dashboard.data["top_products"][0]["product_title"], "اسپرسو")
        self.assertEqual(dashboard.data["top_products"][0]["quantity"], 2)
        low_names = [item["name"] for item in dashboard.data["low_stock_ingredients"]]
        self.assertEqual(low_names, [low.name])
        self.assertGreaterEqual(len(dashboard.data["latest_invoices"]), 3)

        sales_params = {"from": today.isoformat(), "to": tomorrow.isoformat()}
        sales = self.client.get(
            self.url("cafe-report-sales"), {**sales_params, "groupBy": "day"}
        )
        self.assertEqual(sales.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(sales.data["revenue"])), Decimal("100000.00"))
        self.assertEqual(sales.data["invoice_count"], 2)
        self.assertEqual(len(sales.data["buckets"]), 1)
        self.assertEqual(
            self.client.get(
                self.url("cafe-report-sales"), {**sales_params, "groupBy": "year"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        products = self.client.get(
            self.url("cafe-report-products"), {**sales_params, "sort": "revenue"}
        )
        self.assertEqual(products.status_code, status.HTTP_200_OK)
        self.assertEqual(products.data["products"][0]["product_title"], "اسپرسو")
        self.assertEqual(Decimal(str(products.data["products"][0]["revenue"])), Decimal("60000.00"))

        payments = self.client.get(self.url("cafe-report-payments"), sales_params)
        self.assertEqual(payments.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(payments.data["total"])), Decimal("100000.00"))
        self.assertEqual(payments.data["invoice_count"], 2)

        expense_params = {
            "from": old_day.isoformat(),
            "to": tomorrow.isoformat(),
        }
        expenses = self.client.get(self.url("cafe-report-expenses"), expense_params)
        self.assertEqual(expenses.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(expenses.data["total"])), Decimal("35000.00"))
        self.assertEqual(len(expenses.data["categories"]), 1)
        self.assertEqual(expenses.data["categories"][0]["count"], 2)

        other_cafe = Cafe.objects.create(name="کافه بیگانه", slug="foreign-report-cafe")
        other_cat = ExpenseCategory.objects.create(cafe=other_cafe, name="بیگانه")
        self.assertEqual(
            self.client.get(
                self.url("cafe-report-expenses"),
                {**expense_params, "categoryId": str(other_cat.id)},
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        shifts = self.client.get(
            self.url("cafe-report-shifts"),
            {**sales_params, "cashierId": str(self.cashier.id)},
        )
        self.assertEqual(shifts.status_code, status.HTTP_200_OK)
        self.assertEqual(len(shifts.data["shifts"]), 1)
        self.assertEqual(
            Decimal(str(shifts.data["shifts"][0]["total_sales"])),
            Decimal("100000.00"),
        )
        self.assertEqual(
            Decimal(str(shifts.data["totals"]["total_sales"])), Decimal("100000.00")
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-report-shifts"),
                {**sales_params, "cashierId": str(self.outsider.id)},
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        inventory = self.client.get(self.url("cafe-report-inventory"), sales_params)
        self.assertEqual(inventory.status_code, status.HTTP_200_OK)
        self.assertEqual(inventory.data["low_stock_count"], 1)
        coffee_row = next(
            item for item in inventory.data["items"] if item["ingredient_id"] == coffee.id
        )
        self.assertEqual(Decimal(str(coffee_row["total_in"])), Decimal("500.000"))

        # Range and access validation.
        self.assertEqual(
            self.client.get(
                self.url("cafe-dashboard"), {"from": "not-a-date"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-dashboard")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.outsider)
        self.assertEqual(
            self.client.get(self.url("cafe-dashboard")).status_code,
            status.HTTP_403_FORBIDDEN,
        )


class IdempotencyConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.cafe = Cafe.objects.create(
            name="کافه هم‌زمان", slug="idem-race-cafe", city="تهران"
        )
        self.user = User.objects.create_user(
            username="idem_race_user", password="Race-pass-2026"
        )
        self.counter = 0
        self.lock = threading.Lock()

    def tearDown(self):
        connections.close_all()
        super().tearDown()

    def test_concurrent_same_key_runs_callback_once(self):
        from .services import run_idempotent

        barrier = threading.Barrier(2)
        results = []
        errors = []

        def worker():
            try:
                barrier.wait(timeout=5)

                def callback():
                    with self.lock:
                        self.counter += 1
                    time.sleep(0.3)
                    return {"ok": True}, 201

                result = run_idempotent(
                    cafe=self.cafe,
                    key="race-key",
                    action="test:race",
                    user=self.user,
                    callback=callback,
                )
                results.append(result)
            except Exception as exc:  # pragma: no cover - asserted below
                errors.append(exc)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        self.assertEqual(errors, [])
        self.assertEqual(self.counter, 1)
        self.assertEqual(len(results), 2)
        self.assertEqual(sorted(result[2] for result in results), [False, True])
        self.assertEqual([result[0] for result in results], [{"ok": True}, {"ok": True}])


class ShiftPaymentConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.cafe = Cafe.objects.create(
            name="کافه هم‌زمان شیفت", slug="shift-race-cafe"
        )
        self.cashier = User.objects.create_user(
            username="shift_race_cashier", password="Race-pass-2026"
        )
        self.membership = CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cashier, role=CafeEmployee.Role.CASHIER
        )
        self.product = CafeProduct.objects.create(
            cafe=self.cafe,
            name="اسپرسو مسابقه",
            price=Decimal("50000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )

    def tearDown(self):
        connections.close_all()
        super().tearDown()

    def _create_shift(self):
        return CafeShift.objects.create(
            cafe=self.cafe,
            cashier=self.cashier,
            opening_cash=Decimal("100000.00"),
        )

    def _create_invoice(self, index):
        invoice = CafeInvoice.objects.create(
            cafe=self.cafe,
            invoice_number=f"RACE-{index}-{uuid4().hex[:8]}",
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
            created_by=self.cashier,
        )
        CafeInvoiceItem.objects.create(
            invoice=invoice,
            cafe_product=self.product,
            product_title=self.product.name,
            unit_price=Decimal("50000.00"),
            quantity=1,
            total_price=Decimal("50000.00"),
        )
        return invoice

    def test_concurrent_shift_close_and_invoice_payment_stay_consistent(self):
        from .services import (
            checkout_cafe_invoice,
            close_cafe_shift,
            shift_payment_summary,
        )

        for index in range(4):
            shift = self._create_shift()
            invoice = self._create_invoice(index)
            barrier = threading.Barrier(2)
            errors = []

            def close_worker():
                try:
                    barrier.wait(timeout=5)
                    close_cafe_shift(
                        shift=shift,
                        user=self.cashier,
                        membership=self.membership,
                        counted_cash=Decimal("150000.00"),
                    )
                except Exception as exc:  # pragma: no cover - asserted below
                    errors.append(("close", exc))
                finally:
                    connections.close_all()

            def pay_worker():
                try:
                    barrier.wait(timeout=5)
                    checkout_cafe_invoice(
                        invoice=invoice,
                        user=self.cashier,
                        payment_method="cash",
                    )
                except Exception as exc:  # pragma: no cover - asserted below
                    errors.append(("pay", exc))
                finally:
                    connections.close_all()

            threads = [
                threading.Thread(target=close_worker),
                threading.Thread(target=pay_worker),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=20)

            self.assertEqual(errors, [])
            shift.refresh_from_db()
            invoice.refresh_from_db()
            self.assertEqual(shift.status, CafeShift.Status.CLOSED)
            self.assertEqual(invoice.status, CafeInvoice.Status.PAID)
            self.assertIn(invoice.shift_id, (shift.pk, None))
            summary = shift_payment_summary(shift)
            expected_sales = (
                invoice.total_price
                if invoice.shift_id == shift.pk
                else Decimal("0.00")
            )
            self.assertEqual(
                Decimal(str(summary["total_sales"])), expected_sales
            )
            self.assertEqual(
                Decimal(str(shift.expected_cash)),
                Decimal("100000.00") + expected_sales,
            )

    def test_two_concurrent_shift_closes_only_one_succeeds(self):
        from django.core.exceptions import ValidationError as DjangoValidationError
        from .services import close_cafe_shift

        shift = self._create_shift()
        barrier = threading.Barrier(2)
        outcomes = []

        def worker():
            try:
                barrier.wait(timeout=5)
                close_cafe_shift(
                    shift=shift,
                    user=self.cashier,
                    membership=self.membership,
                    counted_cash=Decimal("100000.00"),
                )
                outcomes.append("ok")
            except DjangoValidationError:
                outcomes.append("rejected")
            except Exception as exc:  # pragma: no cover - asserted below
                outcomes.append(exc)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertEqual(sorted(outcomes), ["ok", "rejected"])
        shift.refresh_from_db()
        self.assertEqual(shift.status, CafeShift.Status.CLOSED)

    def test_two_concurrent_payments_only_one_succeeds(self):
        from django.core.exceptions import ValidationError as DjangoValidationError
        from .services import checkout_cafe_invoice

        shift = self._create_shift()
        invoice = self._create_invoice(99)
        barrier = threading.Barrier(2)
        outcomes = []

        def worker():
            try:
                barrier.wait(timeout=5)
                checkout_cafe_invoice(
                    invoice=invoice, user=self.cashier, payment_method="cash"
                )
                outcomes.append("ok")
            except DjangoValidationError:
                outcomes.append("rejected")
            except Exception as exc:  # pragma: no cover - asserted below
                outcomes.append(exc)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertEqual(sorted(outcomes), ["ok", "rejected"])
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, CafeInvoice.Status.PAID)
        self.assertEqual(invoice.shift_id, shift.pk)

    def test_two_concurrent_shift_opens_only_one_succeeds(self):
        from django.core.exceptions import ValidationError as DjangoValidationError
        from .services import open_cafe_shift

        started = threading.Event()
        finished = threading.Event()
        outcomes = []
        errors = []

        def racer():
            try:
                finished.wait(timeout=5)
                started.set()
                open_cafe_shift(
                    cafe=self.cafe,
                    user=self.cashier,
                    opening_cash=Decimal("100000.00"),
                )
                outcomes.append("ok")
            except DjangoValidationError:
                outcomes.append("rejected")
            except Exception as exc:  # pragma: no cover - asserted below
                errors.append(exc)
            finally:
                connections.close_all()

        thread = threading.Thread(target=racer)
        thread.start()
        try:
            with transaction.atomic():
                open_cafe_shift(
                    cafe=self.cafe,
                    user=self.cashier,
                    opening_cash=Decimal("100000.00"),
                )
                finished.set()
                started.wait(timeout=5)
                # Let the other request reach the check/insert while this
                # transaction is still uncommitted.
                time.sleep(0.5)
        finally:
            finished.set()
        thread.join(timeout=20)

        self.assertEqual(errors, [])
        self.assertEqual(outcomes, ["rejected"])
        self.assertEqual(
            CafeShift.objects.filter(
                cafe=self.cafe,
                cashier=self.cashier,
                status=CafeShift.Status.OPEN,
            ).count(),
            1,
        )


class InvoicePosFinanceTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.cashier = User.objects.create_user(
            username="pos_cashier", password="Cashier-pass-2026"
        )
        self.accountant = User.objects.create_user(
            username="pos_accountant", password="Accountant-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cashier, role=CafeEmployee.Role.CASHIER
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.accountant, role=CafeEmployee.Role.ACCOUNTANT
        )
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="4")
        self.category = ProductCategory.objects.create(
            cafe=self.cafe, name="نوشیدنی گرم"
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="لاته",
            price=Decimal("40000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="اسپرسو",
            price=Decimal("30000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.addon = Addon.objects.create(
            cafe=self.cafe, name="شات اضافه", price=Decimal("5000.00")
        )
        CafeProductAddon.objects.create(cafe_product=self.latte, addon=self.addon)
        self.coffee = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            current_stock=Decimal("1000.000"),
            low_stock_threshold=Decimal("100.000"),
        )
        self.milk = Ingredient.objects.create(
            cafe=self.cafe,
            name="شیر",
            unit=Ingredient.Unit.MILLILITER,
            current_stock=Decimal("1000.000"),
            low_stock_threshold=Decimal("100.000"),
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.latte,
            ingredient=self.coffee,
            quantity=Decimal("18.000"),
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.latte,
            ingredient=self.milk,
            quantity=Decimal("200.000"),
        )
        AddonRecipeItem.objects.create(
            addon=self.addon,
            ingredient=self.coffee,
            quantity=Decimal("9.000"),
        )

    def _open_shift(self, user=None, opening="100000.00"):
        self.authenticate(user or self.cashier)
        response = self.client.post(
            self.url("cafe-shift-list"),
            {"opening_cash": opening, "register_label": "صندوق اصلی"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["id"]

    def _create_invoice(
        self, *, user=None, discount_type="none", discount_value="0.00"
    ):
        self.authenticate(user or self.cashier)
        response = self.client.post(
            self.url("cafe-invoice-list"),
            {
                "notes": "فاکتور دستی",
                "discount_type": discount_type,
                "discount_value": discount_value,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data

    def _add_item(
        self,
        invoice_id,
        *,
        product=None,
        quantity=1,
        addons=None,
        user=None,
    ):
        self.authenticate(user or self.cashier)
        response = self.client.post(
            self.url("cafe-invoice-item-list", pk=invoice_id),
            {
                "cafe_product": (product or self.latte).id,
                "quantity": quantity,
                "addon_ids": [item.id for item in (addons or [])],
                "notes": "",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data

    def _coffee_stock(self):
        self.coffee.refresh_from_db()
        return self.coffee.current_stock

    def _milk_stock(self):
        self.milk.refresh_from_db()
        return self.milk.current_stock

    def test_manual_invoice_discount_checkout_idempotency_and_inventory(self):
        shift_id = self._open_shift()
        invoice = self._create_invoice(
            discount_type="percent", discount_value="10.00"
        )
        invoice_id = invoice["id"]
        self.assertEqual(invoice["status"], "pending_payment")
        self.assertEqual(invoice["total_price"], "0.00")

        item = self._add_item(
            invoice_id, product=self.latte, quantity=2, addons=[self.addon]
        )
        self.assertEqual(Decimal(item["unit_price"]), Decimal("45000.00"))
        self.assertEqual(Decimal(item["total_price"]), Decimal("90000.00"))
        self._add_item(invoice_id, product=self.espresso, quantity=1)

        detail = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(detail.data["subtotal"]), Decimal("120000.00"))
        self.assertEqual(Decimal(detail.data["discount_total"]), Decimal("12000.00"))
        self.assertEqual(Decimal(detail.data["total_price"]), Decimal("108000.00"))
        self.assertEqual(detail.data["item_count"], 2)

        # Amount discount is validated against the current subtotal.
        too_much = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice_id),
            {"discount_type": "amount", "discount_value": "200000.00"},
            format="json",
        )
        self.assertEqual(too_much.status_code, status.HTTP_400_BAD_REQUEST)
        patched = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice_id),
            {"discount_type": "amount", "discount_value": "20000.00"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(patched.data["total_price"]), Decimal("100000.00"))

        # Invalid discount and unauthorized writes.
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-list"),
                {"discount_type": "percent", "discount_value": "101.00"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-list"),
                {"discount_type": "none", "discount_value": "1.00"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        for user in (self.staff, self.accountant):
            self.authenticate(user)
            denied = self.client.post(
                self.url("cafe-invoice-list"), {}, format="json"
            )
            self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        self.authenticate(self.cashier)

        headers = {"HTTP_IDEMPOTENCY_KEY": "checkout-key-1"}
        checked_out = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id),
            {"payment_method": "card"},
            format="json",
            **headers,
        )
        self.assertEqual(checked_out.status_code, status.HTTP_200_OK)
        self.assertEqual(checked_out.data["status"], "paid")
        self.assertEqual(checked_out.data["payment_method"], "card")
        self.assertEqual(checked_out.data["shift"], shift_id)
        self.assertEqual(Decimal(checked_out.data["total_price"]), Decimal("100000.00"))
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("946.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("600.000"))
        self.assertEqual(
            CafeInvoiceItemIngredient.objects.count(), 2
        )  # latte×coffee, latte×milk, addon×coffee

        replay = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id),
            {"payment_method": "card"},
            format="json",
            **headers,
        )
        self.assertEqual(replay.status_code, status.HTTP_200_OK)
        self.assertEqual(replay["Idempotent-Replayed"], "true")
        self.assertEqual(replay.data["invoice_number"], checked_out.data["invoice_number"])
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("946.000"))
        self.assertEqual(CafeInvoiceItemIngredient.objects.count(), 2)

        # Same key cannot be reused for a different action.
        conflict = self.client.post(
            self.url("cafe-invoice-void", pk=invoice_id),
            {"reason": "تست"},
            format="json",
            **headers,
        )
        self.assertEqual(conflict.status_code, status.HTTP_400_BAD_REQUEST)

        without_key = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id),
            {"payment_method": "card"},
            format="json",
        )
        self.assertEqual(without_key.status_code, status.HTTP_400_BAD_REQUEST)

        shift = self.client.get(self.url("cafe-shift-detail", pk=shift_id))
        self.assertEqual(shift.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(str(shift.data["payment_summary"]["total_sales"])),
            Decimal("100000.00"),
        )
        self.assertEqual(
            Decimal(str(shift.data["payment_summary"]["payment_breakdown"]["card"]["total"])),
            Decimal("100000.00"),
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-invoice-list"), {"status": "paid", "q": "RIN-"}
            ).data["count"],
            1,
        )

    def test_manual_invoice_item_edits_and_lock_after_payment(self):
        self._open_shift()
        invoice = self._create_invoice()
        invoice_id = invoice["id"]
        item = self._add_item(invoice_id, product=self.espresso, quantity=2)
        item_id = item["id"]
        patched = self.client.patch(
            self.url("cafe-invoice-item-detail", pk=invoice_id, item_pk=item_id),
            {"quantity": 3, "notes": "بدون شکر"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(patched.data["quantity"], 3)
        self.assertEqual(Decimal(patched.data["total_price"]), Decimal("90000.00"))
        detail = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(Decimal(detail.data["total_price"]), Decimal("90000.00"))

        deleted = self.client.delete(
            self.url("cafe-invoice-item-detail", pk=invoice_id, item_pk=item_id)
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        detail = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(Decimal(detail.data["total_price"]), Decimal("0.00"))
        self.assertEqual(self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id), {}, format="json"
        ).status_code, status.HTTP_400_BAD_REQUEST)

        item = self._add_item(invoice_id, product=self.espresso, quantity=1)
        item_id = item["id"]
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-checkout", pk=invoice_id), {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-invoice-detail", pk=invoice_id),
                {"notes": "تغییر پس از پرداخت"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-item-list", pk=invoice_id),
                {"cafe_product": self.espresso.id, "quantity": 1},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-invoice-item-detail", pk=invoice_id, item_pk=item_id),
                {"quantity": 2},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.delete(
                self.url("cafe-invoice-item-detail", pk=invoice_id, item_pk=item_id)
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def _place_guest_order(self, *, product=None, quantity=1, addons=None):
        self.client.force_authenticate(None)
        table_cart_url = reverse(
            "cafe-table-cart", kwargs={"qr_token": self.table.qr_token}
        )
        token = self.client.post(table_cart_url).data["session_token"]
        self.client.post(
            reverse(
                "cafe-table-cart-item-list", kwargs={"qr_token": self.table.qr_token}
            ),
            {
                "session_token": token,
                "cafe_product": (product or self.latte).id,
                "quantity": quantity,
                "addon_ids": [a.id for a in (addons or [])],
            },
            format="json",
        )
        response = self.client.post(
            reverse(
                "cafe-table-order-list", kwargs={"qr_token": self.table.qr_token}
            ),
            {"session_token": token},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return CafeOrder.objects.get(order_number=response.data["order_number"])

    def test_guest_order_invoice_snapshot_and_preparing_deduction(self):
        shift_id = self._open_shift()
        order = self._place_guest_order(quantity=2, addons=[self.addon])
        self.authenticate(self.cashier)
        accepted = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        invoice_id = accepted.data["id"]
        self.assertEqual(accepted.data["order"]["status"], "registered")
        self.assertEqual(len(accepted.data["items"]), 1)
        self.assertEqual(
            Decimal(accepted.data["items"][0]["unit_price"]), Decimal("45000.00")
        )
        self.assertEqual(accepted.data["items"][0]["quantity"], 2)
        item_id = accepted.data["items"][0]["id"]

        # Order invoice lines are snapshots and cannot be edited directly.
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-item-list", pk=invoice_id),
                {"cafe_product": self.espresso.id, "quantity": 1},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-invoice-item-detail", pk=invoice_id, item_pk=item_id),
                {"quantity": 3},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Pay via invoice checkout before preparing: stock stays untouched until preparing.
        paid = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id),
            {"payment_method": "cash"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        self.assertEqual(paid.data["shift"], shift_id)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))
        order.refresh_from_db()
        self.assertEqual(order.payment_status, CafeOrder.PaymentStatus.PAID)

        self.authenticate(self.manager)
        prep = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": CafeOrder.Status.PREPARING},
            format="json",
        )
        self.assertEqual(prep.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("946.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("600.000"))
        invoice = CafeInvoice.objects.get(pk=invoice_id)
        self.assertIsNotNone(invoice.inventory_deducted_at)
        self.assertEqual(CafeInvoiceItemIngredient.objects.count(), 2)

        # Later menu price changes never rewrite the invoice snapshot.
        self.latte.price = Decimal("99000.00")
        self.latte.save(update_fields=["price"])
        reloaded = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(
            Decimal(reloaded.data["items"][0]["unit_price"]), Decimal("45000.00")
        )

    def test_void_pending_and_paid_invoice_restores_inventory_once(self):
        shift_id = self._open_shift()
        pending = self._create_invoice()
        self._add_item(pending["id"], product=self.espresso, quantity=1)
        voided = self.client.post(
            self.url("cafe-invoice-void", pk=pending["id"]),
            {"reason": "اشتباه صندوق‌دار"},
            format="json",
        )
        self.assertEqual(voided.status_code, status.HTTP_200_OK)
        self.assertEqual(voided.data["status"], "cancelled")
        self.assertEqual(voided.data["cancelled_by"], self.cashier.id)
        self.assertEqual(voided.data["cancel_reason"], "اشتباه صندوق‌دار")
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-void", pk=pending["id"]), {}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-checkout", pk=pending["id"]),
                {},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        paid = self._create_invoice()
        self._add_item(
            paid["id"], product=self.latte, quantity=2, addons=[self.addon]
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-checkout", pk=paid["id"]),
                {"payment_method": "cash"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("946.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("600.000"))
        voided_paid = self.client.post(
            self.url("cafe-invoice-void", pk=paid["id"]),
            {"reason": "لغو فروش"},
            format="json",
        )
        self.assertEqual(voided_paid.status_code, status.HTTP_200_OK)
        self.assertEqual(voided_paid.data["status"], "cancelled")
        self.assertTrue(CafeInvoice.objects.filter(pk=paid["id"]).exists())
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("1000.000"))
        self.assertEqual(
            CafeInvoiceItemIngredient.objects.filter(invoice_item__invoice_id=paid["id"]).count(),
            2,
        )
        # Voided invoice is excluded from reports and has no shift sales.
        shift = self.client.get(self.url("cafe-shift-detail", pk=shift_id))
        self.assertEqual(shift.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(str(shift.data["payment_summary"]["total_sales"])),
            Decimal("0.00"),
        )

    def test_refund_partial_and_full_restores_inventory_and_reduces_reports(self):
        shift_id = self._open_shift()
        invoice = self._create_invoice(
            discount_type="percent", discount_value="10.00"
        )
        invoice_id = invoice["id"]
        latte_item = self._add_item(
            invoice_id, product=self.latte, quantity=2, addons=[self.addon]
        )
        espresso_item = self._add_item(
            invoice_id, product=self.espresso, quantity=1
        )
        paid = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id),
            {"payment_method": "cash"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("946.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("600.000"))

        # Refund is manager-only.
        self.authenticate(self.cashier)
        denied = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice_id),
            {"items": [{"invoice_item_id": latte_item["id"], "quantity": 1}]},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate(self.manager)
        partial = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice_id),
            {
                "items": [{"invoice_item_id": latte_item["id"], "quantity": 1}],
                "reason": "سرد بودن",
            },
            format="json",
        )
        self.assertEqual(partial.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(partial.data["amount"]), Decimal("40500.00"))
        self.assertEqual(partial.data["shift"], shift_id)
        self.assertEqual(partial.data["payment_method"], "cash")
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("973.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("800.000"))

        detail = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(detail.data["status"], "paid")
        self.assertEqual(Decimal(detail.data["total_price"]), Decimal("108000.00"))
        self.assertEqual(Decimal(detail.data["refunded_total"]), Decimal("40500.00"))
        latte_row = next(
            row for row in detail.data["items"] if row["id"] == latte_item["id"]
        )
        self.assertEqual(latte_row["refunded_quantity"], 1)

        # Over-refund and duplicate rows in one request are rejected.
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-refund", pk=invoice_id),
                {"items": [{"invoice_item_id": latte_item["id"], "quantity": 2}]},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-refund", pk=invoice_id),
                {
                    "items": [
                        {"invoice_item_id": latte_item["id"], "quantity": 1},
                        {"invoice_item_id": latte_item["id"], "quantity": 1},
                    ]
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Shift and reports are net of refunds.
        shift = self.client.get(self.url("cafe-shift-detail", pk=shift_id))
        self.assertEqual(
            Decimal(str(shift.data["payment_summary"]["total_sales"])),
            Decimal("67500.00"),
        )
        today = timezone.localdate()
        report_params = {
            "from": today.isoformat(),
            "to": (today + timedelta(days=1)).isoformat(),
        }
        sales = self.client.get(self.url("cafe-report-sales"), report_params)
        self.assertEqual(Decimal(str(sales.data["revenue"])), Decimal("67500.00"))
        payments = self.client.get(self.url("cafe-report-payments"), report_params)
        self.assertEqual(Decimal(str(payments.data["total"])), Decimal("67500.00"))
        products = self.client.get(
            self.url("cafe-report-products"), {**report_params, "sort": "revenue"}
        )
        latte_row = next(
            row for row in products.data["products"] if row["cafe_product_id"] == self.latte.id
        )
        self.assertEqual(latte_row["quantity"], 1)
        self.assertEqual(Decimal(str(latte_row["revenue"])), Decimal("40500.00"))
        espresso_row = next(
            row for row in products.data["products"] if row["cafe_product_id"] == self.espresso.id
        )
        self.assertEqual(Decimal(str(espresso_row["revenue"])), Decimal("27000.00"))
        self.assertEqual(
            sum(Decimal(str(row["revenue"])) for row in products.data["products"]),
            Decimal("67500.00"),
        )

        # Complete the remaining refunds; inventory and net sales return to zero.
        second = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice_id),
            {"items": [{"invoice_item_id": espresso_item["id"], "quantity": 1}]},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(second.data["amount"]), Decimal("27000.00"))
        final = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice_id),
            {"items": [{"invoice_item_id": latte_item["id"], "quantity": 1}]},
            format="json",
        )
        self.assertEqual(final.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(final.data["amount"]), Decimal("40500.00"))
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("1000.000"))
        detail = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(Decimal(detail.data["refunded_total"]), Decimal("108000.00"))
        self.assertEqual(
            Decimal(str(self.client.get(
                self.url("cafe-shift-detail", pk=shift_id)
            ).data["payment_summary"]["total_sales"])),
            Decimal("0.00"),
        )
        products_after = self.client.get(
            self.url("cafe-report-products"), {**report_params, "sort": "revenue"}
        )
        self.assertEqual(products_after.data["products"], [])
        # Void after refund is refused.
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-void", pk=invoice_id), {}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # A closed shift locks refunds too.
        self.authenticate(self.cashier)
        self.assertEqual(
            self.client.post(
                self.url("cafe-shift-close", pk=shift_id),
                {"counted_cash": "100000.00"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-refund", pk=invoice_id),
                {"items": [{"invoice_item_id": latte_item["id"], "quantity": 1}]},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_refund_before_preparing_then_prepare_deducts_only_remaining_units(self):
        shift_id = self._open_shift()
        order = self._place_guest_order(quantity=2, addons=[self.addon])
        self.authenticate(self.cashier)
        accepted = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        invoice_id = accepted.data["id"]
        item_id = accepted.data["items"][0]["id"]
        self.assertEqual(
            self.client.post(
                self.url("cafe-invoice-checkout", pk=invoice_id),
                {"payment_method": "cash"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))

        self.authenticate(self.manager)
        early_refund = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice_id),
            {"items": [{"invoice_item_id": item_id, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(early_refund.status_code, status.HTTP_201_CREATED)
        self.assertEqual(early_refund.data["shift"], shift_id)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("1000.000"))

        prep = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": CafeOrder.Status.PREPARING},
            format="json",
        )
        self.assertEqual(prep.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("973.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("800.000"))
        self.assertEqual(CafeInvoiceItemIngredient.objects.count(), 2)

        last_refund = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice_id),
            {"items": [{"invoice_item_id": item_id, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(last_refund.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("1000.000"))

    def test_preparing_without_accept_creates_invoice_snapshots_for_refund(self):
        shift_id = self._open_shift()
        order = self._place_guest_order(quantity=2)
        self.authenticate(self.manager)
        registered = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": CafeOrder.Status.REGISTERED},
            format="json",
        )
        self.assertEqual(registered.status_code, status.HTTP_200_OK)
        self.assertFalse(CafeInvoice.objects.filter(order=order).exists())

        prep = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": CafeOrder.Status.PREPARING},
            format="json",
        )
        self.assertEqual(prep.status_code, status.HTTP_200_OK)
        invoice = CafeInvoice.objects.get(order=order)
        self.assertEqual(invoice.items.count(), 1)
        self.assertEqual(CafeInvoiceItemIngredient.objects.count(), 2)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("964.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("600.000"))

        self.authenticate(self.cashier)
        paid = self.client.post(
            self.url("cafe-order-payment", pk=order.pk),
            {"paid": True, "payment_method": "cash"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        invoice.refresh_from_db()
        self.assertEqual(invoice.shift_id, shift_id)

        self.authenticate(self.manager)
        refund = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice.pk),
            {
                "items": [
                    {"invoice_item_id": invoice.items.get().id, "quantity": 1}
                ]
            },
            format="json",
        )
        self.assertEqual(refund.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("982.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("800.000"))

    def test_refund_paid_invoice_without_open_shift(self):
        invoice = self._create_invoice(user=self.manager)
        item = self._add_item(
            invoice["id"], product=self.latte, quantity=1, user=self.manager
        )
        checked_out = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice["id"]),
            {"payment_method": "card"},
            format="json",
        )
        self.assertEqual(checked_out.status_code, status.HTTP_200_OK)
        self.assertIsNone(checked_out.data["shift"])
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("982.000"))

        self.authenticate(self.manager)
        refund = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice["id"]),
            {"items": [{"invoice_item_id": item["id"], "quantity": 1}]},
            format="json",
        )
        self.assertEqual(refund.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(refund.data["shift"])
        self.assertEqual(Decimal(self._coffee_stock()), Decimal("1000.000"))
        self.assertEqual(Decimal(self._milk_stock()), Decimal("1000.000"))

    def test_cancel_paid_order_cancels_invoice_and_clears_payment(self):
        self._open_shift()
        order = self._place_guest_order(quantity=1)
        self.authenticate(self.cashier)
        accepted = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        invoice_id = accepted.data["id"]
        paid = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice_id),
            {"payment_method": "cash"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)

        self.authenticate(self.manager)
        cancelled = self.client.post(
            self.url("cafe-order-status", pk=order.pk),
            {"status": CafeOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        invoice = CafeInvoice.objects.get(pk=invoice_id)
        self.assertEqual(order.payment_status, CafeOrder.PaymentStatus.UNPAID)
        self.assertEqual(invoice.status, CafeInvoice.Status.CANCELLED)
        self.assertIsNone(invoice.paid_at)

        today = timezone.localdate()
        sales = self.client.get(
            self.url("cafe-report-sales"),
            {
                "from": today.isoformat(),
                "to": (today + timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(Decimal(str(sales.data["revenue"])), Decimal("0.00"))

    def test_payment_rechecks_shift_status_after_waiting_for_lock(self):
        from . import services

        shift_id = self._open_shift()
        invoice = self._create_invoice()
        self._add_item(invoice["id"], product=self.espresso, quantity=1)
        real_lock_shifts = services._lock_shifts

        def close_shift_before_lock(*shift_ids):
            CafeShift.objects.filter(pk=shift_id).update(
                status=CafeShift.Status.CLOSED
            )
            return real_lock_shifts(*shift_ids)

        with patch.object(services, "_lock_shifts", side_effect=close_shift_before_lock):
            response = self.client.post(
                self.url("cafe-invoice-checkout", pk=invoice["id"]),
                {"payment_method": "cash"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.authenticate(self.manager)
        shift = self.client.get(self.url("cafe-shift-detail", pk=shift_id))
        self.assertEqual(
            Decimal(str(shift.data["payment_summary"]["total_sales"])),
            Decimal("0.00"),
        )

    def test_checkout_and_void_lock_order_is_order_invoice_shift(self):
        from .services import checkout_cafe_invoice, void_cafe_invoice

        shift_id = self._open_shift()
        order = self._place_guest_order(quantity=1)
        self.authenticate(self.cashier)
        accepted = self.client.post(self.url("cafe-order-accept", pk=order.pk))
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        invoice = CafeInvoice.objects.get(pk=accepted.data["id"])

        def lock_positions(captured_queries):
            locks = [query["sql"] for query in captured_queries if "FOR UPDATE" in query["sql"]]

            def first_index(table):
                return next(
                    index
                    for index, sql in enumerate(locks)
                    if f'FROM "{table}"' in sql
                )

            return locks, first_index

        with CaptureQueriesContext(connection) as checkout_queries:
            checkout_cafe_invoice(
                invoice=invoice, user=self.cashier, payment_method="cash"
            )
        locks, first_index = lock_positions(checkout_queries.captured_queries)
        self.assertGreaterEqual(len(locks), 3)
        self.assertLess(first_index("cafes_cafeorder"), first_index("cafes_cafeinvoice"))
        self.assertLess(first_index("cafes_cafeinvoice"), first_index("cafes_cafeshift"))

        invoice.refresh_from_db()
        self.assertEqual(invoice.shift_id, shift_id)
        with CaptureQueriesContext(connection) as void_queries:
            void_cafe_invoice(invoice=invoice, user=self.manager, reason="آزمون")
        locks, first_index = lock_positions(void_queries.captured_queries)
        self.assertGreaterEqual(len(locks), 3)
        self.assertLess(first_index("cafes_cafeorder"), first_index("cafes_cafeinvoice"))
        self.assertLess(first_index("cafes_cafeinvoice"), first_index("cafes_cafeshift"))

    def test_product_report_matches_sales_report_for_cross_period_refund(self):
        invoice = self._create_invoice(user=self.manager)
        item = self._add_item(
            invoice["id"], product=self.espresso, quantity=1, user=self.manager
        )
        paid = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice["id"]),
            {"payment_method": "card"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        self.assertIsNone(paid.data["shift"])
        CafeInvoice.objects.filter(pk=invoice["id"]).update(
            paid_at=timezone.now() - timedelta(days=2)
        )

        self.authenticate(self.manager)
        refund = self.client.post(
            self.url("cafe-invoice-refund", pk=invoice["id"]),
            {"items": [{"invoice_item_id": item["id"], "quantity": 1}]},
            format="json",
        )
        self.assertEqual(refund.status_code, status.HTTP_201_CREATED)

        today = timezone.localdate()
        report_params = {
            "from": today.isoformat(),
            "to": (today + timedelta(days=1)).isoformat(),
        }
        sales = self.client.get(self.url("cafe-report-sales"), report_params)
        products = self.client.get(
            self.url("cafe-report-products"),
            {**report_params, "sort": "revenue"},
        )
        self.assertEqual(Decimal(str(sales.data["revenue"])), Decimal("-30000.00"))
        self.assertEqual(len(products.data["products"]), 1)
        row = products.data["products"][0]
        self.assertEqual(row["cafe_product_id"], self.espresso.id)
        self.assertEqual(row["quantity"], -1)
        self.assertEqual(Decimal(str(row["revenue"])), Decimal("-30000.00"))
        self.assertEqual(
            sum(Decimal(str(row["revenue"])) for row in products.data["products"]),
            Decimal(str(sales.data["revenue"])),
        )

    def test_manual_invoice_amount_discount_before_items_and_patch_validation(self):
        self._open_shift()
        created = self._create_invoice(
            discount_type="amount", discount_value="20000.00"
        )
        self.assertEqual(created["discount_type"], "amount")
        self.assertEqual(Decimal(created["total_price"]), Decimal("0.00"))
        invoice_id = created["id"]
        self._add_item(invoice_id, product=self.espresso, quantity=1)
        detail = self.client.get(self.url("cafe-invoice-detail", pk=invoice_id))
        self.assertEqual(Decimal(detail.data["total_price"]), Decimal("10000.00"))

        bad_none = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice_id),
            {"discount_type": "none", "discount_value": "5.00"},
            format="json",
        )
        self.assertEqual(bad_none.status_code, status.HTTP_400_BAD_REQUEST)
        reset = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice_id),
            {"discount_type": "none"},
            format="json",
        )
        self.assertEqual(reset.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(reset.data["discount_value"]), Decimal("0.00"))
        bad_value = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice_id),
            {"discount_value": "5.00"},
            format="json",
        )
        self.assertEqual(bad_value.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profitability_report_uses_frozen_unit_cost(self):
        self.coffee.average_cost = Decimal("500.0000")
        self.milk.average_cost = Decimal("100.0000")
        self.coffee.save(update_fields=["average_cost"])
        self.milk.save(update_fields=["average_cost"])
        shift_id = self._open_shift()
        invoice = self._create_invoice()
        item = self._add_item(invoice["id"], quantity=2, addons=[self.addon])
        self.authenticate(self.cashier)
        checkout = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice["id"]),
            {"payment_method": "cash"},
            format="json",
        )
        self.assertEqual(checkout.status_code, status.HTTP_200_OK)

        # Frozen snapshot keeps the sale-time cost even if averages change later.
        self.coffee.average_cost = Decimal("999.0000")
        self.coffee.save(update_fields=["average_cost"])
        snapshot = CafeInvoiceItemIngredient.objects.get(
            invoice_item_id=item["id"], ingredient=self.coffee
        )
        self.assertEqual(snapshot.unit_cost, Decimal("500.0000"))

        self.authenticate(self.manager)
        today = timezone.localdate()
        report_params = {
            "from": today.isoformat(),
            "to": (today + timedelta(days=1)).isoformat(),
            "sort": "revenue",
        }
        response = self.client.get(
            self.url("cafe-report-profitability"), report_params
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(response.data["revenue"])), Decimal("90000.00"))
        self.assertEqual(Decimal(str(response.data["cogs_total"])), Decimal("67000.00"))
        self.assertEqual(
            Decimal(str(response.data["gross_profit"])), Decimal("23000.00")
        )
        self.assertEqual(response.data["invoice_count"], 1)
        row = next(
            r for r in response.data["products"] if r["cafe_product_id"] == self.latte.id
        )
        self.assertEqual(Decimal(str(row["cost"])), Decimal("67000.00"))
        self.assertEqual(Decimal(str(row["gross_profit"])), Decimal("23000.00"))

    def test_tax_rate_is_embedded_in_totals(self):
        self.cafe.tax_rate = Decimal("9.00")
        self.cafe.save(update_fields=["tax_rate"])
        self._open_shift()
        invoice = self._create_invoice()
        self._add_item(invoice["id"], quantity=1)
        self.authenticate(self.cashier)
        checkout = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice["id"]),
            {"payment_method": "cash"},
            format="json",
        )
        self.assertEqual(checkout.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(checkout.data["total_price"])), Decimal("40000.00"))
        self.assertEqual(Decimal(str(checkout.data["tax_total"])), Decimal("3302.75"))

    def test_cost_preview_and_suggested_price(self):
        self.coffee.average_cost = Decimal("500.0000")
        self.milk.average_cost = Decimal("100.0000")
        self.coffee.save(update_fields=["average_cost"])
        self.milk.save(update_fields=["average_cost"])
        self._open_shift()
        self.authenticate(self.cashier)
        response = self.client.get(
            self.url("cafe-product-cost-preview", pk=self.latte.id),
            {"margin": "40"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(response.data["total_cost"])), Decimal("29000.00"))
        self.assertEqual(
            Decimal(str(response.data["suggested_price"])), Decimal("48333.33")
        )
        self.assertEqual(len(response.data["lines"]), 2)
        self.assertEqual(response.data["recipe_version"], 1)

        addon_response = self.client.get(
            self.url("cafe-addon-cost-preview", pk=self.addon.id),
            {"margin": "50"},
        )
        self.assertEqual(addon_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(str(addon_response.data["total_cost"])), Decimal("4500.00")
        )
        self.assertEqual(
            Decimal(str(addon_response.data["suggested_price"])), Decimal("9000.00")
        )

        bad_margin = self.client.get(
            self.url("cafe-product-cost-preview", pk=self.latte.id),
            {"margin": "100"},
        )
        self.assertEqual(bad_margin.status_code, status.HTTP_400_BAD_REQUEST)

    def test_recipe_version_bumps_and_snapshots_on_invoice_item(self):
        self.assertEqual(self.latte.recipe_version, 1)
        recipe_item = ProductRecipeItem.objects.get(
            cafe_product=self.latte, ingredient=self.coffee
        )
        self.authenticate(self.manager)
        patch = self.client.patch(
            self.url(
                "cafe-product-recipe-detail",
                product_pk=self.latte.id,
                pk=recipe_item.id,
            ),
            {"quantity": "20.000"},
            format="json",
        )
        self.assertEqual(patch.status_code, status.HTTP_200_OK)
        self.latte.refresh_from_db()
        self.assertEqual(self.latte.recipe_version, 2)

        self._open_shift()
        invoice = self._create_invoice()
        item = self._add_item(invoice["id"], quantity=1, addons=[self.addon])
        self.assertEqual(item["recipe_version"], 2)

        addon_recipe = AddonRecipeItem.objects.get(
            addon=self.addon, ingredient=self.coffee
        )
        self.authenticate(self.manager)
        patch_addon = self.client.patch(
            self.url(
                "cafe-addon-recipe-detail",
                addon_pk=self.addon.id,
                pk=addon_recipe.id,
            ),
            {"quantity": "12.000"},
            format="json",
        )
        self.assertEqual(patch_addon.status_code, status.HTTP_200_OK)
        self.addon.refresh_from_db()
        self.assertEqual(self.addon.recipe_version, 2)


class PurchaseReceiptTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.accountant = User.objects.create_user(
            username="pr_accountant", password="Accountant-pass-2026"
        )
        self.cashier = User.objects.create_user(
            username="pr_cashier", password="Cashier-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.accountant, role=CafeEmployee.Role.ACCOUNTANT
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cashier, role=CafeEmployee.Role.CASHIER
        )
        self.coffee = Ingredient.objects.create(
            cafe=self.cafe, name="دانه قهوه", unit=Ingredient.Unit.GRAM
        )
        self.milk = Ingredient.objects.create(
            cafe=self.cafe, name="شیر", unit=Ingredient.Unit.MILLILITER
        )
        self.other_cafe = Cafe.objects.create(
            name="کافه دیگر", slug="other-cafe", city="تهران"
        )
        self.foreign_ingredient = Ingredient.objects.create(
            cafe=self.other_cafe, name="شکر", unit=Ingredient.Unit.GRAM
        )

    def test_supplier_crud_permissions_and_soft_deactivate(self):
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-supplier-list"),
            {"name": "تأمین‌کننده الف", "phone": "02112345678", "contact_name": "علی"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        supplier_id = created.data["id"]
        duplicate = self.client.post(
            self.url("cafe-supplier-list"),
            {"name": "تأمین‌کننده الف"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        for user in (self.staff, self.cashier):
            self.authenticate(user)
            self.assertEqual(
                self.client.get(self.url("cafe-supplier-list")).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(
                    self.url("cafe-supplier-list"),
                    {"name": "بدون دسترسی"},
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        self.authenticate(self.accountant)
        second = self.client.post(
            self.url("cafe-supplier-list"),
            {"name": "تأمین‌کننده ب", "phone": "09120000000"},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        patched = self.client.patch(
            self.url("cafe-supplier-detail", pk=supplier_id),
            {"phone": "02187654321"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(patched.data["phone"], "02187654321")
        searched = self.client.get(self.url("cafe-supplier-list"), {"q": "تأمین‌کننده الف"})
        self.assertEqual(len(searched.data["results"]), 1)

        deleted = self.client.delete(self.url("cafe-supplier-detail", pk=supplier_id))
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Supplier.objects.get(pk=supplier_id).is_active)
        active = self.client.get(self.url("cafe-supplier-list"), {"active": "true"})
        self.assertEqual([row["id"] for row in active.data["results"]], [second.data["id"]])
        self.assertEqual(
            self.client.get(
                self.url("cafe-supplier-list"), {"active": "maybe"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def _receipt_payload(self, lines, supplier_id=None, purchased_at=None):
        payload = {"lines": lines, "notes": "خرید تست"}
        if supplier_id is not None:
            payload["supplier_id"] = supplier_id
        if purchased_at is not None:
            payload["purchased_at"] = purchased_at.isoformat()
        return payload

    def test_purchase_receipt_stock_average_cost_snapshot_and_idempotency(self):
        supplier = Supplier.objects.create(cafe=self.cafe, name="تأمین‌کننده اصلی")
        today = timezone.localdate()
        self.authenticate(self.manager)
        first = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            self._receipt_payload(
                [
                    {
                        "ingredient": self.coffee.id,
                        "quantity": "1000.000",
                        "line_total": "500000.00",
                    },
                    {
                        "ingredient": self.milk.id,
                        "quantity": "2000.000",
                        "line_total": "300000.00",
                    },
                ],
                supplier_id=supplier.id,
                purchased_at=today,
            ),
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertTrue(first.data["receipt_number"].startswith("PR-"))
        self.assertEqual(first.data["status"], PurchaseReceipt.Status.ACTIVE)
        self.assertEqual(first.data["supplier_name"], "تأمین‌کننده اصلی")
        self.assertEqual(Decimal(first.data["total_amount"]), Decimal("800000.00"))
        lines = {row["ingredient"]: row for row in first.data["items"]}
        self.assertEqual(lines[self.coffee.id]["ingredient_name"], "دانه قهوه")
        self.assertEqual(lines[self.coffee.id]["unit"], Ingredient.Unit.GRAM)
        self.assertEqual(
            Decimal(lines[self.coffee.id]["unit_cost"]), Decimal("500.0000")
        )
        self.assertEqual(
            Decimal(lines[self.milk.id]["unit_cost"]), Decimal("150.0000")
        )

        self.coffee.refresh_from_db()
        self.milk.refresh_from_db()
        self.assertEqual(self.coffee.current_stock, Decimal("1000.000"))
        self.assertEqual(self.coffee.average_cost, Decimal("500.0000"))
        self.assertEqual(self.milk.current_stock, Decimal("2000.000"))
        self.assertEqual(self.milk.average_cost, Decimal("150.0000"))
        tx = InventoryTransaction.objects.get(purchase_receipt_id=first.data["id"], ingredient=self.coffee)
        self.assertEqual(tx.transaction_type, InventoryTransaction.TransactionType.PURCHASE)
        self.assertEqual(tx.quantity_delta, Decimal("1000.000"))
        self.assertEqual(tx.balance_after, Decimal("1000.000"))
        unit_change = self.client.patch(
            self.url("cafe-ingredient-detail", pk=self.coffee.id),
            {"unit": Ingredient.Unit.MILLILITER},
            format="json",
        )
        self.assertEqual(unit_change.status_code, status.HTTP_400_BAD_REQUEST)

        # A second receipt changes weighted average: (500000+400000)/(1000+500).
        self.authenticate(self.accountant)
        second = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            self._receipt_payload(
                [
                    {
                        "ingredient": self.coffee.id,
                        "quantity": "500.000",
                        "line_total": "400000.00",
                    }
                ],
                purchased_at=today,
            ),
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.current_stock, Decimal("1500.000"))
        self.assertEqual(self.coffee.average_cost, Decimal("600.0000"))

        # Manual purchase ledger entry affects stock only, not receipt-based average cost.
        self.authenticate(self.manager)
        manual = self.client.post(
            self.url("cafe-inventory-transaction-list"),
            {
                "ingredient": self.coffee.id,
                "transaction_type": InventoryTransaction.TransactionType.PURCHASE,
                "quantity": "100.000",
                "notes": "ورود دستی",
            },
            format="json",
        )
        self.assertEqual(manual.status_code, status.HTTP_201_CREATED)
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.current_stock, Decimal("1600.000"))
        self.assertEqual(self.coffee.average_cost, Decimal("600.0000"))

        # Optional Idempotency-Key replays the same receipt without double stock.
        idem_headers = {"HTTP_IDEMPOTENCY_KEY": "receipt-create-1"}
        idem_payload = self._receipt_payload(
            [
                {
                    "ingredient": self.milk.id,
                    "quantity": "100.000",
                    "line_total": "20000.00",
                }
            ]
        )
        created_idem = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            idem_payload,
            format="json",
            **idem_headers,
        )
        self.assertEqual(created_idem.status_code, status.HTTP_201_CREATED)
        replay = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            idem_payload,
            format="json",
            **idem_headers,
        )
        self.assertEqual(replay.status_code, status.HTTP_201_CREATED)
        self.assertEqual(replay["Idempotent-Replayed"], "true")
        self.assertEqual(replay.data["id"], created_idem.data["id"])
        self.milk.refresh_from_db()
        self.assertEqual(self.milk.current_stock, Decimal("2100.000"))
        self.assertEqual(self.milk.average_cost, Decimal("152.3810"))

        # Validation errors.
        self.assertEqual(
            self.client.post(
                self.url("cafe-purchase-receipt-list"),
                {"lines": []},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-purchase-receipt-list"),
                self._receipt_payload(
                    [
                        {"ingredient": self.coffee.id, "quantity": "1.000", "line_total": "1000.00"},
                        {"ingredient": self.coffee.id, "quantity": "2.000", "line_total": "2000.00"},
                    ]
                ),
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        for bad_line in (
            {"ingredient": self.coffee.id, "quantity": "0.000", "line_total": "1000.00"},
            {"ingredient": self.coffee.id, "quantity": "10.000", "line_total": "-1.00"},
            {"ingredient": self.foreign_ingredient.id, "quantity": "10.000", "line_total": "1000.00"},
        ):
            self.assertEqual(
                self.client.post(
                    self.url("cafe-purchase-receipt-list"),
                    self._receipt_payload([bad_line]),
                    format="json",
                ).status_code,
                status.HTTP_400_BAD_REQUEST,
            )
        self.assertEqual(
            self.client.post(
                self.url("cafe-purchase-receipt-list"),
                self._receipt_payload(
                    [{"ingredient": self.coffee.id, "quantity": "10.000", "line_total": "1000.00"}],
                    supplier_id=999999,
                ),
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        supplier.is_active = False
        supplier.save(update_fields=["is_active"])
        self.assertEqual(
            self.client.post(
                self.url("cafe-purchase-receipt-list"),
                self._receipt_payload(
                    [{"ingredient": self.coffee.id, "quantity": "10.000", "line_total": "1000.00"}],
                    supplier_id=supplier.id,
                ),
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        for user in (self.staff, self.cashier):
            self.authenticate(user)
            self.assertEqual(
                self.client.get(self.url("cafe-purchase-receipt-list")).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(
                    self.url("cafe-purchase-receipt-list"),
                    self._receipt_payload(
                        [{"ingredient": self.coffee.id, "quantity": "10.000", "line_total": "1000.00"}]
                    ),
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

    def test_void_purchase_receipt_reverses_stock_and_recalculates_average_cost(self):
        supplier = Supplier.objects.create(cafe=self.cafe, name="تأمین‌کننده ابطال")
        today = timezone.localdate()
        self.authenticate(self.manager)
        first = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            self._receipt_payload(
                [
                    {
                        "ingredient": self.coffee.id,
                        "quantity": "1000.000",
                        "line_total": "500000.00",
                    }
                ],
                supplier_id=supplier.id,
                purchased_at=today,
            ),
            format="json",
        )
        second = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            self._receipt_payload(
                [
                    {
                        "ingredient": self.coffee.id,
                        "quantity": "500.000",
                        "line_total": "400000.00",
                    }
                ],
                supplier_id=supplier.id,
                purchased_at=today,
            ),
            format="json",
        )
        first_id = first.data["id"]
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.current_stock, Decimal("1500.000"))
        self.assertEqual(self.coffee.average_cost, Decimal("600.0000"))

        for user in (self.staff, self.cashier):
            self.authenticate(user)
            self.assertEqual(
                self.client.post(
                    self.url("cafe-purchase-receipt-void", pk=first_id),
                    {"reason": "بدون دسترسی"},
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        self.authenticate(self.accountant)
        voided = self.client.post(
            self.url("cafe-purchase-receipt-void", pk=first_id),
            {"reason": "ثبت اشتباه"},
            format="json",
        )
        self.assertEqual(voided.status_code, status.HTTP_200_OK)
        self.assertEqual(voided.data["status"], PurchaseReceipt.Status.VOIDED)
        self.assertEqual(voided.data["void_reason"], "ثبت اشتباه")
        self.assertEqual(voided.data["voided_by"], self.accountant.id)
        self.assertIsNotNone(voided.data["voided_at"])
        receipt = PurchaseReceipt.objects.get(pk=first_id)
        self.assertEqual(receipt.status, PurchaseReceipt.Status.VOIDED)

        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.current_stock, Decimal("500.000"))
        self.assertEqual(self.coffee.average_cost, Decimal("800.0000"))
        reversing = InventoryTransaction.objects.get(
            purchase_receipt_id=first_id,
            transaction_type=InventoryTransaction.TransactionType.PURCHASE_RETURN,
        )
        self.assertEqual(reversing.quantity_delta, Decimal("-1000.000"))
        self.assertEqual(reversing.balance_after, Decimal("500.000"))
        self.assertEqual(
            self.client.post(
                self.url("cafe-purchase-receipt-void", pk=first_id), {}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Only the remaining receipt counts after void.
        listed = self.client.get(
            self.url("cafe-purchase-receipt-list"),
            {"from": today.isoformat(), "to": (today + timedelta(days=1)).isoformat(), "supplierId": supplier.id},
        )
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listed.data["results"]), 2)
        filtered = self.client.get(
            self.url("cafe-purchase-receipt-list"),
            {"status": PurchaseReceipt.Status.ACTIVE},
        )
        self.assertEqual(
            [row["id"] for row in filtered.data["results"]], [second.data["id"]]
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-purchase-receipt-list"), {"supplierId": "bad"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        tx_list = self.client.get(
            self.url("cafe-inventory-transaction-list"),
            {"type": InventoryTransaction.TransactionType.PURCHASE_RETURN},
        )
        self.assertEqual(tx_list.status_code, status.HTTP_200_OK)
        self.assertEqual(tx_list.data["results"][0]["purchase_receipt_number"], first.data["receipt_number"])

        self.authenticate(self.accountant)
        voided_second = self.client.post(
            self.url("cafe-purchase-receipt-void", pk=second.data["id"]),
            {},
            format="json",
        )
        self.assertEqual(voided_second.status_code, status.HTTP_200_OK)
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.current_stock, Decimal("0.000"))
        self.assertEqual(self.coffee.average_cost, Decimal("0.0000"))

        report = self.client.get(
            self.url("cafe-report-inventory"),
            {"from": today.isoformat(), "to": (today + timedelta(days=1)).isoformat()},
        )
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        row = next(item for item in report.data["items"] if item["ingredient_id"] == self.coffee.id)
        self.assertEqual(Decimal(str(row["average_cost"])), Decimal("0.0000"))


    def test_purchase_receipt_due_date_is_optional_and_validated(self):
        self.authenticate(self.accountant)
        today = timezone.localdate()
        due_date = today + timedelta(days=30)
        created = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            {
                "purchased_at": today.isoformat(),
                "due_date": due_date.isoformat(),
                "lines": [
                    {
                        "ingredient": self.coffee.pk,
                        "quantity": "100.000",
                        "line_total": "100000.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["due_date"], due_date.isoformat())
        invalid = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            {
                "purchased_at": today.isoformat(),
                "due_date": (today - timedelta(days=1)).isoformat(),
                "lines": [
                    {
                        "ingredient": self.milk.pk,
                        "quantity": "10.000",
                        "line_total": "10000.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("due_date", invalid.data)

    def test_purchase_receipt_defaults_purchased_at_to_cafe_timezone(self):
        from zoneinfo import ZoneInfo

        from apps.cafes.services import create_purchase_receipt

        CafeOperationalSettings.objects.update_or_create(
            cafe=self.cafe, defaults={"timezone": "America/New_York"}
        )
        fixed = date(2026, 1, 2)
        with patch(
            "apps.cafes.services.timezone.localdate", return_value=fixed
        ) as localdate:
            receipt = create_purchase_receipt(
                cafe=self.cafe,
                lines=[
                    {
                        "ingredient": self.coffee.pk,
                        "quantity": "10.000",
                        "line_total": "10000.00",
                    }
                ],
                user=self.manager,
            )
        self.assertEqual(receipt.purchased_at, fixed)
        self.assertEqual(
            localdate.call_args.kwargs.get("timezone"),
            ZoneInfo("America/New_York"),
        )


class CompanionGroupTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.category = ProductCategory.objects.create(cafe=self.cafe, name="نوشیدنی")
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="اسپرسو",
            price=Decimal("80000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.cold_drink = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="نوشیدنی سرد",
            price=Decimal("90000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.water = Addon.objects.create(cafe=self.cafe, name="بطری آب", price=0)
        self.syrup = Addon.objects.create(
            cafe=self.cafe, name="شربت فندق", price=Decimal("10000")
        )
        self.extra_shot = Addon.objects.create(
            cafe=self.cafe, name="شات اضافه", price=Decimal("15000")
        )
        for addon in (self.water, self.syrup, self.extra_shot):
            CafeProductAddon.objects.create(cafe_product=self.espresso, addon=addon)
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="9")
        self.other_cafe = Cafe.objects.create(
            name="کافه دیگر", slug="companion-other-cafe"
        )
        self.foreign_addon = Addon.objects.create(
            cafe=self.other_cafe, name="افزودنی بیرونی"
        )
        self.foreign_group = CompanionGroup.objects.create(
            cafe=self.other_cafe, name="گروه بیرونی", max_select=1
        )

    def table_url(self, name, **kwargs):
        return reverse(name, kwargs={"qr_token": self.table.qr_token, **kwargs})

    def _make_group(self, name="انتخاب نوشیدنی", **overrides):
        return CompanionGroup.objects.create(cafe=self.cafe, name=name, **overrides)

    def test_manager_manages_groups_options_and_product_links(self):
        self.authenticate(self.manager)
        created = self.client.post(
            self.url("cafe-companion-group-list"),
            {"name": "نوشیدنی همراه", "max_select": 2},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        group_id = created.data["id"]
        self.assertEqual(created.data["min_select"], 0)
        self.assertEqual(created.data["max_select"], 2)
        self.assertTrue(created.data["is_active"])

        for payload in (
            {"name": "نوشیدنی همراه"},
            {"name": "حداکثر صفر", "max_select": 0},
            {"name": "حداقل بیشتر", "min_select": 3, "max_select": 2},
            {"name": "   "},
        ):
            self.assertEqual(
                self.client.post(
                    self.url("cafe-companion-group-list"), payload, format="json"
                ).status_code,
                status.HTTP_400_BAD_REQUEST,
            )

        for user in (self.staff, self.outsider):
            if user is not self.outsider:
                self.authenticate(user)
                self.assertEqual(
                    self.client.get(self.url("cafe-companion-group-list")).status_code,
                    status.HTTP_200_OK,
                )
            self.authenticate(user)
            self.assertEqual(
                self.client.post(
                    self.url("cafe-companion-group-list"),
                    {"name": "بدون دسترسی"},
                    format="json",
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        self.authenticate(self.manager)
        first_option = self.client.post(
            self.url("cafe-companion-group-option-list", group_pk=group_id),
            {"addon": self.water.id},
            format="json",
        )
        self.assertEqual(first_option.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first_option.data["addon_name"], "بطری آب")
        second_option = self.client.post(
            self.url("cafe-companion-group-option-list", group_pk=group_id),
            {"addon": self.syrup.id},
            format="json",
        )
        self.assertEqual(second_option.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            self.client.post(
                self.url("cafe-companion-group-option-list", group_pk=group_id),
                {"addon": self.water.id},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-companion-group-option-list", group_pk=group_id),
                {"addon": self.foreign_addon.id},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-companion-group-option-list", group_pk=self.foreign_group.id),
                {"addon": self.foreign_addon.id},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        link = self.client.post(
            self.url("cafe-product-companion-group-list", product_pk=self.espresso.pk),
            {"group": group_id},
            format="json",
        )
        self.assertEqual(link.status_code, status.HTTP_201_CREATED)
        self.assertEqual(link.data["group_name"], "نوشیدنی همراه")
        self.assertEqual(link.data["min_select"], 0)
        self.assertEqual(link.data["max_select"], 2)
        self.assertEqual(
            self.client.post(
                self.url("cafe-product-companion-group-list", product_pk=self.espresso.pk),
                {"group": group_id},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                self.url("cafe-product-companion-group-list", product_pk=self.espresso.pk),
                {"group": self.foreign_group.id},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        patched = self.client.patch(
            self.url("cafe-companion-group-detail", pk=group_id),
            {"min_select": 1, "max_select": 3},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(patched.data["min_select"], 1)
        self.assertEqual(
            self.client.patch(
                self.url("cafe-companion-group-detail", pk=group_id),
                {"min_select": 4},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        detail = self.client.get(self.url("cafe-product-detail", pk=self.espresso.pk))
        self.assertEqual(
            detail.data["companion_groups"][0]["group_name"], "نوشیدنی همراه"
        )
        removed_option = self.client.delete(
            self.url(
                "cafe-companion-group-option-detail",
                group_pk=group_id,
                pk=second_option.data["id"],
            )
        )
        self.assertEqual(removed_option.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            CompanionGroupOption.objects.filter(pk=second_option.data["id"]).exists()
        )

        detached = self.client.delete(
            self.url(
                "cafe-product-companion-group-detail",
                product_pk=self.espresso.pk,
                pk=link.data["id"],
            )
        )
        self.assertEqual(detached.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CafeProductCompanionGroup.objects.exists())

        deactivated = self.client.delete(
            self.url("cafe-companion-group-detail", pk=group_id)
        )
        self.assertEqual(deactivated.status_code, status.HTTP_204_NO_CONTENT)
        group = CompanionGroup.objects.get(pk=group_id)
        self.assertFalse(group.is_active)
        self.assertEqual(
            self.client.post(
                self.url("cafe-product-companion-group-list", product_pk=self.cold_drink.pk),
                {"group": group_id},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.delete(
                self.url("cafe-companion-group-detail", pk=group_id)
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_public_menu_and_cart_respect_companion_group_bounds(self):
        group = self._make_group(max_select=1)
        CompanionGroupOption.objects.create(group=group, addon=self.water)
        CompanionGroupOption.objects.create(group=group, addon=self.syrup)
        CafeProductCompanionGroup.objects.create(
            cafe_product=self.espresso, group=group
        )

        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)
        menu = self.client.get(self.url("cafe-public-menu"))
        self.assertEqual(menu.status_code, status.HTTP_200_OK)
        products = {
            row["id"]: row
            for section in menu.data["categories"]
            for row in section["products"]
        }
        menu_groups = products[self.espresso.pk]["companion_groups"]
        self.assertEqual(len(menu_groups), 1)
        self.assertEqual(menu_groups[0]["name"], "انتخاب نوشیدنی")
        self.assertEqual(menu_groups[0]["min_select"], 0)
        self.assertEqual(menu_groups[0]["max_select"], 1)
        self.assertEqual(
            {addon["id"] for addon in menu_groups[0]["addons"]},
            {self.water.id, self.syrup.id},
        )

        started = self.client.post(self.table_url("cafe-table-cart"))
        session_token = started.data["session_token"]

        def add_item(addon_ids):
            return self.client.post(
                self.table_url("cafe-table-cart-item-list"),
                {
                    "session_token": session_token,
                    "cafe_product": self.espresso.pk,
                    "quantity": 1,
                    "addon_ids": addon_ids,
                },
                format="json",
            )

        too_many = add_item([self.water.id, self.syrup.id])
        self.assertEqual(too_many.status_code, status.HTTP_400_BAD_REQUEST)
        allowed_cap = add_item([self.water.id])
        self.assertEqual(allowed_cap.status_code, status.HTTP_201_CREATED)
        optional = add_item([])
        self.assertEqual(optional.status_code, status.HTTP_201_CREATED)

        group.min_select = 1
        group.save(update_fields=["min_select"])
        missing = add_item([])
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)

        # The cart line that predates the rule cannot be ordered either.
        order = self.client.post(
            self.table_url("cafe-table-order-list"),
            {"session_token": session_token},
            format="json",
        )
        self.assertEqual(order.status_code, status.HTTP_400_BAD_REQUEST)

        group.is_active = False
        group.save(update_fields=["is_active"])
        reopened = self.client.post(self.table_url("cafe-table-cart"))
        session_token = reopened.data["session_token"]
        no_rule = add_item([])
        self.assertEqual(no_rule.status_code, status.HTTP_201_CREATED)
        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)
        menu_after = self.client.get(self.url("cafe-public-menu"))
        products_after = {
            row["id"]: row
            for section in menu_after.data["categories"]
            for row in section["products"]
        }
        self.assertEqual(products_after[self.espresso.pk]["companion_groups"], [])

    def test_companion_group_rules_follow_available_active_product_options(self):
        unlinked = Addon.objects.create(
            cafe=self.cafe, name="کارامل", price=Decimal("5000")
        )
        group = self._make_group(min_select=2, max_select=2)
        CompanionGroupOption.objects.create(group=group, addon=self.water)
        CompanionGroupOption.objects.create(group=group, addon=unlinked)
        CafeProductCompanionGroup.objects.create(
            cafe_product=self.espresso, group=group
        )

        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)
        menu = self.client.get(self.url("cafe-public-menu"))
        products = {
            row["id"]: row
            for section in menu.data["categories"]
            for row in section["products"]
        }
        menu_groups = products[self.espresso.pk]["companion_groups"]
        self.assertEqual(len(menu_groups), 1)
        self.assertEqual(
            [addon["id"] for addon in menu_groups[0]["addons"]], [self.water.id]
        )
        self.assertEqual(menu_groups[0]["min_select"], 1)
        self.assertEqual(menu_groups[0]["max_select"], 1)

        started = self.client.post(self.table_url("cafe-table-cart"))
        session_token = started.data["session_token"]

        def add_item(addon_ids):
            return self.client.post(
                self.table_url("cafe-table-cart-item-list"),
                {
                    "session_token": session_token,
                    "cafe_product": self.espresso.pk,
                    "quantity": 1,
                    "addon_ids": addon_ids,
                },
                format="json",
            )

        self.assertEqual(add_item([]).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            add_item([self.water.id]).status_code, status.HTTP_201_CREATED
        )

        self.water.status = Addon.Status.INACTIVE
        self.water.save(update_fields=["status"])
        reopened = self.client.post(self.table_url("cafe-table-cart"))
        session_token = reopened.data["session_token"]
        from .services import publish_digital_menu

        publish_digital_menu(self.cafe, user=self.manager)
        menu_after = self.client.get(self.url("cafe-public-menu"))
        products_after = {
            row["id"]: row
            for section in menu_after.data["categories"]
            for row in section["products"]
        }
        self.assertEqual(products_after[self.espresso.pk]["companion_groups"], [])
        self.assertEqual(add_item([]).status_code, status.HTTP_201_CREATED)

    def test_companion_group_options_reject_inactive_group_and_addon(self):
        self.authenticate(self.manager)
        group = self._make_group(name="گروه غیرفعال‌شدنی")
        inactive = Addon.objects.create(
            cafe=self.cafe,
            name="افزودنی غیرفعال",
            status=Addon.Status.INACTIVE,
        )
        rejected_addon = self.client.post(
            self.url("cafe-companion-group-option-list", group_pk=group.pk),
            {"addon": inactive.id},
            format="json",
        )
        self.assertEqual(rejected_addon.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("addon", rejected_addon.data)

        group.is_active = False
        group.save(update_fields=["is_active"])
        rejected_group = self.client.post(
            self.url("cafe-companion-group-option-list", group_pk=group.pk),
            {"addon": self.water.id},
            format="json",
        )
        self.assertEqual(rejected_group.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("group", rejected_group.data)
        self.assertFalse(CompanionGroupOption.objects.exists())


class SupplyOrdersAndPriceProposalTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        from apps.commerce.models import CatalogItem

        self.cafe.mobile_phone = "09123456789"
        self.cafe.province = "تهران"
        self.cafe.city = "تهران"
        self.cafe.address_text = "خیابان نمونه"
        self.cafe.save()
        self.catalog_item = CatalogItem.objects.create(
            name="دانه قهوه مرجع",
            base_unit="gram",
            kind=CatalogItem.Kind.INGREDIENT,
        )
        self.ingredient = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            catalog_item=self.catalog_item,
        )
        self.product = CafeProduct.objects.create(
            cafe=self.cafe,
            name="لاته",
            price=Decimal("200000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.product,
            ingredient=self.ingredient,
            quantity=Decimal("100.000"),
        )
        self.addon = Addon.objects.create(
            cafe=self.cafe, name="شات اضافه", price=Decimal("80000.00")
        )
        AddonRecipeItem.objects.create(
            addon=self.addon,
            ingredient=self.ingredient,
            quantity=Decimal("50.000"),
        )

    def _create_roastery_order(
        self,
        *,
        catalog_item="default",
        price=Decimal("1200000.00"),
        deliver=True,
    ):
        if catalog_item == "default":
            catalog_item = self.catalog_item
        index = Roastery.objects.count() + 1
        owner = User.objects.create_user(
            username=f"supply_roastery_owner_{index}",
            password="Owner-pass-2026",
        )
        roastery = Roastery.objects.create(
            owner=owner,
            name=f"رستری تأمین {index}",
            slug=f"supply-roastery-{index}",
            status=Roastery.Status.ACTIVE,
        )
        ensure_owner_membership(roastery)
        product = RoasteryProduct.objects.create(
            roastery=roastery,
            name="قهوه رستری",
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        )
        variant = RoasteryProductVariant.objects.create(
            roastery_product=product,
            catalog_item=catalog_item,
            quantity=1000,
            unit=RoasteryProductVariant.Unit.GRAM,
            price=price,
            stock_quantity=10,
        )
        method = RoasteryShippingMethod.objects.create(
            roastery=roastery,
            name="پیک",
            shipping_cost=Decimal("50000.00"),
        )
        self.authenticate(self.manager)
        added = self.client.post(
            self.url("cafe-roastery-cart-item-add"),
            {"roastery_product_variant": variant.id, "quantity": 1},
            format="json",
        )
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        placed = self.client.post(
            self.url("cafe-roastery-order-list"),
            {"cart": added.data["id"], "shipping_method": method.id},
            format="json",
        )
        self.assertEqual(placed.status_code, status.HTTP_201_CREATED)
        order = RoasteryPurchaseOrder.objects.get(pk=placed.data["id"])
        if deliver:
            from apps.roasteries.services import advance_order_status

            for state in [
                RoasteryPurchaseOrder.Status.PROCESSING,
                RoasteryPurchaseOrder.Status.SHIPPED,
                RoasteryPurchaseOrder.Status.DELIVERED,
            ]:
                order = advance_order_status(order=order, new_status=state)
        return order

    def _create_distributor_order(self, *, deliver=True):
        from apps.commerce.models import (
            Distributor,
            DistributorEmployee,
            DistributorOrder,
            DistributorProduct,
        )
        from apps.commerce.services import (
            create_distributor_order,
            transition_distributor_order,
        )

        index = Distributor.objects.count() + 1
        owner = User.objects.create_user(
            username=f"supply_dist_owner_{index}", password="Owner-pass-2026"
        )
        distributor = Distributor.objects.create(
            owner=owner,
            name=f"پخش تأمین {index}",
            slug=f"supply-dist-{index}",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=distributor,
            user=owner,
            role=DistributorEmployee.Role.OWNER,
        )
        product = DistributorProduct.objects.create(
            distributor=distributor,
            catalog_item=self.catalog_item,
            sku=f"SPP-{index}",
            price=Decimal("500000.00"),
            base_quantity=Decimal("500"),
            stock_quantity=Decimal("20"),
            minimum_order_quantity=Decimal("1"),
        )
        order = create_distributor_order(
            cafe=self.cafe,
            user=self.manager,
            distributor=distributor,
            items=[{"product_id": product.pk, "quantity": Decimal("2")}],
        )
        if deliver:
            for state in [
                DistributorOrder.Status.ACCEPTED,
                DistributorOrder.Status.PROCESSING,
                DistributorOrder.Status.SHIPPED,
                DistributorOrder.Status.DELIVERED,
            ]:
                order = transition_distributor_order(
                    order=order, new_status=state, user=owner
                )
        return order

    def test_supply_orders_list_combines_both_sources_and_filters(self):
        roastery_order = self._create_roastery_order()
        distributor_order = self._create_distributor_order()
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-supply-order-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {row["source"] for row in response.data}, {"roastery", "distributor"}
        )
        ids = {row["id"] for row in response.data}
        self.assertIn(f"roastery-{roastery_order.pk}", ids)
        self.assertIn(f"distributor-{distributor_order.pk}", ids)
        roastery_row = next(
            row for row in response.data if row["source"] == "roastery"
        )
        self.assertEqual(roastery_row["supplier_name"], "رستری تأمین 1")
        self.assertTrue(roastery_row["can_confirm_delivery"])
        self.assertFalse(roastery_row["can_cancel"])
        self.assertEqual(roastery_row["item_count"], 1)
        self.assertEqual(Decimal(str(roastery_row["total"])), Decimal("1250000.00"))
        distributor_row = next(
            row for row in response.data if row["source"] == "distributor"
        )
        self.assertEqual(distributor_row["supplier_name"], "پخش تأمین 1")
        self.assertTrue(distributor_row["can_confirm_delivery"])
        self.assertEqual(Decimal(str(distributor_row["total"])), Decimal("1000000.00"))

        filtered = self.client.get(
            self.url("cafe-supply-order-list"),
            {"source": "roastery", "status": "delivered"},
        )
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered.data), 1)
        self.assertEqual(filtered.data[0]["source"], "roastery")
        bad_source = self.client.get(
            self.url("cafe-supply-order-list"), {"source": "unknown"}
        )
        self.assertEqual(bad_source.status_code, status.HTTP_400_BAD_REQUEST)
        bad_date = self.client.get(
            self.url("cafe-supply-order-list"), {"from": "not-a-date"}
        )
        self.assertEqual(bad_date.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("from", bad_date.data)
        bad_to = self.client.get(
            self.url("cafe-supply-order-list"), {"to": "not-a-date"}
        )
        self.assertEqual(bad_to.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("to", bad_to.data)
        self.assertNotIn("from", bad_to.data)
        roastery_status_only = self.client.get(
            self.url("cafe-supply-order-list"),
            {"source": "roastery", "status": "pending"},
        )
        self.assertEqual(
            roastery_status_only.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertIn("status", roastery_status_only.data)
        distributor_status_only = self.client.get(
            self.url("cafe-supply-order-list"),
            {"source": "distributor", "status": "registered"},
        )
        self.assertEqual(
            distributor_status_only.status_code, status.HTTP_400_BAD_REQUEST
        )
        bad_status = self.client.get(
            self.url("cafe-supply-order-list"), {"status": "unknown"}
        )
        self.assertEqual(bad_status.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", bad_status.data)
        # A distributor-only status must still be accepted without a source filter.
        distributor_only = self.client.get(
            self.url("cafe-supply-order-list"), {"status": "pending"}
        )
        self.assertEqual(distributor_only.status_code, status.HTTP_200_OK)
        self.assertEqual(distributor_only.data, [])
        self.assertIn("has_discrepancy", roastery_row)
        self.assertFalse(roastery_row["has_discrepancy"])
        for key in (
            "received_quantity",
            "rejected_quantity",
            "shortfall_quantity",
            "discrepancy_note",
        ):
            self.assertIn(key, roastery_row["items"][0])
            self.assertIn(key, distributor_row["items"][0])

        detail = self.client.get(
            self.url(
                "cafe-supply-order-detail",
                order_id=f"distributor-{distributor_order.pk}",
            )
        )
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(str(detail.data["items"][0]["quantity"])), Decimal("2.000")
        )
        missing = self.client.get(
            self.url("cafe-supply-order-detail", order_id="bad-1")
        )
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)

    def test_supply_order_date_filter_uses_cafe_timezone(self):
        order = self._create_roastery_order()
        CafeOperationalSettings.objects.update_or_create(
            cafe=self.cafe, defaults={"timezone": "America/New_York"}
        )
        RoasteryPurchaseOrder.objects.filter(pk=order.pk).update(
            created_at=datetime(2026, 1, 15, 22, 30, tzinfo=dt_timezone.utc)
        )
        self.authenticate(self.manager)
        same_day = self.client.get(
            self.url("cafe-supply-order-list"),
            {
                "source": "roastery",
                "from": "2026-01-15",
                "to": "2026-01-15",
            },
        )
        self.assertEqual(same_day.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row["id"] for row in same_day.data], [f"roastery-{order.pk}"]
        )
        next_day = self.client.get(
            self.url("cafe-supply-order-list"),
            {
                "source": "roastery",
                "from": "2026-01-16",
                "to": "2026-01-16",
            },
        )
        self.assertEqual(next_day.status_code, status.HTTP_200_OK)
        self.assertEqual(next_day.data, [])

    def test_supply_order_permissions_and_unified_actions(self):
        cashier = User.objects.create_user(
            username="supply_cashier", password="Cashier-pass-2026"
        )
        accountant = User.objects.create_user(
            username="supply_accountant", password="Accountant-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=cashier, role=CafeEmployee.Role.CASHIER
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=accountant, role=CafeEmployee.Role.ACCOUNTANT
        )
        delivered_roastery = self._create_roastery_order()
        pending_roastery = self._create_roastery_order(deliver=False)
        delivered_distributor = self._create_distributor_order()
        pending_distributor = self._create_distributor_order(deliver=False)

        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-supply-order-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(cashier)
        self.assertEqual(
            self.client.get(self.url("cafe-supply-order-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        confirm_url = self.url(
            "cafe-supply-order-confirm-delivery",
            order_id=f"roastery-{delivered_roastery.pk}",
        )
        self.assertEqual(
            self.client.post(confirm_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(accountant)
        self.assertEqual(
            self.client.get(self.url("cafe-supply-order-list")).status_code,
            status.HTTP_200_OK,
        )
        confirmed = self.client.post(confirm_url)
        self.assertEqual(confirmed.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(confirmed.data["purchase_receipt_id"])
        self.assertFalse(confirmed.data["can_confirm_delivery"])
        repeat = self.client.post(confirm_url)
        self.assertEqual(
            repeat.data["purchase_receipt_id"], confirmed.data["purchase_receipt_id"]
        )

        distributor_confirm = self.client.post(
            self.url(
                "cafe-supply-order-confirm-delivery",
                order_id=f"distributor-{delivered_distributor.pk}",
            )
        )
        self.assertEqual(distributor_confirm.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(distributor_confirm.data["purchase_receipt_id"])
        self.ingredient.refresh_from_db()
        self.assertEqual(self.ingredient.current_stock, Decimal("2000.000"))
        self.assertEqual(self.ingredient.average_cost, Decimal("1100.0000"))

        cancelled_roastery = self.client.post(
            self.url(
                "cafe-supply-order-cancel",
                order_id=f"roastery-{pending_roastery.pk}",
            )
        )
        self.assertEqual(cancelled_roastery.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled_roastery.data["status"], "cancelled")
        cancelled_distributor = self.client.post(
            self.url(
                "cafe-supply-order-cancel",
                order_id=f"distributor-{pending_distributor.pk}",
            )
        )
        self.assertEqual(cancelled_distributor.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled_distributor.data["status"], "cancelled")

        self.assertEqual(
            self.client.get(self.url("cafe-menu-price-proposal-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.get(self.url("cafe-menu-price-proposal-list")).status_code,
            status.HTTP_200_OK,
        )

    def test_roastery_confirm_validation_errors(self):
        not_delivered = self._create_roastery_order(deliver=False)
        delivered = self._create_roastery_order()
        unmapped = self._create_roastery_order(catalog_item=None)
        self.authenticate(self.manager)
        not_ready = self.client.post(
            self.url(
                "cafe-supply-order-confirm-delivery",
                order_id=f"roastery-{not_delivered.pk}",
            )
        )
        self.assertEqual(not_ready.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(PurchaseReceipt.objects.exists())
        auto_created = self.client.post(
            self.url(
                "cafe-supply-order-confirm-delivery",
                order_id=f"roastery-{unmapped.pk}",
            )
        )
        self.assertEqual(auto_created.status_code, status.HTTP_200_OK, auto_created.data)
        self.assertIsNotNone(auto_created.data["purchase_receipt_id"])
        receipt = PurchaseReceipt.objects.get(pk=auto_created.data["purchase_receipt_id"])
        item = receipt.items.select_related("ingredient").get()
        self.assertEqual(item.ingredient.name, "قهوه رستری")
        self.assertEqual(item.ingredient.unit, Ingredient.Unit.GRAM)
        self.assertIsNone(item.ingredient.catalog_item_id)
        self.assertEqual(item.ingredient.current_stock, Decimal("1000.000"))
        self.assertIsNotNone(delivered.pk)

    def test_roastery_receipt_creates_menu_price_proposals_and_review(self):
        self.authenticate(self.manager)
        first_receipt = self.client.post(
            self.url("cafe-purchase-receipt-list"),
            {
                "purchased_at": timezone.localdate().isoformat(),
                "lines": [
                    {
                        "ingredient": self.ingredient.pk,
                        "quantity": "500.000",
                        "line_total": "500000.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(first_receipt.status_code, status.HTTP_201_CREATED)
        self.ingredient.refresh_from_db()
        self.assertEqual(self.ingredient.average_cost, Decimal("1000.0000"))
        self.assertFalse(MenuPriceProposal.objects.exists())

        order = self._create_roastery_order()
        confirmed = self.client.post(
            self.url(
                "cafe-supply-order-confirm-delivery",
                order_id=f"roastery-{order.pk}",
            )
        )
        self.assertEqual(confirmed.status_code, status.HTTP_200_OK)
        self.ingredient.refresh_from_db()
        self.assertEqual(self.ingredient.current_stock, Decimal("1500.000"))
        self.assertEqual(self.ingredient.average_cost, Decimal("1133.3333"))
        receipt = PurchaseReceipt.objects.get(pk=confirmed.data["purchase_receipt_id"])
        self.assertIn(order.order_number, receipt.notes)
        self.assertEqual(receipt.total_amount, Decimal("1200000.00"))

        proposals = list(
            MenuPriceProposal.objects.filter(cafe=self.cafe).order_by("id")
        )
        self.assertEqual(len(proposals), 2)
        product_proposal = next(
            p for p in proposals if p.target_type == MenuPriceProposal.TargetType.PRODUCT
        )
        addon_proposal = next(
            p for p in proposals if p.target_type == MenuPriceProposal.TargetType.ADDON
        )
        self.assertEqual(product_proposal.cafe_product_id, self.product.pk)
        self.assertEqual(product_proposal.old_unit_cost, Decimal("1000.0000"))
        self.assertEqual(product_proposal.new_unit_cost, Decimal("1133.3333"))
        self.assertEqual(product_proposal.old_recipe_cost, Decimal("100000.00"))
        self.assertEqual(product_proposal.new_recipe_cost, Decimal("113333.33"))
        self.assertEqual(product_proposal.current_price, Decimal("200000.00"))
        self.assertEqual(product_proposal.suggested_price, Decimal("226666.66"))
        self.assertEqual(addon_proposal.addon_id, self.addon.pk)
        self.assertEqual(addon_proposal.old_recipe_cost, Decimal("50000.00"))
        self.assertEqual(addon_proposal.new_recipe_cost, Decimal("56666.67"))
        self.assertEqual(addon_proposal.suggested_price, Decimal("90666.67"))

        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-menu-price-proposal-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.manager)
        listed = self.client.get(
            self.url("cafe-menu-price-proposal-list"), {"status": "pending"}
        )
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        listed_rows = (
            listed.data["results"]
            if isinstance(listed.data, dict)
            else listed.data
        )
        self.assertEqual(len(listed_rows), 2)
        self.assertEqual(
            {row["target_type"] for row in listed_rows}, {"product", "addon"}
        )
        self.assertEqual(
            self.client.get(
                self.url("cafe-menu-price-proposal-list"), {"status": "bad"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        reviewed = self.client.post(
            self.url("cafe-menu-price-proposal-review", pk=product_proposal.pk),
            {"action": "reviewed", "note": "قیمت جدید بررسی شد"},
            format="json",
        )
        self.assertEqual(reviewed.status_code, status.HTTP_200_OK)
        self.assertEqual(reviewed.data["status"], "reviewed")
        self.assertEqual(reviewed.data["reviewed_by_username"], "cafe_manager")
        self.assertIsNotNone(reviewed.data["reviewed_at"])
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, Decimal("200000.00"))
        again = self.client.post(
            self.url("cafe-menu-price-proposal-review", pk=product_proposal.pk),
            {"action": "dismissed"},
            format="json",
        )
        self.assertEqual(again.status_code, status.HTTP_400_BAD_REQUEST)
        dismissed = self.client.post(
            self.url("cafe-menu-price-proposal-review", pk=addon_proposal.pk),
            {"action": "dismissed", "note": "فعلاً کافی است"},
            format="json",
        )
        self.assertEqual(dismissed.status_code, status.HTTP_200_OK)
        self.assertEqual(dismissed.data["status"], "dismissed")
        self.addon.refresh_from_db()
        self.assertEqual(self.addon.price, Decimal("80000.00"))
        bad_action = self.client.post(
            self.url("cafe-menu-price-proposal-review", pk=addon_proposal.pk),
            {"action": "apply"},
            format="json",
        )
        self.assertEqual(bad_action.status_code, status.HTTP_400_BAD_REQUEST)


class CustomerSettingsAndPoliciesTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.accountant = User.objects.create_user(
            username="cfg_accountant", password="Accountant-pass-2026"
        )
        self.cashier = User.objects.create_user(
            username="cfg_cashier", password="Cashier-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe,
            user=self.accountant,
            role=CafeEmployee.Role.ACCOUNTANT,
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cashier, role=CafeEmployee.Role.CASHIER
        )
        CafeShift.objects.create(
            cafe=self.cafe,
            cashier=self.cashier,
            opening_cash=Decimal("0.00"),
            started_at=timezone.now(),
        )
        self.category = ProductCategory.objects.create(
            cafe=self.cafe, name="نوشیدنی"
        )
        self.product = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="قهوه",
            price=Decimal("50000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.ingredient = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            current_stock=Decimal("5.000"),
            low_stock_threshold=Decimal("1.000"),
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.product,
            ingredient=self.ingredient,
            quantity=Decimal("5.000"),
        )
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="7")

    def _create_invoice(self, *, user=None, discount_type="none", discount_value="0.00"):
        self.authenticate(user or self.manager)
        return self.client.post(
            self.url("cafe-invoice-list"),
            {"discount_type": discount_type, "discount_value": discount_value},
            format="json",
        )

    def _add_invoice_item(self, invoice_id, *, quantity=1, user=None):
        self.authenticate(user or self.manager)
        return self.client.post(
            self.url("cafe-invoice-item-list", pk=invoice_id),
            {
                "cafe_product": self.product.id,
                "quantity": quantity,
                "addon_ids": [],
                "notes": "",
            },
            format="json",
        )

    def test_customer_autocomplete_roles_and_minimum_query(self):
        customer_user = User.objects.create_user(
            username="cust_ali",
            password="Customer-pass-2026",
            phone="09121234567",
            first_name="علی",
            last_name="رضایی",
        )
        Customer.objects.create(
            user=customer_user, city="تهران", province="تهران"
        )
        second_user = User.objects.create_user(
            username="cust_sara",
            password="Customer-pass-2026",
            phone="09350001122",
            first_name="سارا",
        )
        Customer.objects.create(user=second_user, city="شیراز", province="فارس")

        self.authenticate(self.manager)
        for fragment in ("0912", "0912123", "0935000", "۰۹۱۲۱۲۳"):
            with self.subTest(fragment=fragment):
                self.assertEqual(
                    self.client.get(
                        self.url("cafe-customer-list"), {"q": fragment}
                    ).data,
                    [],
                )
        by_phone = self.client.get(
            self.url("cafe-customer-list"), {"q": "09121234567"}
        )
        self.assertEqual(by_phone.status_code, status.HTTP_200_OK)
        self.assertEqual(len(by_phone.data), 1)
        self.assertEqual(
            set(by_phone.data[0].keys()), {"id", "full_name", "phone"}
        )
        self.assertEqual(by_phone.data[0]["full_name"], "علی رضایی")
        self.assertEqual(by_phone.data[0]["phone"], "09121234567")
        by_persian_digits = self.client.get(
            self.url("cafe-customer-list"), {"q": "۰۹۱۲۱۲۳۴۵۶۷"}
        )
        self.assertEqual(len(by_persian_digits.data), 1)
        self.assertEqual(
            by_persian_digits.data[0]["phone"], "09121234567"
        )
        by_other_phone = self.client.get(
            self.url("cafe-customer-list"), {"q": "09350001122"}
        )
        self.assertEqual(
            [row["full_name"] for row in by_other_phone.data], ["سارا"]
        )
        for query in ("cust", "علی", "ع", "091", "09121234567x", ""):
            with self.subTest(query=query):
                self.assertEqual(
                    self.client.get(
                        self.url("cafe-customer-list"), {"q": query}
                    ).data,
                    [],
                )
        self.assertEqual(
            self.client.get(self.url("cafe-customer-list")).data, []
        )

        self.authenticate(self.cashier)
        self.assertEqual(
            self.client.get(
                self.url("cafe-customer-list"), {"q": "0912"}
            ).status_code,
            status.HTTP_200_OK,
        )
        self.authenticate(self.accountant)
        self.assertEqual(
            self.client.get(
                self.url("cafe-customer-list"), {"q": "0912"}
            ).status_code,
            status.HTTP_200_OK,
        )
        for user in (self.staff, self.outsider):
            self.authenticate(user)
            self.assertEqual(
                self.client.get(
                    self.url("cafe-customer-list"), {"q": "0912"}
                ).status_code,
                status.HTTP_403_FORBIDDEN,
            )

    def test_payment_methods_toggle_and_checkout_validation(self):
        self.authenticate(self.manager)
        listed = self.client.get(self.url("cafe-payment-method-list"))
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listed.data), 4)
        self.assertEqual(
            {row["code"] for row in listed.data},
            {"cash", "card", "card_to_card", "online"},
        )
        self.assertTrue(all(row["is_enabled"] for row in listed.data))
        self.assertTrue(all(row["label"] for row in listed.data))

        self.authenticate(self.cashier)
        self.assertEqual(
            self.client.get(self.url("cafe-payment-method-list")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-payment-method-list"),
                {"enabled_codes": ["card"]},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-payment-method-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        updated = self.client.patch(
            self.url("cafe-payment-method-list"),
            {"enabled_codes": ["card"]},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row["code"] for row in updated.data if row["is_enabled"]], ["card"]
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-payment-method-list"),
                {"enabled_codes": []},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-payment-method-list"),
                {"enabled_codes": ["bitcoin"]},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        invoice = self._create_invoice(user=self.cashier)
        self.assertEqual(invoice.status_code, status.HTTP_201_CREATED)
        item = self._add_invoice_item(invoice.data["id"], user=self.cashier)
        self.assertEqual(item.status_code, status.HTTP_201_CREATED)
        self.authenticate(self.cashier)
        cash_rejected = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice.data["id"]),
            {"payment_method": "cash"},
            format="json",
        )
        self.assertEqual(cash_rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment_method", cash_rejected.data)
        invoice_detail = self.client.get(
            self.url("cafe-invoice-detail", pk=invoice.data["id"])
        )
        self.assertEqual(invoice_detail.data["status"], "pending_payment")
        card_paid = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice.data["id"]),
            {"payment_method": "card"},
            format="json",
        )
        self.assertEqual(card_paid.status_code, status.HTTP_200_OK)
        self.assertEqual(card_paid.data["status"], "paid")

    def test_discount_policy_blocks_create_and_update(self):
        self.authenticate(self.cashier)
        self.assertEqual(
            self.client.get(self.url("cafe-operational-policies")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-operational-policies"),
                {"allow_discounts": False},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-operational-policies")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        patched = self.client.patch(
            self.url("cafe-operational-policies"),
            {"allow_discounts": False},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertFalse(patched.data["allow_discounts"])
        blocked_create = self._create_invoice(
            discount_type="percent", discount_value="10.00"
        )
        self.assertEqual(blocked_create.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount_type", blocked_create.data)

        invoice = self._create_invoice()
        self.assertEqual(invoice.status_code, status.HTTP_201_CREATED)
        added = self._add_invoice_item(invoice.data["id"])
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        blocked_update = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice.data["id"]),
            {"discount_type": "amount", "discount_value": "1000.00"},
            format="json",
        )
        self.assertEqual(blocked_update.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("discount_type", blocked_update.data)

        enabled = self.client.patch(
            self.url("cafe-operational-policies"),
            {"allow_discounts": True},
            format="json",
        )
        self.assertEqual(enabled.status_code, status.HTTP_200_OK)
        updated = self.client.patch(
            self.url("cafe-invoice-detail", pk=invoice.data["id"]),
            {"discount_type": "amount", "discount_value": "1000.00"},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(updated.data["discount_total"]), Decimal("1000.00"))

    def test_negative_stock_policy_blocks_checkout_until_enabled(self):
        self.authenticate(self.manager)
        patched = self.client.patch(
            self.url("cafe-operational-policies"),
            {"allow_negative_stock": False},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        invoice = self._create_invoice()
        self.assertEqual(invoice.status_code, status.HTTP_201_CREATED)
        added = self._add_invoice_item(invoice.data["id"], quantity=2)
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        blocked = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice.data["id"]),
            {"payment_method": "card"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("inventory", blocked.data)
        self.ingredient.refresh_from_db()
        self.assertEqual(self.ingredient.current_stock, Decimal("5.000"))
        pending = self.client.get(
            self.url("cafe-invoice-detail", pk=invoice.data["id"])
        )
        self.assertEqual(pending.data["status"], "pending_payment")

        self.client.patch(
            self.url("cafe-operational-policies"),
            {"allow_negative_stock": True},
            format="json",
        )
        paid = self.client.post(
            self.url("cafe-invoice-checkout", pk=invoice.data["id"]),
            {"payment_method": "card"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        self.ingredient.refresh_from_db()
        self.assertEqual(self.ingredient.current_stock, Decimal("-5.000"))

    def test_settings_endpoint_aggregates_and_validates(self):
        self.authenticate(self.manager)
        settings_resp = self.client.get(self.url("cafe-settings"))
        self.assertEqual(settings_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(settings_resp.data["timezone"], "Asia/Tehran")
        self.assertTrue(settings_resp.data["allow_negative_stock"])
        self.assertTrue(settings_resp.data["allow_discounts"])
        self.assertEqual(len(settings_resp.data["payment_methods"]), 4)
        self.assertEqual(
            set(settings_resp.data["enabled_payment_codes"]),
            {"cash", "card", "card_to_card", "online"},
        )

        self.authenticate(self.cashier)
        self.assertEqual(
            self.client.get(self.url("cafe-settings")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-settings"),
                {"brand_color": "#112233"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.url("cafe-settings")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        updated = self.client.patch(
            self.url("cafe-settings"),
            {
                "brand_color": "#112233",
                "tax_rate": "9.00",
                "timezone": "Asia/Tehran",
                "allow_discounts": False,
            },
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["brand_color"], "#112233")
        self.assertEqual(Decimal(str(updated.data["tax_rate"])), Decimal("9.00"))
        self.assertFalse(updated.data["allow_discounts"])
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.brand_color, "#112233")
        self.assertEqual(self.cafe.tax_rate, Decimal("9.00"))
        policies = self.client.get(self.url("cafe-operational-policies"))
        self.assertFalse(policies.data["allow_discounts"])

        self.assertEqual(
            self.client.patch(
                self.url("cafe-settings"),
                {"timezone": "Invalid/Zone"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-settings"),
                {"brand_color": "blue"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.url("cafe-settings"),
                {"tax_rate": "120.00"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_table_open_invoices_only_pending_invoices_of_that_table(self):
        from uuid import uuid4

        other_table = CafeTable.objects.create(cafe=self.cafe, table_number="8")
        order1 = CafeOrder.objects.create(
            cafe=self.cafe,
            table=self.table,
            session_token=uuid4(),
            order_number="ORD-OPEN-1",
            status=CafeOrder.Status.REGISTERED,
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )
        order2 = CafeOrder.objects.create(
            cafe=self.cafe,
            table=self.table,
            session_token=uuid4(),
            order_number="ORD-PAID-2",
            status=CafeOrder.Status.REGISTERED,
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )
        order3 = CafeOrder.objects.create(
            cafe=self.cafe,
            table=other_table,
            session_token=uuid4(),
            order_number="ORD-OPEN-3",
            status=CafeOrder.Status.REGISTERED,
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )
        open_invoice = CafeInvoice.objects.create(
            cafe=self.cafe,
            order=order1,
            invoice_number="INV-OPEN-1",
            status=CafeInvoice.Status.PENDING_PAYMENT,
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )
        CafeInvoice.objects.create(
            cafe=self.cafe,
            order=order2,
            invoice_number="INV-PAID-2",
            status=CafeInvoice.Status.PAID,
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )
        CafeInvoice.objects.create(
            cafe=self.cafe,
            order=order3,
            invoice_number="INV-OPEN-3",
            status=CafeInvoice.Status.PENDING_PAYMENT,
            subtotal=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )

        for user in (self.manager, self.cashier, self.accountant):
            self.authenticate(user)
            response = self.client.get(
                self.url("cafe-table-open-invoices", pk=self.table.pk)
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.data), 1)
            self.assertEqual(response.data[0]["id"], open_invoice.id)
            self.assertEqual(response.data[0]["invoice_number"], "INV-OPEN-1")
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(
                self.url("cafe-table-open-invoices", pk=self.table.pk)
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.get(
                self.url("cafe-table-open-invoices", pk=999999)
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )


class DigitalMenuPublicationTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.table = CafeTable.objects.create(cafe=self.cafe, table_number="5")
        self.coffee = ProductCategory.objects.create(
            cafe=self.cafe, name="قهوه", description="قهوه‌های دم", sort_order=1
        )
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.coffee,
            name="اسپرسو",
            price=Decimal("85000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.coffee,
            name="لاته",
            price=Decimal("110000"),
            status=CafeProduct.Status.UNAVAILABLE,
        )
        self.tea = CafeProduct.objects.create(
            cafe=self.cafe,
            name="چای",
            price=Decimal("40000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.milk = Addon.objects.create(
            cafe=self.cafe, name="شیر", price=Decimal("15000")
        )
        self.inactive_addon = Addon.objects.create(
            cafe=self.cafe,
            name="سیروپ",
            price=Decimal("20000"),
            status=Addon.Status.INACTIVE,
        )
        CafeProductAddon.objects.create(cafe_product=self.espresso, addon=self.milk)
        CafeProductAddon.objects.create(
            cafe_product=self.espresso, addon=self.inactive_addon
        )

    def contract_url(self):
        return reverse("public-cafe-menu", kwargs={"cafe_slug": self.cafe.slug})

    def table_menu_url(self):
        return reverse("cafe-table-qr-menu", kwargs={"qr_token": self.table.qr_token})

    def publish(self, **payload):
        self.authenticate(self.manager)
        return self.client.post(
            self.url("cafe-digital-menu-publication"), payload, format="json"
        )

    def test_manager_publishes_first_version(self):
        response = self.publish(note="نسخهٔ اول")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["is_published"])
        self.assertEqual(response.data["publication_version"], 1)
        self.assertIn("published_at", response.data)
        self.assertEqual(
            response.data["public_url"],
            f"{settings.FRONTEND_BASE_URL}/menu/{self.cafe.slug}",
        )
        publication = DigitalMenuPublication.objects.get(cafe=self.cafe)
        self.assertEqual(publication.version, 1)
        self.assertEqual(publication.published_by, self.manager)
        self.assertEqual(publication.note, "نسخهٔ اول")
        self.assertEqual(publication.scan_count, 0)
        self.assertEqual(
            [category["name"] for category in publication.snapshot["categories"]],
            ["قهوه"],
        )
        menu_settings = DigitalMenuSettings.objects.get(cafe=self.cafe)
        self.assertTrue(menu_settings.is_published)
        self.assertEqual(menu_settings.active_publication_id, publication.pk)

    def test_non_string_note_is_stored_as_text(self):
        response = self.publish(note=123)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            DigitalMenuPublication.objects.get(cafe=self.cafe).note, "123"
        )

    def test_publishing_again_bumps_version_and_freezes_previous_snapshot(self):
        self.publish()
        self.espresso.price = Decimal("95000")
        self.espresso.save(update_fields=["price"])
        CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.coffee,
            name="موکا",
            price=Decimal("120000"),
            status=CafeProduct.Status.PUBLISHED,
        )

        response = self.publish()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["publication_version"], 2)
        old, new = DigitalMenuPublication.objects.filter(cafe=self.cafe).order_by(
            "version"
        )
        self.assertEqual(old.version, 1)
        self.assertEqual(old.note, "")
        self.assertEqual(
            old.snapshot["categories"][0]["products"][0]["price"], "85000.00"
        )
        self.assertEqual(
            [product["name"] for product in new.snapshot["categories"][0]["products"]],
            ["اسپرسو", "لاته", "موکا"],
        )
        self.assertEqual(
            new.snapshot["categories"][0]["products"][0]["price"], "95000.00"
        )
        self.assertEqual(
            DigitalMenuSettings.objects.get(cafe=self.cafe).active_publication_id,
            new.pk,
        )

    def test_public_contract_menu_serves_snapshot_in_contract_shape(self):
        self.publish()
        self.espresso.name = "اسپرسو تغییرکرده"
        self.espresso.price = Decimal("999000")
        self.espresso.save(update_fields=["name", "price"])
        CafeProduct.objects.create(
            cafe=self.cafe,
            name="محصول جدید",
            price=Decimal("50000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.client.force_authenticate(user=None)

        response = self.client.get(self.contract_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cafe"]["slug"], self.cafe.slug)
        self.assertEqual(response.data["publication"]["version"], 1)
        self.assertIn("published_at", response.data["publication"])
        self.assertEqual(response.data["settings"]["theme"], "minimal")
        self.assertEqual(
            response.data["categories"],
            [
                {
                    "id": self.coffee.id,
                    "name": "قهوه",
                    "description": "قهوه‌های دم",
                    "sortOrder": 1,
                }
            ],
        )
        items = {item["name"]: item for item in response.data["items"]}
        self.assertEqual(set(items), {"اسپرسو", "لاته", "چای"})
        espresso = items["اسپرسو"]
        self.assertEqual(espresso["categoryId"], self.coffee.id)
        self.assertEqual(espresso["price"], "85000.00")
        self.assertTrue(espresso["available"])
        self.assertEqual(
            espresso["companions"],
            [{"id": self.milk.id, "name": "شیر", "price": "15000.00"}],
        )
        self.assertFalse(items["لاته"]["available"])
        self.assertIsNone(items["چای"]["categoryId"])

    def test_public_contract_menu_includes_companion_groups(self):
        group = CompanionGroup.objects.create(
            cafe=self.cafe, name="شیرهای همراه", min_select=1, max_select=1
        )
        CompanionGroupOption.objects.create(group=group, addon=self.milk)
        CafeProductCompanionGroup.objects.create(
            cafe_product=self.espresso, group=group
        )
        self.publish()
        self.client.force_authenticate(user=None)

        response = self.client.get(self.contract_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        items = {item["name"]: item for item in response.data["items"]}
        self.assertEqual(
            items["اسپرسو"]["companionGroups"],
            [
                {
                    "id": group.id,
                    "name": "شیرهای همراه",
                    "minSelect": 1,
                    "maxSelect": 1,
                    "companions": [
                        {
                            "id": self.milk.id,
                            "name": "شیر",
                            "price": "15000.00",
                        }
                    ],
                }
            ],
        )
        self.assertEqual(items["چای"]["companionGroups"], [])

    def test_settings_are_frozen_until_next_publication(self):
        self.publish()
        self.authenticate(self.manager)
        patch = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"theme": "editorial", "appearance": "dark"},
            format="json",
        )
        self.assertEqual(patch.status_code, status.HTTP_200_OK)
        self.assertTrue(patch.data["is_published"])
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=self.cafe).count(), 1
        )
        self.client.force_authenticate(user=None)

        old_shape = self.client.get(self.url("cafe-public-menu"))
        response = self.client.get(self.contract_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(old_shape.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["settings"]["theme"], "minimal")
        self.assertEqual(response.data["settings"]["appearance"], "light")
        self.assertEqual(old_shape.data["settings"]["theme"], "minimal")
        self.assertEqual(old_shape.data["settings"]["appearance"], "light")
        self.assertEqual(response.data["publication"]["version"], 1)
        self.assertEqual(old_shape.data["publication"]["version"], 1)

        self.publish()
        self.client.force_authenticate(user=None)
        republished = self.client.get(self.contract_url())

        self.assertEqual(republished.status_code, status.HTTP_200_OK)
        self.assertEqual(republished.data["settings"]["theme"], "editorial")
        self.assertEqual(republished.data["settings"]["appearance"], "dark")
        self.assertEqual(republished.data["publication"]["version"], 2)

    def test_old_public_menu_serves_snapshot_and_publication_meta(self):
        self.publish()
        self.espresso.name = "نام تازه"
        self.espresso.save(update_fields=["name"])
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url("cafe-public-menu"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["publication"]["version"], 1)
        self.assertIn("settings", response.data)
        self.assertEqual(
            [
                product["name"]
                for product in response.data["categories"][0]["products"]
            ],
            ["اسپرسو", "لاته"],
        )
        self.assertEqual(
            [product["name"] for product in response.data["uncategorized_products"]],
            ["چای"],
        )

    def test_table_qr_menu_serves_snapshot_with_table(self):
        self.publish()
        self.client.force_authenticate(user=None)

        response = self.client.get(self.table_menu_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["table"]["table_number"], "5")
        self.assertEqual(response.data["publication"]["version"], 1)
        self.assertEqual(
            response.data["categories"][0]["products"][0]["name"], "اسپرسو"
        )

    def test_public_routes_are_hidden_until_first_publication(self):
        self.client.force_authenticate(user=None)

        responses = (
            self.client.get(self.url("cafe-public-menu")),
            self.client.get(self.contract_url()),
            self.client.get(self.table_menu_url()),
        )

        for response in responses:
            self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
            self.assertIn("منتشر نشده", response.data["detail"])

    def test_unpublish_hides_menu_and_keeps_history(self):
        self.publish()
        self.authenticate(self.manager)

        response = self.client.post(self.url("cafe-digital-menu-unpublish"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["is_published"])
        menu_settings = DigitalMenuSettings.objects.get(cafe=self.cafe)
        self.assertFalse(menu_settings.is_published)
        self.assertIsNotNone(menu_settings.active_publication_id)
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=self.cafe).count(), 1
        )
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.contract_url()).status_code, 404)
        self.assertEqual(
            self.client.get(self.url("cafe-public-menu")).status_code, 404
        )
        self.assertEqual(self.client.get(self.table_menu_url()).status_code, 404)
        self.authenticate(self.manager)

        stats = self.client.get(self.url("cafe-digital-menu-stats"))

        self.assertEqual(stats.status_code, status.HTTP_200_OK)
        self.assertFalse(stats.data["is_published"])
        self.assertIsNone(stats.data["active_version"])
        self.assertEqual(len(stats.data["publications"]), 1)
        self.assertFalse(stats.data["publications"][0]["is_current"])

        republish = self.client.post(
            self.url("cafe-digital-menu-publication"), {}, format="json"
        )

        self.assertEqual(republish.status_code, status.HTTP_201_CREATED)
        self.assertEqual(republish.data["publication_version"], 2)
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(self.contract_url()).status_code, status.HTTP_200_OK
        )

    def test_stats_count_scans_per_active_publication(self):
        self.publish()
        self.client.force_authenticate(user=None)
        self.client.get(self.contract_url())
        self.client.get(self.contract_url())
        self.client.get(self.url("cafe-public-menu"))
        self.authenticate(self.manager)

        stats = self.client.get(self.url("cafe-digital-menu-stats"))

        self.assertEqual(stats.status_code, status.HTTP_200_OK)
        self.assertEqual(stats.data["total_scans"], 3)
        self.assertTrue(stats.data["is_published"])
        self.assertEqual(stats.data["active_version"], 1)
        self.assertEqual(len(stats.data["publications"]), 1)
        self.assertEqual(stats.data["publications"][0]["version"], 1)
        self.assertEqual(stats.data["publications"][0]["scan_count"], 3)
        self.assertTrue(stats.data["publications"][0]["is_current"])

        self.publish()
        self.client.force_authenticate(user=None)
        self.client.get(self.contract_url())
        self.authenticate(self.manager)

        stats = self.client.get(self.url("cafe-digital-menu-stats"))

        self.assertEqual(stats.data["total_scans"], 4)
        self.assertEqual(stats.data["active_version"], 2)
        self.assertEqual(
            [item["version"] for item in stats.data["publications"]], [2, 1]
        )
        self.assertEqual(stats.data["publications"][0]["scan_count"], 1)
        self.assertTrue(stats.data["publications"][0]["is_current"])
        self.assertEqual(stats.data["publications"][1]["scan_count"], 3)
        self.assertFalse(stats.data["publications"][1]["is_current"])

    def test_only_manager_can_manage_publication_and_settings(self):
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.post(
                self.url("cafe-digital-menu-publication"), {}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(self.url("cafe-digital-menu-unpublish")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-digital-menu-stats")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-digital-menu-settings")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-digital-menu-preview")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.staff_membership.role = CafeEmployee.Role.CASHIER
        self.staff_membership.save(update_fields=["role"])
        self.assertEqual(
            self.client.post(
                self.url("cafe-digital-menu-publication"), {}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.authenticate(self.outsider)
        self.assertEqual(
            self.client.get(self.url("cafe-digital-menu-stats")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.post(
                self.url("cafe-digital-menu-publication"), {}, format="json"
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_public_menu_routes_are_throttled_and_ignore_auth_headers(self):
        self.publish()
        self.client.force_authenticate(user=None)
        cache.clear()

        with patch.dict(
            ScopedRateThrottle.THROTTLE_RATES, {"cafe-qr": "1/min"}
        ):
            first = self.client.get(
                self.contract_url(), REMOTE_ADDR="203.0.113.10"
            )
            second = self.client.get(
                self.contract_url(), REMOTE_ADDR="203.0.113.10"
            )
            legacy = self.client.get(
                self.url("cafe-public-menu"),
                REMOTE_ADDR="203.0.113.11",
                HTTP_AUTHORIZATION="Bearer not-a-valid-token",
            )
            legacy_again = self.client.get(
                self.url("cafe-public-menu"), REMOTE_ADDR="203.0.113.11"
            )

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(legacy.status_code, status.HTTP_200_OK)
        self.assertEqual(
            legacy_again.status_code, status.HTTP_429_TOO_MANY_REQUESTS
        )

    def test_publication_from_another_cafe_is_ignored(self):
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_publication = publish_digital_menu(other_cafe)
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            is_published=True,
            active_publication=other_publication,
        )
        self.client.force_authenticate(user=None)

        self.assertEqual(
            self.client.get(self.contract_url()).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(self.url("cafe-public-menu")).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_settings_publish_toggle_uses_versioned_publication(self):
        self.authenticate(self.manager)
        initial = self.client.get(self.url("cafe-digital-menu-settings"))
        self.assertEqual(initial.status_code, status.HTTP_200_OK)
        self.assertFalse(initial.data["is_published"])

        published = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"is_published": True},
            format="json",
        )

        self.assertEqual(published.status_code, status.HTTP_200_OK)
        self.assertTrue(published.data["is_published"])
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=self.cafe).count(), 1
        )
        self.assertEqual(
            DigitalMenuSettings.objects.get(cafe=self.cafe).active_publication.version,
            1,
        )

        unchanged = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"theme": "modern", "is_published": True},
            format="json",
        )

        self.assertEqual(unchanged.status_code, status.HTTP_200_OK)
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=self.cafe).count(), 1
        )

        hidden = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"is_published": False},
            format="json",
        )

        self.assertEqual(hidden.status_code, status.HTTP_200_OK)
        self.assertFalse(hidden.data["is_published"])
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.contract_url()).status_code, 404)
        self.authenticate(self.manager)

        again = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"is_published": True},
            format="json",
        )

        self.assertEqual(again.status_code, status.HTTP_200_OK)
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=self.cafe).count(), 2
        )

    def test_settings_patch_repairs_published_row_without_publication(self):
        DigitalMenuSettings.objects.create(cafe=self.cafe, is_published=True)
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"theme": "modern"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_published"])
        publication = DigitalMenuPublication.objects.get(cafe=self.cafe)
        self.assertEqual(publication.version, 1)
        self.assertEqual(
            DigitalMenuSettings.objects.get(cafe=self.cafe).active_publication_id,
            publication.pk,
        )

    def test_settings_patch_rolls_back_when_publishing_fails(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe, theme="minimal", is_published=False
        )
        self.authenticate(self.manager)

        with patch(
            "apps.cafes.views.publish_digital_menu",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.patch(
                    self.url("cafe-digital-menu-settings"),
                    {"theme": "modern", "is_published": True},
                    format="json",
                )

        settings_obj = DigitalMenuSettings.objects.get(cafe=self.cafe)
        self.assertFalse(settings_obj.is_published)
        self.assertEqual(settings_obj.theme, "minimal")
        self.assertFalse(
            DigitalMenuPublication.objects.filter(cafe=self.cafe).exists()
        )

    def test_public_order_uses_published_snapshot_prices_and_addons(self):
        self.authenticate(self.manager)
        self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"ordering_enabled": True},
            format="json",
        )
        self.publish()
        self.espresso.name = "اسپرسو تازه"
        self.espresso.price = Decimal("999000")
        self.espresso.save(update_fields=["name", "price"])
        self.milk.price = Decimal("77000")
        self.milk.status = Addon.Status.INACTIVE
        self.milk.save(update_fields=["price", "status"])
        self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"ordering_enabled": False},
            format="json",
        )
        self.client.force_authenticate(user=None)

        response = self.client.post(
            reverse("cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}),
            {
                "table_number": "5",
                "items": [
                    {
                        "cafe_product": self.espresso.pk,
                        "quantity": 2,
                        "addon_ids": [self.milk.pk],
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        order = CafeOrder.objects.get(pk=response.data["id"])
        item = order.items.get()
        self.assertEqual(item.product_title, "اسپرسو")
        self.assertEqual(item.unit_price, Decimal("100000.00"))
        self.assertEqual(item.total_price, Decimal("200000.00"))
        addon = item.addons.get()
        self.assertEqual(addon.addon_title, "شیر")
        self.assertEqual(addon.price, Decimal("15000.00"))
        self.assertEqual(order.subtotal, Decimal("200000.00"))

    def test_public_order_rejects_items_added_after_publication(self):
        self.authenticate(self.manager)
        self.client.patch(
            self.url("cafe-digital-menu-settings"),
            {"ordering_enabled": True},
            format="json",
        )
        self.publish()
        added_later = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.coffee,
            name="موکا",
            price=Decimal("120000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        late_addon = Addon.objects.create(
            cafe=self.cafe, name="کارامل", price=Decimal("12000")
        )
        CafeProductAddon.objects.create(
            cafe_product=self.espresso, addon=late_addon
        )
        self.client.force_authenticate(user=None)
        url = reverse(
            "cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}
        )

        late_product = self.client.post(
            url,
            {
                "table_number": "5",
                "items": [{"cafe_product": added_later.pk, "quantity": 1}],
            },
            format="json",
        )
        late_addon_response = self.client.post(
            url,
            {
                "table_number": "5",
                "items": [
                    {
                        "cafe_product": self.espresso.pk,
                        "quantity": 1,
                        "addon_ids": [late_addon.pk],
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(
            late_product.status_code, status.HTTP_400_BAD_REQUEST, late_product.data
        )
        self.assertEqual(
            late_addon_response.status_code,
            status.HTTP_400_BAD_REQUEST,
            late_addon_response.data,
        )
        self.assertFalse(CafeOrder.objects.exists())

    def test_public_order_requires_active_publication(self):
        DigitalMenuSettings.objects.create(
            cafe=self.cafe,
            is_published=True,
            ordering_enabled=True,
            qr_mode=DigitalMenuSettings.QrMode.SINGLE,
            require_table_number=True,
        )
        payload = {
            "table_number": "5",
            "items": [{"cafe_product": self.espresso.pk, "quantity": 1}],
        }
        self.client.force_authenticate(user=None)

        blocked = self.client.post(
            reverse("cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}),
            payload,
            format="json",
        )

        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("منتشر نشده", str(blocked.data))

        self.publish()
        self.client.force_authenticate(user=None)

        allowed = self.client.post(
            reverse("cafe-public-order-create", kwargs={"cafe_slug": self.cafe.slug}),
            payload,
            format="json",
        )

        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED)
        self.assertEqual(allowed.data["status"], "pending_approval")


class DigitalMenuBackfillMigrationTests(APITestCase):
    def setUp(self):
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        state = loader.project_state()
        self.historical_apps = state.apps

    def _run_backfill(self):
        for name in (
            "0023_backfill_digital_menu_publications",
            "0026_fix_digital_menu_publication_backfill",
            "0029_repair_backfilled_digital_menu_snapshots",
        ):
            module = importlib.import_module(f"apps.cafes.migrations.{name}")
            if name.startswith("0023"):
                module.backfill_published_menus(self.historical_apps, None)
            elif name.startswith("0026"):
                module.backfill_published_menus(self.historical_apps, None)
            else:
                module.repair_backfilled_snapshots(self.historical_apps, None)

    def test_backfill_migrations_do_not_import_live_services(self):
        import inspect

        for name in (
            "0023_backfill_digital_menu_publications",
            "0026_fix_digital_menu_publication_backfill",
            "0029_repair_backfilled_digital_menu_snapshots",
        ):
            with self.subTest(migration=name):
                module = importlib.import_module(f"apps.cafes.migrations.{name}")
                source = inspect.getsource(module)
                self.assertNotIn("apps.cafes.services", source)
                self.assertNotIn("apps.cafes.models", source)
                self.assertNotIn("publish_digital_menu", source)

    def test_0023_backfill_creates_version_for_published_and_skips_hidden(self):
        published = Cafe.objects.create(
            name="کافه منتشرشده", slug="noop-published-cafe", mobile_phone="09120000021"
        )
        DigitalMenuSettings.objects.create(cafe=published, is_published=True)
        hidden = Cafe.objects.create(
            name="کافه پنهان", slug="noop-hidden-cafe", mobile_phone="09120000026"
        )
        DigitalMenuSettings.objects.create(cafe=hidden, is_published=False)

        module = importlib.import_module(
            "apps.cafes.migrations.0023_backfill_digital_menu_publications"
        )
        module.backfill_published_menus(self.historical_apps, None)

        settings_obj = DigitalMenuSettings.objects.get(cafe=published)
        self.assertIsNotNone(settings_obj.active_publication_id)
        self.assertEqual(settings_obj.active_publication.version, 1)
        self.assertIsNone(settings_obj.active_publication.published_by_id)
        self.assertFalse(
            DigitalMenuPublication.objects.filter(cafe=hidden).exists()
        )

    def test_repair_migration_fixes_stale_backfill_snapshot(self):
        cafe = Cafe.objects.create(
            name="کافه قدیمی", slug="stale-snapshot-cafe", mobile_phone="09120000027"
        )
        inactive_category = ProductCategory.objects.create(
            cafe=cafe, name="غیرفعال", is_active=False
        )
        CafeProduct.objects.create(
            cafe=cafe,
            category=inactive_category,
            name="محصول دستهٔ غیرفعال",
            price=Decimal("50000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        active_product = CafeProduct.objects.create(
            cafe=cafe,
            name="اسپرسو",
            price=Decimal("85000"),
            status=CafeProduct.Status.PUBLISHED,
            sort_order=3,
        )
        stale = DigitalMenuPublication.objects.create(
            cafe=cafe,
            version=1,
            published_by=None,
            note="نسخهٔ اولیه (انتقال منوهای منتشرشدهٔ قبلی)",
            snapshot={"cafe": {"slug": "stale-snapshot-cafe"}, "categories": []},
        )
        DigitalMenuSettings.objects.create(
            cafe=cafe,
            is_published=True,
            active_publication=stale,
        )

        module = importlib.import_module(
            "apps.cafes.migrations.0029_repair_backfilled_digital_menu_snapshots"
        )
        module.repair_backfilled_snapshots(self.historical_apps, None)

        stale.refresh_from_db()
        self.assertEqual(stale.snapshot["cafe"]["slug"], "stale-snapshot-cafe")
        rows = stale.snapshot["uncategorized_products"]
        self.assertEqual([row["name"] for row in rows], ["اسپرسو"])
        self.assertEqual(rows[0]["sort_order"], 3)
        self.assertEqual(rows[0]["id"], active_product.pk)
        self.assertNotIn(
            "محصول دستهٔ غیرفعال",
            [row["name"] for row in rows],
        )

        # A manually published snapshot is never rewritten.
        manual_cafe = Cafe.objects.create(
            name="کافه دستی", slug="manual-snapshot-cafe", mobile_phone="09120000028"
        )
        manual = DigitalMenuPublication.objects.create(
            cafe=manual_cafe,
            version=1,
            published_by=self._admin_user(),
            snapshot={"cafe": {"slug": "manual-snapshot-cafe"}},
        )
        DigitalMenuSettings.objects.create(
            cafe=manual_cafe, is_published=True, active_publication=manual
        )

        module.repair_backfilled_snapshots(self.historical_apps, None)

        manual.refresh_from_db()
        self.assertEqual(manual.snapshot, {"cafe": {"slug": "manual-snapshot-cafe"}})

    def _admin_user(self):
        user, _ = User.objects.get_or_create(username="snapshot_admin_user")
        return user

    def test_backfill_creates_missing_settings_and_advances_version(self):
        no_settings_cafe = Cafe.objects.create(
            name="کافه بدون تنظیمات", slug="no-settings-cafe", mobile_phone="09120000022"
        )
        CafeProduct.objects.create(
            cafe=no_settings_cafe,
            name="اسپرسو",
            price=Decimal("70000"),
            status=CafeProduct.Status.PUBLISHED,
        )

        history_cafe = Cafe.objects.create(
            name="کافه دارای تاریخچه", slug="history-cafe", mobile_phone="09120000023"
        )
        DigitalMenuSettings.objects.create(
            cafe=history_cafe, is_published=True, active_publication=None
        )
        DigitalMenuPublication.objects.create(
            cafe=history_cafe, version=1, snapshot={"cafe": {"slug": "history-cafe"}}
        )

        hidden_cafe = Cafe.objects.create(
            name="کافه بسته", slug="hidden-history-cafe", mobile_phone="09120000024"
        )
        DigitalMenuSettings.objects.create(cafe=hidden_cafe, is_published=False)
        DigitalMenuPublication.objects.create(
            cafe=hidden_cafe, version=1, snapshot={"cafe": {"slug": "hidden-history-cafe"}}
        )

        self._run_backfill()

        created_settings = DigitalMenuSettings.objects.get(cafe=no_settings_cafe)
        self.assertTrue(created_settings.is_published)
        publication = created_settings.active_publication
        self.assertIsNotNone(publication)
        self.assertEqual(publication.cafe_id, no_settings_cafe.pk)
        self.assertEqual(publication.version, 1)
        self.assertEqual(publication.note, "نسخهٔ اولیه (انتقال منوهای منتشرشدهٔ قبلی)")
        self.assertIsInstance(
            publication.snapshot["uncategorized_products"][0]["price"], str
        )
        self.assertEqual(
            publication.snapshot["uncategorized_products"][0]["price"], "70000.00"
        )

        history_settings = DigitalMenuSettings.objects.get(cafe=history_cafe)
        self.assertEqual(history_settings.active_publication.version, 2)
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=history_cafe).count(), 2
        )

        hidden_settings = DigitalMenuSettings.objects.get(cafe=hidden_cafe)
        self.assertFalse(hidden_settings.is_published)
        self.assertIsNone(hidden_settings.active_publication_id)
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=hidden_cafe).count(), 1
        )

        # Idempotent: a second run changes nothing.
        self._run_backfill()
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=no_settings_cafe).count(), 1
        )
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=history_cafe).count(), 2
        )

    def test_backfill_snapshot_matches_live_publication_snapshot(self):
        from .services import publish_digital_menu

        cafe = Cafe.objects.create(
            name="کافه مقایسه",
            slug="snapshot-compare-cafe",
            mobile_phone="09120000025",
            brand_color="#112233",
            description="توضیح",
        )
        DigitalMenuSettings.objects.create(
            cafe=cafe,
            is_published=True,
            active_publication=None,
            theme="modern",
            show_images=True,
        )
        category = ProductCategory.objects.create(
            cafe=cafe, name="قهوه", description="دم‌کردنی", sort_order=1
        )
        product = CafeProduct.objects.create(
            cafe=cafe,
            category=category,
            name="لاته",
            description="شیر و اسپرسو",
            price=Decimal("125000.50"),
            status=CafeProduct.Status.PUBLISHED,
        )
        milk = Addon.objects.create(
            cafe=cafe, name="شیر", description="اضافه", price=Decimal("12000")
        )
        CafeProductAddon.objects.create(cafe_product=product, addon=milk)
        group = CompanionGroup.objects.create(
            cafe=cafe, name="افزودنی", min_select=0, max_select=1
        )
        CompanionGroupOption.objects.create(group=group, addon=milk)
        CafeProductCompanionGroup.objects.create(cafe_product=product, group=group)

        self._run_backfill()
        migration_publication = DigitalMenuPublication.objects.get(cafe=cafe, version=1)

        live_publication = publish_digital_menu(cafe)

        self.assertEqual(live_publication.version, 2)
        self.assertEqual(
            migration_publication.snapshot, live_publication.snapshot
        )

    def test_backfill_publishes_auto_published_and_skips_hidden_cafes(self):
        auto_cafe = Cafe.objects.create(
            name="کافه خودکار", slug="auto-menu-cafe", mobile_phone="09120000011"
        )
        coffee = ProductCategory.objects.create(
            cafe=auto_cafe, name="قهوه", description="دم‌کردنی", sort_order=1
        )
        ProductCategory.objects.create(cafe=auto_cafe, name="خالی", sort_order=2)
        inactive_category = ProductCategory.objects.create(
            cafe=auto_cafe, name="غیرفعال", is_active=False, sort_order=3
        )
        espresso = CafeProduct.objects.create(
            cafe=auto_cafe,
            category=coffee,
            name="اسپرسو",
            price=Decimal("85000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        CafeProduct.objects.create(
            cafe=auto_cafe,
            category=inactive_category,
            name="محصول دسته غیرفعال",
            price=Decimal("45000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        latte = CafeProduct.objects.create(
            cafe=auto_cafe,
            category=coffee,
            name="لاته",
            price=Decimal("110000"),
            status=CafeProduct.Status.UNAVAILABLE,
        )
        tea = CafeProduct.objects.create(
            cafe=auto_cafe,
            name="چای",
            price=Decimal("40000"),
            status=CafeProduct.Status.PUBLISHED,
        )
        milk = Addon.objects.create(
            cafe=auto_cafe, name="شیر", price=Decimal("15000")
        )
        syrup = Addon.objects.create(
            cafe=auto_cafe,
            name="سیروپ",
            price=Decimal("20000"),
            status=Addon.Status.INACTIVE,
        )
        CafeProductAddon.objects.create(cafe_product=espresso, addon=milk)
        CafeProductAddon.objects.create(cafe_product=espresso, addon=syrup)
        group = CompanionGroup.objects.create(
            cafe=auto_cafe, name="افزودنی", min_select=0, max_select=2
        )
        CompanionGroupOption.objects.create(group=group, addon=milk)
        CompanionGroupOption.objects.create(group=group, addon=syrup)
        CafeProductCompanionGroup.objects.create(cafe_product=espresso, group=group)

        hidden_cafe = Cafe.objects.create(
            name="کافه بسته", slug="hidden-menu-cafe", mobile_phone="09120000012"
        )
        DigitalMenuSettings.objects.create(cafe=hidden_cafe, is_published=False)
        CafeProduct.objects.create(
            cafe=hidden_cafe,
            name="محصول",
            price=Decimal("50000"),
            status=CafeProduct.Status.PUBLISHED,
        )

        published_cafe = Cafe.objects.create(
            name="کافه منتشرشده", slug="published-menu-cafe", mobile_phone="09120000013"
        )
        DigitalMenuSettings.objects.create(cafe=published_cafe, is_published=True)
        CafeProduct.objects.create(
            cafe=published_cafe,
            name="محصول منتشرشده",
            price=Decimal("60000"),
            status=CafeProduct.Status.PUBLISHED,
        )

        self._run_backfill()

        auto_publication = DigitalMenuPublication.objects.get(cafe=auto_cafe)
        self.assertEqual(auto_publication.version, 1)
        snapshot = auto_publication.snapshot
        self.assertEqual(snapshot["cafe"]["slug"], "auto-menu-cafe")
        self.assertEqual(
            snapshot["settings"],
            {
                "theme": "minimal",
                "appearance": "light",
                "show_images": False,
                "show_prices": True,
                "show_unavailable": False,
                "ordering_enabled": False,
                "qr_mode": "single",
                "require_table_number": True,
                "complementary_color": "#c9a66b",
            },
        )
        self.assertEqual(
            [row["name"] for row in snapshot["categories"]], ["قهوه"]
        )
        category = snapshot["categories"][0]
        self.assertEqual(
            [row["name"] for row in category["products"]], ["اسپرسو", "لاته"]
        )
        espresso_row, latte_row = category["products"]
        self.assertEqual(espresso_row["price"], "85000.00")
        self.assertTrue(espresso_row["is_orderable"])
        self.assertEqual([addon["name"] for addon in espresso_row["addons"]], ["شیر"])
        self.assertEqual(
            espresso_row["companion_groups"],
            [
                {
                    "id": group.pk,
                    "name": "افزودنی",
                    "min_select": 0,
                    "max_select": 1,
                    "addons": [
                        {
                            "id": milk.pk,
                            "name": "شیر",
                            "description": "",
                            "price": "15000.00",
                        }
                    ],
                }
            ],
        )
        self.assertFalse(latte_row["is_orderable"])
        self.assertEqual(
            [row["name"] for row in snapshot["uncategorized_products"]], ["چای"]
        )
        all_snapshot_names = [
            row["name"]
            for category_row in snapshot["categories"]
            for row in category_row["products"]
        ] + [row["name"] for row in snapshot["uncategorized_products"]]
        self.assertNotIn("محصول دسته غیرفعال", all_snapshot_names)
        auto_settings = DigitalMenuSettings.objects.get(cafe=auto_cafe)
        self.assertTrue(auto_settings.is_published)
        self.assertEqual(auto_settings.active_publication_id, auto_publication.pk)

        published_publication = DigitalMenuPublication.objects.get(
            cafe=published_cafe
        )
        self.assertEqual(published_publication.version, 1)
        self.assertEqual(
            [
                row["name"]
                for row in published_publication.snapshot[
                    "uncategorized_products"
                ]
            ],
            ["محصول منتشرشده"],
        )
        self.assertEqual(
            DigitalMenuSettings.objects.get(
                cafe=published_cafe
            ).active_publication_id,
            published_publication.pk,
        )

        self.assertFalse(
            DigitalMenuPublication.objects.filter(cafe=hidden_cafe).exists()
        )
        hidden_settings = DigitalMenuSettings.objects.get(cafe=hidden_cafe)
        self.assertFalse(hidden_settings.is_published)
        self.assertIsNone(hidden_settings.active_publication_id)

        self._run_backfill()
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=auto_cafe).count(), 1
        )
        self.assertEqual(
            DigitalMenuPublication.objects.filter(cafe=published_cafe).count(), 1
        )

        public = self.client.get(
            reverse("public-cafe-menu", kwargs={"cafe_slug": auto_cafe.slug})
        )
        self.assertEqual(public.status_code, status.HTTP_200_OK)
        self.assertEqual(public.data["publication"]["version"], 1)
        self.assertEqual(
            [item["name"] for item in public.data["items"]],
            ["اسپرسو", "لاته", "چای"],
        )
        self.assertEqual(
            self.client.get(
                reverse("public-cafe-menu", kwargs={"cafe_slug": hidden_cafe.slug})
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )


class ExportImportAndBulkProductTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.category = ProductCategory.objects.create(
            cafe=self.cafe, name="نوشیدنی گرم"
        )
        self.other_category = ProductCategory.objects.create(
            cafe=self.cafe, name="کیک"
        )
        self.coffee = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="اسپرسو",
            price=Decimal("100000.00"),
            status=CafeProduct.Status.DRAFT,
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="لاته",
            price=Decimal("50000.00"),
            status=CafeProduct.Status.DRAFT,
        )
        self.milk = Ingredient.objects.create(
            cafe=self.cafe, name="شیر", unit=Ingredient.Unit.MILLILITER
        )
        self.bean = Ingredient.objects.create(
            cafe=self.cafe, name="دانه قهوه", unit=Ingredient.Unit.GRAM
        )
        self.inactive_syrup = Ingredient.objects.create(
            cafe=self.cafe,
            name="شربت غیرفعال",
            unit=Ingredient.Unit.MILLILITER,
            is_active=False,
        )

    def _recipe_file(self, rows):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["نام محصول", "نام ماده اولیه", "مقدار مصرف"])
        for row in rows:
            sheet.append(list(row))
        buffer = BytesIO()
        workbook.save(buffer)
        return SimpleUploadedFile(
            "recipes.xlsx",
            buffer.getvalue(),
            content_type=(
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ),
        )

    def test_recipe_import_creates_updates_and_bumps_versions(self):
        self.authenticate(self.manager)
        first = self.client.post(
            self.url("cafe-recipe-import"),
            {
                "file": self._recipe_file(
                    [
                        ("اسپرسو", "شیر", 100),
                        ("اسپرسو", "دانه قهوه", 18.5),
                        ("لاته", "شیر", 200),
                    ]
                )
            },
            format="multipart",
        )

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["rows"], 3)
        self.assertEqual(first.data["created"], 3)
        self.assertEqual(first.data["updated"], 0)
        self.assertEqual(first.data["unchanged"], 0)
        self.assertEqual(first.data["products"], 2)
        self.assertEqual(
            ProductRecipeItem.objects.filter(cafe_product=self.coffee).count(), 2
        )
        self.assertEqual(
            ProductRecipeItem.objects.get(
                cafe_product=self.coffee, ingredient=self.milk
            ).quantity,
            Decimal("100.000"),
        )
        self.coffee.refresh_from_db()
        self.latte.refresh_from_db()
        self.assertEqual(self.coffee.recipe_version, 2)
        self.assertEqual(self.latte.recipe_version, 2)

        second = self.client.post(
            self.url("cafe-recipe-import"),
            {
                "file": self._recipe_file(
                    [
                        ("اسپرسو", "شیر", 120),
                        ("اسپرسو", "دانه قهوه", 18.5),
                    ]
                )
            },
            format="multipart",
        )

        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(second.data["created"], 0)
        self.assertEqual(second.data["updated"], 1)
        self.assertEqual(second.data["unchanged"], 1)
        self.assertEqual(second.data["products"], 1)
        self.assertEqual(
            ProductRecipeItem.objects.get(
                cafe_product=self.coffee, ingredient=self.milk
            ).quantity,
            Decimal("120.000"),
        )
        self.coffee.refresh_from_db()
        self.latte.refresh_from_db()
        self.assertEqual(self.coffee.recipe_version, 3)
        self.assertEqual(self.latte.recipe_version, 2)

    def test_recipe_import_is_atomic_and_reports_row_errors(self):
        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-recipe-import"),
            {
                "file": self._recipe_file(
                    [
                        ("اسپرسو", "شیر", 100),
                        ("اسپرسو", "ناموجود", 10),
                        ("اسپرسو", "دانه قهوه", -5),
                        ("لاته", "شربت غیرفعال", 10),
                        ("اسپرسو", "شیر", 50),
                    ]
                )
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        errors = response.data["errors"]
        self.assertEqual(len(errors), 4)
        self.assertIn("ردیف 3", errors[0])
        self.assertIn("پیدا نشد", errors[0])
        self.assertIn("ردیف 4", errors[1])
        self.assertIn("بزرگ‌تر از صفر", errors[1])
        self.assertIn("ردیف 5", errors[2])
        self.assertIn("غیرفعال", errors[2])
        self.assertIn("ردیف 6", errors[3])
        self.assertIn("تکراری", errors[3])
        self.assertFalse(ProductRecipeItem.objects.filter(cafe_product=self.coffee).exists())
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.recipe_version, 1)

    def test_recipe_import_rejects_invalid_files_and_non_managers(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.authenticate(self.staff)
        denied = self.client.post(
            self.url("cafe-recipe-import"),
            {"file": self._recipe_file([("اسپرسو", "شیر", 10)])},
            format="multipart",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate(self.manager)
        missing = self.client.post(
            self.url("cafe-recipe-import"), {}, format="multipart"
        )
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        bad_extension = self.client.post(
            self.url("cafe-recipe-import"),
            {
                "file": SimpleUploadedFile(
                    "recipes.csv", b"a,b,c", content_type="text/csv"
                )
            },
            format="multipart",
        )
        self.assertEqual(bad_extension.status_code, status.HTTP_400_BAD_REQUEST)
        broken = self.client.post(
            self.url("cafe-recipe-import"),
            {
                "file": SimpleUploadedFile(
                    "recipes.xlsx", b"not-an-excel-file"
                )
            },
            format="multipart",
        )
        self.assertEqual(broken.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("معتبر نیست", str(broken.data))

    def test_bulk_update_rejects_archived_products(self):
        archived = CafeProduct.objects.create(
            cafe=self.cafe,
            name="Archived Bulk Product",
            price=Decimal("10000.00"),
            status=CafeProduct.Status.ARCHIVED,
        )
        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-product-bulk"),
            {"product_ids": [self.coffee.id, archived.id], "status": "published"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("product_ids", response.data)
        self.coffee.refresh_from_db()
        archived.refresh_from_db()
        self.assertEqual(self.coffee.status, CafeProduct.Status.DRAFT)
        self.assertEqual(archived.status, CafeProduct.Status.ARCHIVED)
        self.assertEqual(archived.price, Decimal("10000.00"))

    def test_recipe_import_skips_archived_products_and_accepts_float_noise(self):
        archived = CafeProduct.objects.create(
            cafe=self.cafe,
            name="Archived Recipe Product",
            price=Decimal("10000.00"),
            status=CafeProduct.Status.ARCHIVED,
        )
        self.authenticate(self.manager)
        rejected = self.client.post(
            self.url("cafe-recipe-import"),
            {"file": self._recipe_file([(archived.name, self.milk.name, 10)])},
            format="multipart",
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("errors", rejected.data)
        self.assertFalse(
            ProductRecipeItem.objects.filter(cafe_product=archived).exists()
        )
        accepted = self.client.post(
            self.url("cafe-recipe-import"),
            {
                "file": self._recipe_file(
                    [
                        (self.coffee.name, self.milk.name, 0.1 + 0.2),
                        (self.coffee.name, self.bean.name, 18.300000000000001),
                    ]
                )
            },
            format="multipart",
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertEqual(
            ProductRecipeItem.objects.get(
                cafe_product=self.coffee, ingredient=self.milk
            ).quantity,
            Decimal("0.300"),
        )

    def test_recipe_import_enforces_file_size_and_row_limits(self):
        self.authenticate(self.manager)
        with patch("apps.cafes.services.RECIPE_IMPORT_MAX_BYTES", 10):
            too_big = self.client.post(
                self.url("cafe-recipe-import"),
                {
                    "file": self._recipe_file(
                        [(self.coffee.name, self.milk.name, 10)]
                    )
                },
                format="multipart",
            )
        self.assertEqual(too_big.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", too_big.data)
        with patch("apps.cafes.services.RECIPE_IMPORT_MAX_ROWS", 1):
            too_many = self.client.post(
                self.url("cafe-recipe-import"),
                {
                    "file": self._recipe_file(
                        [
                            (self.coffee.name, self.milk.name, 10),
                            (self.coffee.name, self.bean.name, 20),
                        ]
                    )
                },
                format="multipart",
            )
        self.assertEqual(too_many.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", too_many.data)
        self.assertFalse(
            ProductRecipeItem.objects.filter(cafe_product=self.coffee).exists()
        )

    def test_bulk_update_status_category_and_prices(self):
        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-product-bulk"),
            {
                "product_ids": [self.coffee.id, self.latte.id],
                "status": CafeProduct.Status.PUBLISHED,
                "category": self.other_category.id,
                "price_change_type": "percent",
                "price_change_value": "10",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["updated_count"], 2)
        self.coffee.refresh_from_db()
        self.latte.refresh_from_db()
        self.assertEqual(self.coffee.status, CafeProduct.Status.PUBLISHED)
        self.assertEqual(self.latte.status, CafeProduct.Status.PUBLISHED)
        self.assertEqual(self.coffee.category_id, self.other_category.id)
        self.assertEqual(self.latte.category_id, self.other_category.id)
        self.assertEqual(self.coffee.price, Decimal("110000.00"))
        self.assertEqual(self.latte.price, Decimal("55000.00"))

        amount = self.client.post(
            self.url("cafe-product-bulk"),
            {
                "product_ids": [self.coffee.id],
                "category": None,
                "price_change_type": "amount",
                "price_change_value": "-10000",
            },
            format="json",
        )
        self.assertEqual(amount.status_code, status.HTTP_200_OK)
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.price, Decimal("100000.00"))
        self.assertIsNone(self.coffee.category_id)
        self.assertEqual(self.coffee.status, CafeProduct.Status.PUBLISHED)

    def test_recipe_import_rejects_workbook_without_rows(self):
        self.authenticate(self.manager)
        response = self.client.post(
            self.url("cafe-recipe-import"),
            {"file": self._recipe_file([])},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("هیچ ردیفی", str(response.data))

    def test_csv_export_escapes_formula_like_text(self):
        Ingredient.objects.create(
            cafe=self.cafe,
            name="=SUM(1,1)",
            unit=Ingredient.Unit.MILLILITER,
        )
        self.authenticate(self.manager)
        response = self.client.get(
            self.url("cafe-report-inventory"), {"export": "csv"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(
            "'=SUM(1,1)", response.content.decode("utf-8-sig")
        )

    def test_bulk_update_validates_and_rolls_back_on_error(self):
        from apps.cafes.models import Cafe as CafeModel

        other_cafe = CafeModel.objects.create(
            name="کافه دیگر", slug="other-cafe", city="تهران"
        )
        foreign_category = ProductCategory.objects.create(
            cafe=other_cafe, name="دسته بیگانه"
        )
        self.authenticate(self.staff)
        forbidden = self.client.post(
            self.url("cafe-product-bulk"),
            {"product_ids": [self.coffee.id], "status": "published"},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate(self.manager)
        invalid_payloads = [
            {"product_ids": [self.coffee.id]},
            {"product_ids": [], "status": "published"},
            {"product_ids": [999999], "status": "published"},
            {
                "product_ids": [self.coffee.id],
                "status": "published",
                "category": foreign_category.id,
            },
            {
                "product_ids": [self.coffee.id, self.latte.id],
                "status": "published",
                "price_change_type": "amount",
                "price_change_value": "-60000",
            },
            {
                "product_ids": [self.coffee.id],
                "price_change_type": "percent",
                "price_change_value": "-100",
            },
            {
                "product_ids": [self.coffee.id],
                "price_change_type": "percent",
                "price_change_value": "0",
            },
            {
                "product_ids": [self.coffee.id],
                "price_change_type": "percent",
                "price_change_value": "999999999999.99",
            },
            {
                "product_ids": [self.coffee.id],
                "price_change_type": "percent",
            },
            {
                "product_ids": [self.coffee.id],
                "price_change_value": "10",
            },
        ]
        for payload in invalid_payloads:
            response = self.client.post(
                self.url("cafe-product-bulk"), payload, format="json"
            )
            self.assertEqual(
                response.status_code, status.HTTP_400_BAD_REQUEST, payload
            )
        self.coffee.refresh_from_db()
        self.latte.refresh_from_db()
        self.assertEqual(self.coffee.status, CafeProduct.Status.DRAFT)
        self.assertEqual(self.coffee.price, Decimal("100000.00"))
        self.assertEqual(self.latte.price, Decimal("50000.00"))
        self.assertEqual(self.coffee.category_id, self.category.id)

    def test_report_csv_exports(self):
        self.authenticate(self.manager)
        report_headers = {
            "cafe-report-sales": "دوره,تعداد فاکتور,فروش",
            "cafe-report-products": "شناسه محصول,نام محصول,تعداد فروش,درآمد",
            "cafe-report-profitability": (
                "شناسه محصول,نام محصول,تعداد,درآمد,هزینه,سود ناخالص,درصد حاشیه سود"
            ),
            "cafe-report-inventory": (
                "شناسه ماده اولیه,نام,واحد,موجودی فعلی,حد هشدار,میانگین هزینه,ورودی,خروجی,تغییر خالص,کمبود موجودی,فعال"
            ),
            "cafe-report-shifts": (
                "شناسه شیفت,صندوق‌دار,وضعیت,برچسب صندوق,نقد ابتدای شیفت,شروع,پایان,نقد مورد انتظار,نقد شمارش‌شده,مغایرت نقد,فروش کل,تعداد فاکتور"
            ),
            "cafe-report-payments": "روش پرداخت,تعداد فاکتور,مبلغ",
            "cafe-report-expenses": "دسته هزینه,مبلغ,تعداد",
        }
        for url_name, expected_header in report_headers.items():
            response = self.client.get(
                self.url(url_name), {"export": "csv"}
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK, url_name)
            self.assertTrue(
                response["Content-Type"].startswith("text/csv"), url_name
            )
            self.assertIn("attachment;", response["Content-Disposition"])
            self.assertIn(".csv", response["Content-Disposition"])
            content = response.content.decode("utf-8-sig")
            self.assertEqual(
                content.splitlines()[0], expected_header, url_name
            )
        payments = self.client.get(
            self.url("cafe-report-payments"), {"export": "csv"}
        )
        self.assertIn("\nجمع,", payments.content.decode("utf-8-sig"))
        invalid = self.client.get(
            self.url("cafe-report-sales"), {"export": "xml"}
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        self.authenticate(self.staff)
        denied = self.client.get(
            self.url("cafe-report-sales"), {"export": "csv"}
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)


class StagedRecipeImportTests(CafeApiTestCase):
    def setUp(self):
        super().setUp()
        self.accountant = User.objects.create_user(
            username="recipe_accountant", password="Accountant-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.accountant, role=CafeEmployee.Role.ACCOUNTANT
        )
        self.category = ProductCategory.objects.create(
            cafe=self.cafe, name="نوشیدنی گرم"
        )
        self.espresso = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="اسپرسو",
            price=Decimal("100000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.latte = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="لاته",
            price=Decimal("120000.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        self.archived = CafeProduct.objects.create(
            cafe=self.cafe,
            category=self.category,
            name="قهوه بایگانی",
            price=Decimal("90000.00"),
            status=CafeProduct.Status.ARCHIVED,
        )
        self.milk = Ingredient.objects.create(
            cafe=self.cafe,
            name="شیر",
            unit=Ingredient.Unit.MILLILITER,
            average_cost=Decimal("2.5000"),
        )
        self.bean = Ingredient.objects.create(
            cafe=self.cafe,
            name="دانه قهوه",
            unit=Ingredient.Unit.GRAM,
            average_cost=Decimal("300.0000"),
        )
        self.inactive = Ingredient.objects.create(
            cafe=self.cafe,
            name="شربت غیرفعال",
            unit=Ingredient.Unit.MILLILITER,
            is_active=False,
        )

    def _file(self, rows, headers=None, filename="recipes.xlsx"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        if headers is not None:
            sheet.append(list(headers))
        else:
            sheet.append(["نام محصول", "نام ماده اولیه", "مقدار مصرف"])
        for row in rows:
            sheet.append(list(row))
        buffer = BytesIO()
        workbook.save(buffer)
        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if filename.endswith(".xlsx")
            else "application/octet-stream"
        )
        return SimpleUploadedFile(filename, buffer.getvalue(), content_type=content_type)

    def _upload(self, rows, headers=None):
        return self.client.post(
            self.url("cafe-recipe-import-job-list"),
            {"file": self._file(rows, headers=headers)},
            format="multipart",
        )

    def test_upload_stages_rows_with_statuses_and_input_errors(self):
        self.authenticate(self.manager)
        headers = [
            "نام محصول",
            "نام ماده اولیه",
            "مقدار مصرف",
            "خروجی",
            "واحد خروجی",
        ]
        response = self._upload(
            [
                ("اسپرسو", "شیر", 100, 1, "لیوان"),
                ("اسپرسو", "دانه قهوه", 18.5, None, None),
                ("اسپرسو", "شیر", 100, None, None),
                ("اسپرسو", "شیر", 120, None, None),
                ("ناموجود", "شیر", 10, None, None),
                ("لاته", "شیر", "abc", None, None),
                ("لاته", "دانه قهوه", 5, None, None),
                ("اسپرسو", "شربت غیرفعال", -1, None, None),
            ],
            headers=headers,
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        job = RecipeImportJob.objects.get(pk=response.data["id"])
        self.assertEqual(job.status, RecipeImportJob.Status.NEEDS_REVIEW)
        self.assertEqual(job.original_filename, "recipes.xlsx")
        self.assertEqual(job.total_rows, 8)
        self.assertEqual(job.valid_rows, 3)
        self.assertEqual(job.review_rows, 4)
        self.assertEqual(job.skipped_rows, 1)
        self.assertEqual(ProductRecipeItem.objects.count(), 0)

        rows = {row["row_number"]: row for row in response.data["rows"]}
        self.assertEqual(rows[2]["status"], "valid")
        self.assertEqual(rows[2]["yield_quantity"], "1.000")
        self.assertEqual(rows[2]["yield_unit"], "لیوان")
        self.assertEqual(rows[3]["status"], "valid")
        self.assertEqual(Decimal(rows[3]["quantity"]), Decimal("18.500"))
        self.assertEqual(rows[4]["status"], "duplicate")
        self.assertEqual(rows[4]["errors"], [])
        self.assertEqual(rows[5]["status"], "needs_review")
        self.assertIn("مقدار متفاوت", " ".join(rows[5]["errors"]))
        self.assertEqual(rows[6]["status"], "needs_review")
        self.assertIn("پیدا نشد", " ".join(rows[6]["errors"]))
        self.assertEqual(rows[7]["status"], "needs_review")
        self.assertIn("باید عدد باشد", " ".join(rows[7]["errors"]))
        self.assertEqual(rows[8]["status"], "valid")
        self.assertEqual(rows[9]["status"], "needs_review")
        self.assertIn("بزرگ‌تر از صفر", " ".join(rows[9]["errors"]))
        self.assertIn("غیرفعال", " ".join(rows[9]["errors"]))

        status_filtered = self.client.get(
            self.url("cafe-recipe-import-row-list", job_pk=job.pk),
            {"status": "needs_review"},
        )
        self.assertEqual(status_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(status_filtered.data), 4)

    def test_patch_row_resolves_review_and_validate_clears_job(self):
        self.authenticate(self.manager)
        created = self._upload(
            [
                ("اسپرسو", "شیر", 100),
                ("ناموجود", "شیر", 10),
                ("اسپرسو", "دانه قهوه", 1.2345),
            ]
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        job = RecipeImportJob.objects.get(pk=created.data["id"])
        rows = {row.row_number: row for row in job.rows.all()}
        self.assertEqual(job.review_rows, 2)

        fixed_product = self.client.patch(
            self.url(
                "cafe-recipe-import-row-detail",
                job_pk=job.pk,
                pk=rows[3].pk,
            ),
            {"product_name": "لاته"},
            format="json",
        )
        self.assertEqual(fixed_product.status_code, status.HTTP_200_OK)
        self.assertEqual(fixed_product.data["status"], "valid")
        job.refresh_from_db()
        self.assertEqual(job.review_rows, 1)
        self.assertEqual(job.valid_rows, 2)

        fixed_quantity = self.client.patch(
            self.url(
                "cafe-recipe-import-row-detail",
                job_pk=job.pk,
                pk=rows[4].pk,
            ),
            {"quantity": "2.5"},
            format="json",
        )
        self.assertEqual(fixed_quantity.status_code, status.HTTP_200_OK)
        self.assertEqual(fixed_quantity.data["status"], "valid")
        self.assertEqual(Decimal(fixed_quantity.data["quantity"]), Decimal("2.500"))

        ignored = self.client.patch(
            self.url(
                "cafe-recipe-import-row-detail",
                job_pk=job.pk,
                pk=rows[3].pk,
            ),
            {"is_ignored": True},
            format="json",
        )
        self.assertEqual(ignored.status_code, status.HTTP_200_OK)
        self.assertEqual(ignored.data["status"], "ignored")
        self.assertEqual(ignored.data["errors"], [])

        validated = self.client.post(
            self.url("cafe-recipe-import-job-validate", pk=job.pk)
        )
        self.assertEqual(validated.status_code, status.HTTP_200_OK)
        self.assertEqual(validated.data["status"], "validated")
        self.assertEqual(validated.data["review_rows"], 0)
        self.assertEqual(validated.data["skipped_rows"], 1)
        self.assertIsNotNone(validated.data["validated_at"])

        negative = self.client.patch(
            self.url(
                "cafe-recipe-import-row-detail",
                job_pk=job.pk,
                pk=rows[4].pk,
            ),
            {"quantity": "0"},
            format="json",
        )
        self.assertEqual(negative.status_code, status.HTTP_400_BAD_REQUEST)

    def test_commit_is_blocked_by_review_rows_and_applies_valid_rows(self):
        self.authenticate(self.manager)
        existing = ProductRecipeItem.objects.create(
            cafe_product=self.espresso, ingredient=self.milk, quantity=Decimal("100")
        )
        created = self._upload(
            [
                ("اسپرسو", "شیر", 100),
                ("اسپرسو", "دانه قهوه", 18),
                ("لاته", "شیر", 200),
                ("لاته", "ناموجود", 5),
            ]
        )
        job = RecipeImportJob.objects.get(pk=created.data["id"])
        unknown_row = job.rows.get(row_number=5)

        blocked = self.client.post(
            self.url("cafe-recipe-import-job-commit", pk=job.pk)
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("ردیف 5", " ".join(blocked.data["message"]))
        self.assertEqual(ProductRecipeItem.objects.count(), 1)
        self.espresso.refresh_from_db()
        self.assertEqual(self.espresso.recipe_version, 1)

        ignored = self.client.patch(
            self.url(
                "cafe-recipe-import-row-detail",
                job_pk=job.pk,
                pk=unknown_row.pk,
            ),
            {"is_ignored": True},
            format="json",
        )
        self.assertEqual(ignored.status_code, status.HTTP_200_OK)
        job.refresh_from_db()
        self.assertEqual(job.review_rows, 0)

        committed = self.client.post(
            self.url("cafe-recipe-import-job-commit", pk=job.pk)
        )
        self.assertEqual(committed.status_code, status.HTTP_200_OK, committed.data)
        self.assertEqual(committed.data["status"], "committed")
        self.assertIsNotNone(committed.data["committed_at"])
        self.assertEqual(committed.data["result"]["created"], 2)
        self.assertEqual(committed.data["result"]["updated"], 0)
        self.assertEqual(committed.data["result"]["unchanged"], 1)
        self.assertEqual(committed.data["result"]["ignored_rows"], 1)
        self.assertEqual(committed.data["result"]["products"], 2)

        existing.refresh_from_db()
        self.assertEqual(existing.quantity, Decimal("100.000"))
        self.assertEqual(
            ProductRecipeItem.objects.get(
                cafe_product=self.espresso, ingredient=self.bean
            ).quantity,
            Decimal("18.000"),
        )
        self.assertEqual(
            ProductRecipeItem.objects.get(
                cafe_product=self.latte, ingredient=self.milk
            ).quantity,
            Decimal("200.000"),
        )
        self.espresso.refresh_from_db()
        self.latte.refresh_from_db()
        self.assertEqual(self.espresso.recipe_version, 2)
        self.assertEqual(self.latte.recipe_version, 2)

        again = self.client.post(
            self.url("cafe-recipe-import-job-commit", pk=job.pk)
        )
        self.assertEqual(again.status_code, status.HTTP_400_BAD_REQUEST)
        locked = self.client.patch(
            self.url(
                "cafe-recipe-import-row-detail",
                job_pk=job.pk,
                pk=unknown_row.pk,
            ),
            {"is_ignored": False},
            format="json",
        )
        self.assertEqual(locked.status_code, status.HTTP_400_BAD_REQUEST)
        locked_validate = self.client.post(
            self.url("cafe-recipe-import-job-validate", pk=job.pk)
        )
        self.assertEqual(locked_validate.status_code, status.HTTP_400_BAD_REQUEST)

    def test_second_import_updates_changed_quantities_and_counts_unchanged(self):
        self.authenticate(self.manager)
        ProductRecipeItem.objects.create(
            cafe_product=self.espresso, ingredient=self.milk, quantity=Decimal("100")
        )
        first = self._upload([("اسپرسو", "شیر", 150)])
        job = RecipeImportJob.objects.get(pk=first.data["id"])
        committed = self.client.post(
            self.url("cafe-recipe-import-job-commit", pk=job.pk)
        )
        self.assertEqual(committed.status_code, status.HTTP_200_OK)
        self.assertEqual(committed.data["result"]["updated"], 1)
        self.assertEqual(committed.data["result"]["created"], 0)
        self.assertEqual(committed.data["result"]["unchanged"], 0)
        self.espresso.refresh_from_db()
        self.assertEqual(self.espresso.recipe_version, 2)

        second = self._upload([("اسپرسو", "شیر", 150)])
        job2 = RecipeImportJob.objects.get(pk=second.data["id"])
        committed2 = self.client.post(
            self.url("cafe-recipe-import-job-commit", pk=job2.pk)
        )
        self.assertEqual(committed2.status_code, status.HTTP_200_OK)
        self.assertEqual(committed2.data["result"]["unchanged"], 1)
        self.assertEqual(committed2.data["result"]["products"], 0)
        self.espresso.refresh_from_db()
        self.assertEqual(self.espresso.recipe_version, 2)

    def test_library_lists_non_archived_products_with_costs_and_filters(self):
        ProductRecipeItem.objects.create(
            cafe_product=self.espresso, ingredient=self.milk, quantity=Decimal("100")
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.espresso, ingredient=self.bean, quantity=Decimal("18")
        )
        ProductRecipeItem.objects.create(
            cafe_product=self.archived, ingredient=self.milk, quantity=Decimal("50")
        )
        self.authenticate(self.accountant)

        response = self.client.get(self.url("cafe-recipe-library"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        by_name = {item["product_name"]: item for item in response.data["products"]}
        self.assertEqual(set(by_name), {"اسپرسو", "لاته"})
        espresso = by_name["اسپرسو"]
        self.assertTrue(espresso["is_complete"])
        self.assertEqual(espresso["total_cost"], Decimal("5650.00"))
        milk_line = next(
            item for item in espresso["ingredients"] if item["ingredient_name"] == "شیر"
        )
        self.assertEqual(milk_line["unit_cost"], Decimal("2.5000"))
        self.assertEqual(milk_line["line_cost"], Decimal("250.00"))
        self.assertFalse(by_name["لاته"]["is_complete"])
        self.assertEqual(by_name["لاته"]["total_cost"], Decimal("0.00"))

        only_incomplete = self.client.get(
            self.url("cafe-recipe-library"), {"incomplete": "true"}
        )
        self.assertEqual(
            [item["product_name"] for item in only_incomplete.data["products"]],
            ["لاته"],
        )
        only_complete = self.client.get(
            self.url("cafe-recipe-library"), {"incomplete": "false"}
        )
        self.assertEqual(
            [item["product_name"] for item in only_complete.data["products"]],
            ["اسپرسو"],
        )
        searched = self.client.get(self.url("cafe-recipe-library"), {"q": "لاته"})
        self.assertEqual(searched.data["count"], 1)
        self.assertEqual(searched.data["products"][0]["product_name"], "لاته")

    def test_access_and_invalid_files(self):
        self.authenticate(self.staff)
        denied_read = self.client.get(self.url("cafe-recipe-library"))
        self.assertEqual(denied_read.status_code, status.HTTP_403_FORBIDDEN)
        denied_upload = self._upload([("اسپرسو", "شیر", 100)])
        self.assertEqual(denied_upload.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate(self.accountant)
        self.assertEqual(
            self.client.get(self.url("cafe-recipe-library")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self._upload([("اسپرسو", "شیر", 100)]).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        missing_column = self._upload(
            [("اسپرسو", "شیر")], headers=["نام محصول", "نام ماده اولیه"]
        )
        self.assertEqual(missing_column.status_code, status.HTTP_400_BAD_REQUEST)
        header_only = self._upload([])
        self.assertEqual(header_only.status_code, status.HTTP_400_BAD_REQUEST)
        bad_extension = self.client.post(
            self.url("cafe-recipe-import-job-list"),
            {"file": self._file([("اسپرسو", "شیر", 100)], filename="recipes.csv")},
            format="multipart",
        )
        self.assertEqual(bad_extension.status_code, status.HTTP_400_BAD_REQUEST)
        good = self._upload([("اسپرسو", "شیر", 100)])
        self.assertEqual(good.status_code, status.HTTP_201_CREATED)
        missing_file = self.client.post(
            self.url("cafe-recipe-import-job-list"), {}, format="multipart"
        )
        self.assertEqual(missing_file.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RecipeImportJob.objects.count(), 1)
        self.assertEqual(RecipeImportRow.objects.count(), 1)

    def test_other_cafe_cannot_read_job_or_rows(self):
        self.authenticate(self.manager)
        created = self._upload([("اسپرسو", "شیر", 100)])
        job_id = created.data["id"]
        other_cafe = Cafe.objects.create(name="کافه دوم", slug="second-cafe")
        other_manager = User.objects.create_user(
            username="second_manager", password="Second-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=other_cafe,
            user=other_manager,
            role=CafeEmployee.Role.MANAGER,
        )
        self.authenticate(other_manager)
        self.assertEqual(
            self.client.get(
                reverse(
                    "cafe-recipe-import-job-detail",
                    kwargs={"cafe_slug": "second-cafe", "pk": job_id},
                )
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        row_id = RecipeImportRow.objects.get(job_id=job_id).pk
        self.assertEqual(
            self.client.patch(
                reverse(
                    "cafe-recipe-import-row-detail",
                    kwargs={"cafe_slug": "second-cafe", "job_pk": job_id, "pk": row_id},
                ),
                {"is_ignored": True},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_yield_input_errors_are_cleared_after_patch(self):
        self.authenticate(self.manager)
        headers = ["نام محصول", "نام ماده اولیه", "مقدار مصرف", "بازده"]
        created = self._upload([("اسپرسو", "شیر", 100, "صفر")], headers=headers)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        job = RecipeImportJob.objects.get(pk=created.data["id"])
        row = job.rows.get()
        self.assertEqual(row.status, RecipeImportRow.Status.NEEDS_REVIEW)
        self.assertIn("باید عدد باشد", " ".join(row.errors))

        fixed = self.client.patch(
            self.url("cafe-recipe-import-row-detail", job_pk=job.pk, pk=row.pk),
            {"yield_quantity": "2.5"},
            format="json",
        )
        self.assertEqual(fixed.status_code, status.HTTP_200_OK)
        self.assertEqual(fixed.data["status"], "valid")
        self.assertEqual(fixed.data["errors"], [])
        self.assertEqual(Decimal(fixed.data["yield_quantity"]), Decimal("2.500"))


class ImageCleanupTests(APITestCase):
    def test_replacing_or_deleting_images_removes_old_files(self):
        import os
        import shutil
        import tempfile

        from django.core.files.base import ContentFile
        from django.test import override_settings

        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        with override_settings(MEDIA_ROOT=media_root):
            cafe = Cafe.objects.create(name="کافه تصویر", slug="image-cafe")
            with self.captureOnCommitCallbacks(execute=True):
                cafe.logo.save("logo-one.png", ContentFile(b"one"), save=True)
            first_logo = cafe.logo.path
            with self.captureOnCommitCallbacks(execute=True):
                cafe.logo.save("logo-two.png", ContentFile(b"two"), save=True)
            self.assertFalse(os.path.exists(first_logo))
            second_logo = cafe.logo.path

            product = CafeProduct.objects.create(
                cafe=cafe, name="اسپرسو", price=85000
            )
            with self.captureOnCommitCallbacks(execute=True):
                product.image.save("product-one.jpg", ContentFile(b"one"), save=True)
            first_image = product.image.path
            with self.captureOnCommitCallbacks(execute=True):
                product.image.save("product-two.jpg", ContentFile(b"two"), save=True)
            self.assertFalse(os.path.exists(first_image))
            second_image = product.image.path

            with self.captureOnCommitCallbacks(execute=True):
                product.delete()
            self.assertFalse(os.path.exists(second_image))
            with self.captureOnCommitCallbacks(execute=True):
                cafe.delete()
            self.assertFalse(os.path.exists(second_logo))

    def test_file_survives_a_rolled_back_save_and_stale_update_fields(self):
        import os
        import shutil
        import tempfile

        from django.core.files.base import ContentFile
        from django.db import transaction
        from django.test import override_settings

        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        with override_settings(MEDIA_ROOT=media_root):
            cafe = Cafe.objects.create(name="کافه تصویر", slug="image-cafe")
            with self.captureOnCommitCallbacks(execute=True):
                cafe.logo.save("logo-one.png", ContentFile(b"one"), save=True)
            first_logo = cafe.logo.path
            stale = Cafe.objects.get(pk=cafe.pk)

            with self.captureOnCommitCallbacks(execute=True):
                with self.assertRaises(RuntimeError):
                    with transaction.atomic():
                        cafe.logo.save("logo-two.png", ContentFile(b"two"), save=True)
                        raise RuntimeError("rollback")
            cafe.refresh_from_db()
            self.assertEqual(cafe.logo.name, stale.logo.name)
            self.assertTrue(os.path.exists(first_logo))

            with self.captureOnCommitCallbacks(execute=True):
                cafe.logo.save("logo-three.png", ContentFile(b"three"), save=True)
            current_logo = cafe.logo.path
            # The stale instance still holds the old name but does not write
            # the logo field, so the current file must not be touched.
            stale.name = "کافه تغییرنام‌یافته"
            stale.save(update_fields=["name"])
            self.assertTrue(os.path.exists(current_logo))
            self.assertEqual(
                Cafe.objects.get(pk=cafe.pk).logo.name, cafe.logo.name
            )

    def test_file_still_referenced_by_another_row_is_kept(self):
        import os
        import shutil
        import tempfile

        from django.core.files.base import ContentFile
        from django.test import override_settings

        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        with override_settings(MEDIA_ROOT=media_root):
            first = Cafe.objects.create(name="اول", slug="image-first")
            with self.captureOnCommitCallbacks(execute=True):
                first.logo.save("shared.png", ContentFile(b"shared"), save=True)
            shared_name = first.logo.name
            shared_path = first.logo.path
            second = Cafe.objects.create(name="دوم", slug="image-second")
            second.logo.name = shared_name
            second.save(update_fields=["logo"])

            with self.captureOnCommitCallbacks(execute=True):
                first.logo.save("replacement.png", ContentFile(b"new"), save=True)

            self.assertTrue(os.path.exists(shared_path))


class RoasteryImageCleanupTests(APITestCase):
    def test_replacing_or_deleting_roastery_images_removes_old_files(self):
        import os
        import shutil
        import tempfile

        from django.core.files.base import ContentFile
        from django.test import override_settings

        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        with override_settings(MEDIA_ROOT=media_root):
            owner = User.objects.create_user(username="image_owner")
            roastery = Roastery.objects.create(owner=owner, name="رستری تصویر")
            with self.captureOnCommitCallbacks(execute=True):
                roastery.avatar.save("avatar-one.png", ContentFile(b"one"), save=True)
            first_avatar = roastery.avatar.path
            with self.captureOnCommitCallbacks(execute=True):
                roastery.avatar.save("avatar-two.png", ContentFile(b"two"), save=True)
            self.assertFalse(os.path.exists(first_avatar))
            second_avatar = roastery.avatar.path

            product = RoasteryProduct.objects.create(
                roastery=roastery, name="محصول تصویر"
            )
            with self.captureOnCommitCallbacks(execute=True):
                product.image.save("roast-one.jpg", ContentFile(b"one"), save=True)
            first_image = product.image.path
            with self.captureOnCommitCallbacks(execute=True):
                product.image.save("roast-two.jpg", ContentFile(b"two"), save=True)
            self.assertFalse(os.path.exists(first_image))
            second_image = product.image.path

            with self.captureOnCommitCallbacks(execute=True):
                product.delete()
            self.assertFalse(os.path.exists(second_image))
            with self.captureOnCommitCallbacks(execute=True):
                roastery.delete()
            self.assertFalse(os.path.exists(second_avatar))


class WorkspaceListTests(CafeApiTestCase):
    url = reverse("cafe-workspaces")

    def test_anonymous_request_is_rejected(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_without_membership_gets_empty_list(self):
        self.authenticate(self.outsider)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_returns_only_active_workspaces_with_managers_first(self):
        user = User.objects.create_user(
            username="multi_workspace", password="Multi-pass-2026"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=user, role=CafeEmployee.Role.CASHIER
        )
        second_cafe = Cafe.objects.create(
            name="کافه دوم", slug="second-cafe", city="تهران"
        )
        CafeEmployee.objects.create(
            cafe=second_cafe, user=user, role=CafeEmployee.Role.MANAGER
        )
        suspended_cafe = Cafe.objects.create(
            name="کافه تعلیق‌شده",
            slug="suspended-cafe",
            city="تهران",
            status=Cafe.Status.SUSPENDED,
        )
        CafeEmployee.objects.create(
            cafe=suspended_cafe, user=user, role=CafeEmployee.Role.MANAGER
        )
        inactive_membership_cafe = Cafe.objects.create(
            name="کافه سوم", slug="third-cafe", city="تهران"
        )
        CafeEmployee.objects.create(
            cafe=inactive_membership_cafe,
            user=user,
            role=CafeEmployee.Role.MANAGER,
            is_active=False,
        )
        self.authenticate(user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            [
                {"slug": "second-cafe", "name": "کافه دوم", "role": "manager"},
                {"slug": "sample-cafe", "name": "کافه نمونه", "role": "cashier"},
            ],
        )

