import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts import services as account_services
from apps.accounts.models import RegistrationChallenge
from apps.notifications.models import SmsMessage

User = get_user_model()


def sms_code(phone, index=0):
    messages = list(
        SmsMessage.objects.filter(
            phone=phone, purpose=SmsMessage.Purpose.REGISTRATION_OTP
        ).order_by("id")
    )
    match = re.search(r"\b(\d{4})\b", messages[index].body)
    return match.group(1)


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

    def test_login_normalizes_phone_number_formats(self):
        for identifier in ("+98 912 123 4567", "00989121234567", "۰۹۱۲۱۲۳۴۵۶۷"):
            with self.subTest(identifier=identifier):
                response = self.client.post(
                    reverse("auth-login"),
                    {"username": identifier, "password": "S3cret-pass-2024"},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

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

    def test_logout_accepts_expired_access_token(self):
        from rest_framework_simplejwt.tokens import AccessToken

        self.client.force_authenticate(user=None)
        login = self.client.post(
            reverse("auth-login"),
            {"username": "supplier", "password": "An0ther-pass-77"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        refresh = login.data["refresh"]
        expired = AccessToken.for_user(self.user)
        expired.set_exp(lifetime=-timedelta(seconds=1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired}")

        response = self.client.post(
            reverse("auth-logout"), {"refresh": refresh}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials()
        rejected = self.client.post(
            reverse("auth-refresh"), {"refresh": refresh}, format="json"
        )
        self.assertEqual(rejected.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_change_password_revokes_existing_sessions(self):
        self.client.force_authenticate(user=None)
        login = self.client.post(
            reverse("auth-login"),
            {"username": "supplier", "password": "An0ther-pass-77"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        old_access = login.data["access"]
        old_refresh = login.data["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(
            self.client.get(reverse("auth-me")).status_code, status.HTTP_200_OK
        )

        changed = self.client.post(
            reverse("auth-change-password"),
            {"current_password": "An0ther-pass-77", "new_password": "Br4nd-new-pass-19"},
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(
            self.client.get(reverse("auth-me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.credentials()
        refreshed = self.client.post(
            reverse("auth-refresh"), {"refresh": old_refresh}, format="json"
        )
        self.assertEqual(refreshed.status_code, status.HTTP_401_UNAUTHORIZED)

        fresh = self.client.post(
            reverse("auth-login"),
            {"username": "supplier", "password": "Br4nd-new-pass-19"},
            format="json",
        )
        self.assertEqual(fresh.status_code, status.HTTP_200_OK)


@override_settings(DEV_SESSION_AUTH=True)
class DevSessionLoginTests(APITestCase):
    def setUp(self):
        from rest_framework.authentication import SessionAuthentication

        from apps.accounts.authentication import RevocableJWTAuthentication
        from apps.accounts.views import UserViewSet

        cache.clear()
        self.user = User.objects.create_user(
            username="dev_tester", password="Dev-pass-2024", phone="09351234567"
        )
        # Production loads JWT-only authenticators, so the helper's test enables
        # session auth explicitly for this viewset.
        patcher = patch.object(
            UserViewSet,
            "authentication_classes",
            [RevocableJWTAuthentication, SessionAuthentication],
        )
        patcher.start()
        self.addCleanup(patcher.stop)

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

    def test_profile_update_cannot_change_phone_without_otp(self):
        user = User.objects.create_user(username="editor", phone="09120001122")
        self.client.force_authenticate(user)

        response = self.client.patch(
            reverse("auth-me"), {"phone": "09125556677"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)
        user.refresh_from_db()
        self.assertEqual(user.phone, "09120001122")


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
    """Phone-verified public registration and email validation rules."""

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

    def register(self, **overrides):
        return self.client.post(
            reverse("auth-register"), self.payload(**overrides), format="json"
        )

    def verify(self, challenge_id, code):
        return self.client.post(
            reverse("auth-register-verify"),
            {"challenge_id": challenge_id, "code": code},
            format="json",
        )

    def register_and_verify(self, **overrides):
        start = self.register(**overrides)
        self.assertEqual(start.status_code, status.HTTP_201_CREATED, start.data)
        code = sms_code(start.data["phone"])
        verified = self.verify(start.data["challenge_id"], code)
        self.assertEqual(verified.status_code, status.HTTP_200_OK, verified.data)
        return verified

    def test_registration_queues_otp_without_creating_user_or_tokens(self):
        with patch.object(account_services, "_generate_code", return_value="1234"):
            response = self.register(email="  User@Example.COM ")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertNotIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        self.assertEqual(response.data["next_step"], "otp")
        self.assertEqual(response.data["masked_destination"], "0912***00")
        for key, value in response.data.items():
            if key != "challenge_id":
                self.assertNotIn("1234", str(value))
        self.assertFalse(User.objects.filter(username="email_user").exists())

        challenge = RegistrationChallenge.objects.get()
        self.assertEqual(challenge.status, RegistrationChallenge.Status.PENDING)
        self.assertNotEqual(challenge.code_hash, "1234")
        self.assertNotIn("Em4il-pass-2026", challenge.password_hash)
        sms = SmsMessage.objects.get(
            phone="09121110000", purpose=SmsMessage.Purpose.REGISTRATION_OTP
        )
        self.assertEqual(sms.status, SmsMessage.Status.QUEUED)
        self.assertIn("1234", sms.body)
        self.assertEqual(sms.metadata["challenge_id"], str(challenge.challenge_id))

    def test_registration_does_not_allow_login_before_verification(self):
        start = self.register()

        self.assertEqual(start.status_code, status.HTTP_201_CREATED, start.data)
        login = self.client.post(
            reverse("auth-login"),
            {"username": "email_user", "password": "Em4il-pass-2026"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="email_user").exists())

    def test_registration_accepts_optional_email_and_normalizes_it(self):
        response = self.register_and_verify(email="  User@Example.COM ")

        user = User.objects.get(username="email_user")
        self.assertEqual(user.email, "user@example.com")
        self.assertEqual(user.role, User.Role.USER)
        self.assertEqual(response.data["user"]["email"], "user@example.com")
        self.assertEqual(response.data["user"]["role"], "user")
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(
            RegistrationChallenge.objects.get().status,
            RegistrationChallenge.Status.VERIFIED,
        )

    def test_registered_user_can_login_after_verification(self):
        self.register_and_verify()

        login = self.client.post(
            reverse("auth-login"),
            {"username": "email_user", "password": "Em4il-pass-2026"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(login.data["user"]["username"], "email_user")

    def test_registration_works_without_email_or_password_confirm(self):
        self.register_and_verify()

        self.assertEqual(User.objects.get(username="email_user").email, "")

    def test_registration_allows_blank_email(self):
        self.register_and_verify(email="")

        self.assertEqual(User.objects.get(username="email_user").email, "")

    def test_registration_rejects_invalid_email(self):
        response = self.register(email="not-an-email")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.assertFalse(RegistrationChallenge.objects.exists())

    def test_registration_rejects_a_used_email_case_insensitively(self):
        User.objects.create_user(username="first", email="taken@example.com")

        response = self.register(email="TAKEN@example.com")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_registration_requires_a_valid_mobile_phone(self):
        for phone in ("", "12345"):
            with self.subTest(phone=phone):
                response = self.register(phone=phone)

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("phone", response.data)

    def test_registration_normalizes_mobile_phone(self):
        response = self.register_and_verify(phone="+98 912 111 0000")

        self.assertEqual(response.data["user"]["phone"], "09121110000")
        self.assertEqual(User.objects.get(username="email_user").phone, "09121110000")
        self.assertTrue(SmsMessage.objects.filter(phone="09121110000").exists())

    def test_registration_rejects_mismatched_password_confirm(self):
        response = self.register(password_confirm="different-pass-2026")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)

    def test_verification_rejects_wrong_code_and_keeps_challenge_usable(self):
        start = self.register()
        code = sms_code(start.data["phone"])
        wrong = "0000" if code != "0000" else "1111"

        first = self.verify(start.data["challenge_id"], wrong)
        self.assertEqual(first.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", first.data)
        self.assertFalse(User.objects.filter(username="email_user").exists())
        challenge = RegistrationChallenge.objects.get()
        self.assertEqual(challenge.attempts, 1)
        self.assertEqual(challenge.status, RegistrationChallenge.Status.PENDING)

        second = self.verify(start.data["challenge_id"], code)
        self.assertEqual(second.status_code, status.HTTP_200_OK, second.data)
        self.assertTrue(User.objects.filter(username="email_user").exists())

    def test_verification_accepts_persian_digits(self):
        with patch.object(account_services, "_generate_code", return_value="1234"):
            start = self.register()

        persian = "".join("۰۱۲۳۴۵۶۷۸۹"[int(digit)] for digit in "1234")
        response = self.verify(start.data["challenge_id"], persian)

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(User.objects.filter(username="email_user").exists())

    def test_verification_rejects_a_malformed_code(self):
        start = self.register()

        response = self.verify(start.data["challenge_id"], "12")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)

    def test_code_can_only_be_used_once(self):
        with patch.object(account_services, "_generate_code", return_value="1234"):
            start = self.register()

        first = self.verify(start.data["challenge_id"], "1234")
        second = self.verify(start.data["challenge_id"], "1234")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.filter(username="email_user").count(), 1)

    def test_verification_rejects_an_expired_code(self):
        with patch.object(account_services, "_generate_code", return_value="1234"):
            start = self.register()
        RegistrationChallenge.objects.filter(
            challenge_id=start.data["challenge_id"]
        ).update(expires_at=timezone.now() - timedelta(seconds=1))

        response = self.verify(start.data["challenge_id"], "1234")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("code", response.data)
        self.assertFalse(User.objects.filter(username="email_user").exists())

    def test_verification_locks_challenge_after_max_attempts(self):
        with patch.object(account_services, "_generate_code", return_value="1234"):
            start = self.register()

        for _ in range(account_services.REGISTRATION_OTP_MAX_ATTEMPTS):
            response = self.verify(start.data["challenge_id"], "9999")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        challenge = RegistrationChallenge.objects.get()
        self.assertEqual(challenge.status, RegistrationChallenge.Status.CANCELLED)
        self.assertEqual(
            challenge.attempts, account_services.REGISTRATION_OTP_MAX_ATTEMPTS
        )
        late = self.verify(start.data["challenge_id"], "1234")
        self.assertEqual(late.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="email_user").exists())

    def test_resend_requires_cooldown_then_replaces_the_code(self):
        with patch.object(
            account_services, "_generate_code", side_effect=["1234", "5678"]
        ):
            start = self.register()
            challenge_id = start.data["challenge_id"]

            too_soon = self.client.post(
                reverse("auth-register-resend"),
                {"challenge_id": challenge_id},
                format="json",
            )
            self.assertEqual(too_soon.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("detail", too_soon.data)

            RegistrationChallenge.objects.filter(challenge_id=challenge_id).update(
                last_sent_at=timezone.now() - timedelta(seconds=120)
            )
            resent = self.client.post(
                reverse("auth-register-resend"),
                {"challenge_id": challenge_id},
                format="json",
            )
            self.assertEqual(resent.status_code, status.HTTP_200_OK, resent.data)
            self.assertEqual(len(SmsMessage.objects.filter(phone="09121110000")), 2)

            old_code = self.verify(challenge_id, "1234")
            self.assertEqual(old_code.status_code, status.HTTP_400_BAD_REQUEST)
            new_code = self.verify(challenge_id, "5678")
            self.assertEqual(new_code.status_code, status.HTTP_200_OK, new_code.data)

    def test_resend_cooldown_steps_up_and_caps_at_thirty_minutes(self):
        self.assertEqual(
            account_services.registration_resend_cooldown(0), timedelta(seconds=30)
        )
        self.assertEqual(
            account_services.registration_resend_cooldown(1), timedelta(seconds=60)
        )
        self.assertEqual(
            account_services.registration_resend_cooldown(2), timedelta(seconds=120)
        )
        self.assertEqual(
            account_services.registration_resend_cooldown(3), timedelta(seconds=240)
        )
        self.assertEqual(
            account_services.registration_resend_cooldown(5), timedelta(seconds=960)
        )
        self.assertEqual(
            account_services.registration_resend_cooldown(6), timedelta(minutes=30)
        )
        self.assertEqual(
            account_services.registration_resend_cooldown(20), timedelta(minutes=30)
        )

    def test_each_resend_increases_the_required_wait(self):
        with patch.object(
            account_services, "_generate_code", side_effect=["1234", "5678", "9012"]
        ):
            start = self.register()
            challenge_id = start.data["challenge_id"]
            resend_url = reverse("auth-register-resend")

            RegistrationChallenge.objects.filter(challenge_id=challenge_id).update(
                last_sent_at=timezone.now() - timedelta(seconds=31)
            )
            first = self.client.post(
                resend_url, {"challenge_id": challenge_id}, format="json"
            )
            self.assertEqual(first.status_code, status.HTTP_200_OK, first.data)
            challenge = RegistrationChallenge.objects.get(challenge_id=challenge_id)
            self.assertEqual(challenge.resend_count, 1)

            blocked = self.client.post(
                resend_url, {"challenge_id": challenge_id}, format="json"
            )
            self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("detail", blocked.data)

            # After the first resend the wait doubles to 60 seconds.
            RegistrationChallenge.objects.filter(challenge_id=challenge_id).update(
                last_sent_at=timezone.now() - timedelta(seconds=59)
            )
            still_blocked = self.client.post(
                resend_url, {"challenge_id": challenge_id}, format="json"
            )
            self.assertEqual(still_blocked.status_code, status.HTTP_400_BAD_REQUEST)

            RegistrationChallenge.objects.filter(challenge_id=challenge_id).update(
                last_sent_at=timezone.now() - timedelta(seconds=61)
            )
            second = self.client.post(
                resend_url, {"challenge_id": challenge_id}, format="json"
            )
            self.assertEqual(second.status_code, status.HTTP_200_OK, second.data)
            challenge.refresh_from_db()
            self.assertEqual(challenge.resend_count, 2)
            self.assertEqual(
                len(SmsMessage.objects.filter(phone="09121110000")), 3
            )

            third_blocked = self.client.post(
                resend_url, {"challenge_id": challenge_id}, format="json"
            )
            self.assertEqual(third_blocked.status_code, status.HTTP_400_BAD_REQUEST)

    def test_resend_extends_an_expired_challenge(self):
        with patch.object(
            account_services, "_generate_code", side_effect=["1234", "5678"]
        ):
            start = self.register()
            challenge_id = start.data["challenge_id"]
            RegistrationChallenge.objects.filter(challenge_id=challenge_id).update(
                expires_at=timezone.now() - timedelta(seconds=1),
                last_sent_at=timezone.now() - timedelta(seconds=120),
            )

            resent = self.client.post(
                reverse("auth-register-resend"),
                {"challenge_id": challenge_id},
                format="json",
            )
            self.assertEqual(resent.status_code, status.HTTP_200_OK, resent.data)
            verified = self.verify(challenge_id, "5678")
            self.assertEqual(verified.status_code, status.HTTP_200_OK, verified.data)

    def test_new_registration_cancels_previous_pending_challenge(self):
        with patch.object(
            account_services, "_generate_code", side_effect=["1111", "2222"]
        ):
            first = self.register(username="first_user")
            second = self.register(username="second_user")
            old = self.verify(first.data["challenge_id"], "1111")
            new = self.verify(second.data["challenge_id"], "2222")

        self.assertEqual(old.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(new.status_code, status.HTTP_200_OK, new.data)
        self.assertFalse(User.objects.filter(username="first_user").exists())
        self.assertTrue(User.objects.filter(username="second_user").exists())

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

