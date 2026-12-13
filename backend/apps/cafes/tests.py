from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Cafe, CafeEmployee, CafePartnershipRequest, CafeTable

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
            {"city": "اصفهان", "is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.city, "اصفهان")
        self.assertTrue(self.cafe.is_active)

    def test_invalid_brand_color_is_rejected(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-me"), {"brand_color": "قرمز"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("brand_color", response.data)

    def test_persian_slug_is_accepted(self):
        self.authenticate(self.manager)

        response = self.client.patch(
            self.url("cafe-me"), {"slug": "کافه-نمونه"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cafe.refresh_from_db()
        self.assertEqual(self.cafe.slug, "کافه-نمونه")

    def test_inactive_cafe_is_blocked(self):
        self.cafe.is_active = False
        self.cafe.save(update_fields=["is_active"])
        self.authenticate(self.manager)

        response = self.client.get(self.url("cafe-me"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("غیرفعال", response.data["detail"])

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

    def test_manager_is_removed_when_another_manager_stays(self):
        self.staff_membership.role = CafeEmployee.Role.MANAGER
        self.staff_membership.save(update_fields=["role"])
        self.authenticate(self.manager)

        response = self.client.delete(
            self.url("cafe-employee-detail", pk=self.manager_membership.pk)
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            CafeEmployee.objects.filter(pk=self.manager_membership.pk).exists()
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
    payload = {
        "cafe_name": "کافه کوهستان",
        "manager_full_name": "سارا محمدی",
        "phone": "09121234567",
        "city": "تهران",
    }

    def setUp(self):
        super().setUp()
        cache.clear()

    def submit(self, **overrides):
        return self.client.post(self.url, {**self.payload, **overrides}, format="json")

    def test_anonymous_applicant_submits_request(self):
        response = self.submit()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        partnership_request = CafePartnershipRequest.objects.get()
        self.assertEqual(response.data["request_id"], partnership_request.id)
        self.assertEqual(response.data["status"], "pending")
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
            username="applicant", password="Applicant-pass-26"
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

        response = self.approve(username="applicant", reason="مدارک کامل است")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        cafe = self.partnership_request.cafe
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.APPROVED
        )
        self.assertEqual(self.partnership_request.reviewed_by, self.admin_user)
        self.assertIsNotNone(self.partnership_request.reviewed_at)
        self.assertEqual(self.partnership_request.decision_reason, "مدارک کامل است")
        self.assertEqual(cafe.name, "کافه کوهستان")
        self.assertEqual(cafe.city, "تهران")
        self.assertTrue(cafe.is_active)
        self.assertEqual(cafe.slug, "کافه-کوهستان")
        membership = CafeEmployee.objects.get(user=self.applicant)
        self.assertEqual(membership.cafe, cafe)
        self.assertEqual(membership.role, CafeEmployee.Role.MANAGER)
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["cafe"], cafe.id)
        self.assertEqual(response.data["reviewed_by"], "platform_admin")

    def test_approved_manager_can_open_the_workspace(self):
        self.authenticate(self.admin_user)
        self.approve(username="applicant")
        self.partnership_request.refresh_from_db()

        self.authenticate(self.applicant)
        response = self.client.get(
            reverse("cafe-me", kwargs={"cafe_slug": self.partnership_request.cafe.slug})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "کافه کوهستان")

    def test_approval_requires_username(self):
        self.authenticate(self.admin_user)

        response = self.approve(reason="بدون نام کاربری")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)
        self.assert_still_pending()

    def test_approval_rejects_unknown_username(self):
        self.authenticate(self.admin_user)

        response = self.approve(username="ghost")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)
        self.assert_still_pending()

    def test_request_cannot_be_decided_twice(self):
        self.authenticate(self.admin_user)
        self.reject(reason="ناقص")

        response = self.approve(username="applicant")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.REJECTED
        )
        self.assertFalse(Cafe.objects.filter(name="کافه کوهستان").exists())

    def test_rejection_keeps_request_without_cafe(self):
        self.authenticate(self.admin_user)

        response = self.reject(reason="شماره تماس نامعتبر است")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        self.assertEqual(
            self.partnership_request.status, CafePartnershipRequest.Status.REJECTED
        )
        self.assertIsNone(self.partnership_request.cafe)
        self.assertEqual(self.partnership_request.reviewed_by, self.admin_user)
        self.assertEqual(
            self.partnership_request.decision_reason, "شماره تماس نامعتبر است"
        )
        self.assertFalse(Cafe.objects.filter(name="کافه کوهستان").exists())

    def test_approval_generates_a_unique_slug(self):
        Cafe.objects.create(name="کافه کوهستان", slug="کافه-کوهستان")
        self.authenticate(self.admin_user)

        response = self.approve(username="applicant")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.partnership_request.refresh_from_db()
        self.assertEqual(self.partnership_request.cafe.slug, "کافه-کوهستان-2")

    def test_approved_cafe_cannot_be_deleted(self):
        self.authenticate(self.admin_user)
        self.approve(username="applicant")
        self.partnership_request.refresh_from_db()

        with self.assertRaises(ProtectedError):
            self.partnership_request.cafe.delete()

    def test_database_rejects_decision_without_reviewer(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CafePartnershipRequest.objects.filter(
                pk=self.partnership_request.pk
            ).update(status=CafePartnershipRequest.Status.REJECTED)

    def test_database_rejects_approval_without_cafe(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CafePartnershipRequest.objects.filter(
                pk=self.partnership_request.pk
            ).update(
                status=CafePartnershipRequest.Status.APPROVED,
                reviewed_by=self.admin_user,
                reviewed_at=timezone.now(),
            )
