from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Lead


class LeadCreateApiTests(APITestCase):
    url = reverse("lead-create")

    def test_create_lead_returns_success_message(self):
        response = self.client.post(
            self.url,
            {"name": "کافه رستا", "phone": "09121234567", "role": "cafe"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.json()["success"])
        self.assertIn("message", response.json())
        lead = Lead.objects.get()
        self.assertEqual(lead.phone, "09121234567")
        self.assertEqual(lead.role, Lead.Role.CAFE)

    def test_phone_is_normalized(self):
        response = self.client.post(
            self.url,
            {"name": "تأمین‌کننده", "phone": "+98 ۹۱۲ ۱۲۳ ۴۵۶۷", "role": "supplier"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Lead.objects.get().phone, "09121234567")

    def test_invalid_phone_is_rejected(self):
        response = self.client.post(
            self.url,
            {"name": "کافه رستا", "phone": "12345", "role": "cafe"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.json())
        self.assertFalse(Lead.objects.exists())

    def test_invalid_role_is_rejected(self):
        response = self.client.post(
            self.url,
            {"name": "کافه رستا", "phone": "09121234567", "role": "admin"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", response.json())

    def test_roastery_role_is_accepted(self):
        response = self.client.post(
            self.url,
            {"name": "رستری نمونه", "phone": "09121234567", "role": "roastery"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Lead.objects.get().role, Lead.Role.ROASTERY)
