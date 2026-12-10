from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class LoginTests(APITestCase):
    def setUp(self):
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
