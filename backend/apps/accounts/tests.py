from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

User = get_user_model()


class LoginTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="cafe_owner", password="S3cret-pass-2024", phone="09121234567"
        )

    def test_login_with_username_returns_tokens_and_profile(self):
        response = self.client.post(
            reverse("auth-login"),
            {"username": "cafe_owner", "password": "S3cret-pass-2024"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["username"], "cafe_owner")

    def test_login_with_phone_number(self):
        response = self.client.post(
            reverse("auth-login"),
            {"username": "09121234567", "password": "S3cret-pass-2024"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_rejects_wrong_password(self):
        response = self.client.post(
            reverse("auth-login"),
            {"username": "cafe_owner", "password": "wrong"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProfileTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="supplier", password="An0ther-pass-77"
        )
        self.client.force_authenticate(self.user)

    def test_me_returns_current_user(self):
        response = self.client.get(reverse("auth-me"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "supplier")

    def test_patch_updates_allowed_fields(self):
        response = self.client.patch(
            reverse("auth-me"), {"first_name": "مریم"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "مریم")

    def test_change_password_rejects_wrong_current_password(self):
        response = self.client.post(
            reverse("auth-change-password"),
            {"current_password": "nope", "new_password": "Br4nd-new-pass"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_change_password_succeeds(self):
        response = self.client.post(
            reverse("auth-change-password"),
            {"current_password": "An0ther-pass-77", "new_password": "Br4nd-new-pass-19"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Br4nd-new-pass-19"))


class DevSessionLoginTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="dev_tester", password="Dev-pass-2024", phone="09351234567"
        )

    def test_session_login_sets_cookie_and_authenticates_requests(self):
        response = self.client.post(
            reverse("auth-session-login"),
            {"username": "dev_tester", "password": "Dev-pass-2024"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("sessionid", response.cookies)

        profile = self.client.get(reverse("auth-me"))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data["username"], "dev_tester")

    def test_session_login_is_unavailable_when_disabled(self):
        with self.settings(DEV_SESSION_AUTH=False):
            response = self.client.post(
                reverse("auth-session-login"),
                {"username": "dev_tester", "password": "Dev-pass-2024"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class AuthThrottleTests(APITestCase):
    """Credential entry points stop accepting attempts after the rate limit."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="throttle_user", password="Thr0ttle-pass-2024"
        )

    def test_login_is_blocked_after_rate_limit(self):
        url = reverse("auth-login")
        payload = {"username": "throttle_user", "password": "wrong"}
        with patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"auth-login": "2/min"}):
            first = self.client.post(url, payload, format="json")
            second = self.client.post(url, payload, format="json")
            blocked = self.client.post(url, payload, format="json")

        self.assertEqual(first.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_login_with_correct_password_is_blocked_after_rate_limit(self):
        url = reverse("auth-login")
        payload = {"username": "throttle_user", "password": "Thr0ttle-pass-2024"}
        with patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"auth-login": "1/min"}):
            allowed = self.client.post(url, payload, format="json")
            blocked = self.client.post(url, payload, format="json")

        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_register_is_blocked_after_rate_limit(self):
        url = reverse("auth-register")
        payload = {
            "username": "new_shop",
            "email": "new_shop@example.com",
            "phone": "09120000000",
            "password": "N3w-shop-pass-2024",
            "password_confirm": "N3w-shop-pass-2024",
        }
        with patch.object(
            ScopedRateThrottle, "THROTTLE_RATES", {"auth-register": "1/hour"}
        ):
            created = self.client.post(url, payload, format="json")
            blocked = self.client.post(url, payload, format="json")

        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_unlimited_actions_are_not_throttled(self):
        self.client.force_authenticate(self.user)
        with patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"auth-login": "1/min"}):
            for _ in range(3):
                response = self.client.get(reverse("auth-me"))
                self.assertEqual(response.status_code, status.HTTP_200_OK)


class PhoneUniquenessTests(APITestCase):
    """A phone number belongs to one account only."""

    def setUp(self):
        cache.clear()

    def test_database_rejects_a_second_account_with_the_same_phone(self):
        User.objects.create_user(username="first_shop", phone="09121112233")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="second_shop", phone="09121112233")

    def test_blank_phone_may_repeat(self):
        User.objects.create_user(username="staff_one", phone="")
        User.objects.create_user(username="staff_two", phone="")

    def test_registration_rejects_a_used_phone(self):
        User.objects.create_user(username="owner_one", phone="09124445566")

        response = self.client.post(
            reverse("auth-register"),
            {
                "username": "owner_two",
                "email": "owner_two@example.com",
                "phone": "09124445566",
                "password": "Own3r-two-pass-2024",
                "password_confirm": "Own3r-two-pass-2024",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)

    def test_profile_update_rejects_a_used_phone(self):
        User.objects.create_user(username="holder", phone="09127778899")
        user = User.objects.create_user(username="editor", phone="09120001122")
        self.client.force_authenticate(user)

        response = self.client.patch(
            reverse("auth-me"), {"phone": "09127778899"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)


class CustomerProfileTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="customer_user", password="Cust0mer-pass-2026"
        )
        self.client.force_authenticate(self.user)
        self.url = reverse("customer-profile")

    def test_authentication_is_required(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_returns_defaults_without_creating_a_row(self):
        from apps.accounts.models import Customer

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Customer.objects.filter(user=self.user).exists())
        self.assertIsNone(response.data["id"])
        self.assertIsNone(response.data["birth_date"])
        self.assertIsNone(response.data["latitude"])
        self.assertIsNone(response.data["longitude"])

        staff = User.objects.create_user(
            username="staff_reader", password="Staff-pass-2026", is_staff=True
        )
        self.client.force_authenticate(staff)
        staff_response = self.client.get(self.url)
        self.assertEqual(staff_response.status_code, status.HTTP_200_OK)
        self.assertFalse(Customer.objects.filter(user=staff).exists())

    def test_patch_creates_the_profile_and_returns_its_id(self):
        from apps.accounts.models import Customer

        response = self.client.patch(
            self.url, {"city": "تهران"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Customer.objects.filter(user=self.user).exists())
        self.assertEqual(response.data["city"], "تهران")
        self.assertEqual(
            response.data["id"], Customer.objects.get(user=self.user).pk
        )

    def test_patch_updates_birth_date_address_and_coordinates(self):
        from decimal import Decimal

        response = self.client.patch(
            self.url,
            {
                "birth_date": "1990-05-10",
                "province": "تهران",
                "city": "تهران",
                "default_address": "خیابان ولیعصر",
                "latitude": "35.689200",
                "longitude": "51.389000",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        profile = self.user.customer_profile
        profile.refresh_from_db()
        self.assertEqual(str(profile.birth_date), "1990-05-10")
        self.assertEqual(profile.province, "تهران")
        self.assertEqual(profile.latitude, Decimal("35.689200"))
        self.assertEqual(profile.longitude, Decimal("51.389000"))
        self.assertEqual(response.data["birth_date"], "1990-05-10")

    def test_coordinates_are_validated_as_a_pair_in_range(self):
        cases = (
            {"latitude": "91", "longitude": "51"},
            {"latitude": "-91", "longitude": "51"},
            {"latitude": "35", "longitude": "181"},
            {"latitude": "35", "longitude": "-181"},
            {"latitude": "35.689200"},
            {"longitude": "51.389000"},
        )
        for payload in cases:
            with self.subTest(payload=payload):
                response = self.client.patch(self.url, payload, format="json")

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            self.user.customer_profile.__class__.objects.filter(
                user=self.user
            ).exclude(latitude__isnull=True).exists()
        )

    def test_invalid_operations_and_dates_are_rejected(self):
        bad_date = self.client.patch(
            self.url, {"birth_date": "not-a-date"}, format="json"
        )

        self.assertEqual(bad_date.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("birth_date", bad_date.data)

        self.client.force_authenticate(self.user)
        put = self.client.put(self.url, {}, format="json")
        self.assertEqual(put.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class RegistrationAndEmailTests(APITestCase):
    """Public registration fields and email validation rules."""

    def setUp(self):
        cache.clear()

    def payload(self, **overrides):
        data = {
            "username": "email_user",
            "phone": "09121110000",
            "password": "Em4il-pass-2026",
        }
        data.update(overrides)
        return data

    def test_registration_accepts_optional_email_and_normalizes_it(self):
        response = self.client.post(
            reverse("auth-register"),
            self.payload(email="  User@Example.COM "),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        user = User.objects.get(username="email_user")
        self.assertEqual(user.email, "user@example.com")
        self.assertEqual(response.data["user"]["email"], "user@example.com")

    def test_registration_works_without_email_or_password_confirm(self):
        response = self.client.post(
            reverse("auth-register"), self.payload(), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(User.objects.get(username="email_user").email, "")

    def test_registration_allows_blank_email(self):
        response = self.client.post(
            reverse("auth-register"), self.payload(email=""), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(User.objects.get(username="email_user").email, "")

    def test_registration_rejects_invalid_email(self):
        response = self.client.post(
            reverse("auth-register"),
            self.payload(email="not-an-email"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_registration_rejects_a_used_email_case_insensitively(self):
        User.objects.create_user(username="first", email="taken@example.com")

        response = self.client.post(
            reverse("auth-register"),
            self.payload(email="TAKEN@example.com"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_registration_requires_a_valid_mobile_phone(self):
        for phone in ("", "12345"):
            with self.subTest(phone=phone):
                response = self.client.post(
                    reverse("auth-register"),
                    self.payload(phone=phone),
                    format="json",
                )

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("phone", response.data)

    def test_registration_normalizes_mobile_phone(self):
        response = self.client.post(
            reverse("auth-register"),
            self.payload(phone="+98 912 111 0000"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(User.objects.get(username="email_user").phone, "09121110000")

    def test_registration_rejects_mismatched_password_confirm(self):
        response = self.client.post(
            reverse("auth-register"),
            self.payload(password_confirm="different-pass-2026"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)

    def test_database_rejects_duplicate_email_case_insensitively(self):
        User.objects.create_user(username="one", email="same@example.com")

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="two", email="SAME@example.com")

    def test_blank_email_may_repeat(self):
        User.objects.create_user(username="blank_one", email="")
        User.objects.create_user(username="blank_two", email="")

    def test_profile_update_validates_normalizes_and_clears_email(self):
        User.objects.create_user(username="holder", email="holder@example.com")
        user = User.objects.create_user(username="editor", email="editor@example.com")
        self.client.force_authenticate(user)

        taken = self.client.patch(
            reverse("auth-me"), {"email": "HOLDER@example.com"}, format="json"
        )
        self.assertEqual(taken.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", taken.data)

        invalid = self.client.patch(
            reverse("auth-me"), {"email": "bad"}, format="json"
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", invalid.data)

        updated = self.client.patch(
            reverse("auth-me"), {"email": " New@Example.COM "}, format="json"
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.data)
        user.refresh_from_db()
        self.assertEqual(user.email, "new@example.com")

        cleared = self.client.patch(
            reverse("auth-me"), {"email": ""}, format="json"
        )
        self.assertEqual(cleared.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.email, "")

