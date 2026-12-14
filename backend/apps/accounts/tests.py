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
