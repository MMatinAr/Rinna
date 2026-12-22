import threading
import time
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.cafes.models import (
    Cafe,
    CafeEmployee,
    CafeOperationalSettings,
    Ingredient,
    InventoryTransaction,
    PurchaseReceipt,
    PurchaseReceiptItem,
    Supplier,
)
from apps.finance.models import JournalEntry, JournalLine
from .models import (
    CatalogItem,
    Distributor,
    DistributorEmployee,
    DistributorInventoryMovement,
    DistributorInvoice,
    DistributorOrder,
    DistributorProduct,
    DistributorReturn,
)
from .services import create_distributor_order, receive_distributor_order, transition_distributor_order


class DistributorProcurementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="dist-owner", password="StrongPass123!")
        self.cafe_user = User.objects.create_user(username="cafe-owner", password="StrongPass123!")
        self.cafe = Cafe.objects.create(name="کافه تست", slug="test-cafe", mobile_phone="09120000000")
        CafeEmployee.objects.create(cafe=self.cafe, user=self.cafe_user, role=CafeEmployee.Role.MANAGER)
        self.distributor = Distributor.objects.create(owner=self.owner, name="پخش تست", slug="test-distributor", status=Distributor.Status.ACTIVE)
        DistributorEmployee.objects.create(distributor=self.distributor, user=self.owner, role=DistributorEmployee.Role.OWNER)
        self.item = CatalogItem.objects.create(name="شیر", base_unit="milliliter", kind=CatalogItem.Kind.INGREDIENT)
        self.product = DistributorProduct.objects.create(distributor=self.distributor, catalog_item=self.item, sku="MILK-1", price=Decimal("50000"), stock_quantity=Decimal("20"), minimum_order_quantity=Decimal("1"))

    def test_create_order_reserves_stock_and_snapshots_price(self):
        order = create_distributor_order(cafe=self.cafe, user=self.cafe_user, distributor=self.distributor, items=[{"product_id": self.product.pk, "quantity": Decimal("3")}])
        self.product.refresh_from_db()
        line = order.items.get()
        self.assertEqual(order.status, DistributorOrder.Status.PENDING)
        self.assertEqual(self.product.reserved_quantity, Decimal("3"))
        self.assertEqual(self.product.movements.filter(movement_type="reservation").count(), 1)
        self.assertEqual(order.events.count(), 1)
        self.assertEqual(line.unit_price, Decimal("50000"))
        self.assertEqual(order.total, Decimal("150000.00"))

    def test_same_idempotency_key_does_not_reserve_twice(self):
        kwargs = dict(
            cafe=self.cafe, user=self.cafe_user, distributor=self.distributor,
            items=[{"product_id": self.product.pk, "quantity": Decimal("3")}],
            idempotency_key="same-request-key",
        )
        first = create_distributor_order(**kwargs)
        second = create_distributor_order(**kwargs)
        self.product.refresh_from_db()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(self.product.reserved_quantity, Decimal("3"))

    def test_cancel_releases_reserved_stock(self):
        order = create_distributor_order(cafe=self.cafe, user=self.cafe_user, distributor=self.distributor, items=[{"product_id": self.product.pk, "quantity": Decimal("3")}])
        transition_distributor_order(order=order, new_status=DistributorOrder.Status.CANCELLED, user=self.owner)
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, Decimal("0"))
        self.assertEqual(self.product.movements.filter(movement_type="release").count(), 1)

    def test_shipment_deducts_stock_once(self):
        order = create_distributor_order(cafe=self.cafe, user=self.cafe_user, distributor=self.distributor, items=[{"product_id": self.product.pk, "quantity": Decimal("3")}])
        for state in [DistributorOrder.Status.ACCEPTED, DistributorOrder.Status.PROCESSING, DistributorOrder.Status.SHIPPED]:
            order = transition_distributor_order(order=order, new_status=state, user=self.owner)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("17"))
        self.assertEqual(self.product.movements.filter(movement_type="shipment").count(), 1)
        self.assertEqual(order.events.count(), 4)
        self.assertEqual(self.product.reserved_quantity, Decimal("0"))

    def test_delivered_order_receipt_updates_cafe_inventory_and_finance(self):
        Ingredient.objects.create(
            cafe=self.cafe, name="شیر", catalog_item=self.item,
            unit="milliliter", current_stock=Decimal("0"), low_stock_threshold=Decimal("1"),
        )
        order = create_distributor_order(
            cafe=self.cafe, user=self.cafe_user, distributor=self.distributor,
            items=[{"product_id": self.product.pk, "quantity": Decimal("3")}],
        )
        for state in [DistributorOrder.Status.ACCEPTED, DistributorOrder.Status.PROCESSING,
                      DistributorOrder.Status.SHIPPED, DistributorOrder.Status.DELIVERED]:
            order = transition_distributor_order(order=order, new_status=state, user=self.owner)
        received = receive_distributor_order(order=order, user=self.cafe_user)
        received.refresh_from_db()
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertIsNotNone(received.purchase_receipt_id)
        self.assertEqual(ingredient.current_stock, Decimal("3.000"))
        self.assertEqual(received.purchase_receipt.total_amount, Decimal("150000.00"))
        self.assertEqual(receive_distributor_order(order=received, user=self.cafe_user).purchase_receipt_id, received.purchase_receipt_id)

    def test_delivered_order_rejects_mismatched_ingredient_unit(self):
        Ingredient.objects.create(
            cafe=self.cafe, name="شیر", catalog_item=self.item,
            unit="gram", current_stock=Decimal("0"), low_stock_threshold=Decimal("1"),
        )
        order = create_distributor_order(
            cafe=self.cafe, user=self.cafe_user, distributor=self.distributor,
            items=[{"product_id": self.product.pk, "quantity": Decimal("3")}],
        )
        for state in [DistributorOrder.Status.ACCEPTED, DistributorOrder.Status.PROCESSING,
                      DistributorOrder.Status.SHIPPED, DistributorOrder.Status.DELIVERED]:
            order = transition_distributor_order(order=order, new_status=state, user=self.owner)
        with self.assertRaises(ValidationError) as raised:
            receive_distributor_order(order=order, user=self.cafe_user)
        self.assertIn("unit", raised.exception.message_dict)
        self.assertIsNone(DistributorOrder.objects.get(pk=order.pk).purchase_receipt_id)

    def test_delivered_order_converts_kg_catalog_to_gram_ingredient(self):
        coffee_item = CatalogItem.objects.create(
            name="قهوه", base_unit="kilogram", kind=CatalogItem.Kind.INGREDIENT,
        )
        product = DistributorProduct.objects.create(
            distributor=self.distributor, catalog_item=coffee_item, sku="COFFEE-1",
            price=Decimal("100000"), stock_quantity=Decimal("10"),
            minimum_order_quantity=Decimal("1"), base_quantity=Decimal("1"),
        )
        Ingredient.objects.create(
            cafe=self.cafe, name="قهوه", catalog_item=coffee_item,
            unit="gram", current_stock=Decimal("0"), low_stock_threshold=Decimal("1"),
        )
        order = create_distributor_order(
            cafe=self.cafe, user=self.cafe_user, distributor=self.distributor,
            items=[{"product_id": product.pk, "quantity": Decimal("2")}],
        )
        for state in [DistributorOrder.Status.ACCEPTED, DistributorOrder.Status.PROCESSING,
                      DistributorOrder.Status.SHIPPED, DistributorOrder.Status.DELIVERED]:
            order = transition_distributor_order(order=order, new_status=state, user=self.owner)
        received = receive_distributor_order(order=order, user=self.cafe_user)
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=coffee_item)
        self.assertEqual(ingredient.current_stock, Decimal("2000.000"))
        self.assertEqual(ingredient.average_cost, Decimal("100.0000"))
        item = received.purchase_receipt.items.get()
        self.assertEqual(item.quantity, Decimal("2000.000"))
        self.assertEqual(item.unit_cost, Decimal("100.0000"))

    def test_invalid_transition_is_rejected(self):
        order = create_distributor_order(cafe=self.cafe, user=self.cafe_user, distributor=self.distributor, items=[{"product_id": self.product.pk, "quantity": Decimal("3")}])
        with self.assertRaises(ValidationError):
            transition_distributor_order(order=order, new_status=DistributorOrder.Status.DELIVERED, user=self.owner)


class DistributorOrderConcurrencyTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username="order-race-owner", password="StrongPass123!"
        )
        self.cafe_user = User.objects.create_user(
            username="order-race-cafe", password="StrongPass123!"
        )
        self.cafe = Cafe.objects.create(
            name="کافه سفارش هم‌زمان", slug="order-race-cafe"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cafe_user, role=CafeEmployee.Role.MANAGER
        )
        self.distributor = Distributor.objects.create(
            owner=self.owner,
            name="پخش سفارش هم‌زمان",
            slug="order-race-distributor",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.owner,
            role=DistributorEmployee.Role.OWNER,
        )
        self.item = CatalogItem.objects.create(
            name="شیر هم‌زمان", base_unit="milliliter", kind=CatalogItem.Kind.INGREDIENT
        )
        self.product = DistributorProduct.objects.create(
            distributor=self.distributor,
            catalog_item=self.item,
            sku="RACE-MILK",
            price=Decimal("50000"),
            stock_quantity=Decimal("20"),
            minimum_order_quantity=Decimal("1"),
        )

    def tearDown(self):
        connections.close_all()
        super().tearDown()

    def test_concurrent_same_idempotency_key_creates_one_order(self):
        started = threading.Event()
        finished = threading.Event()
        results = []
        errors = []
        kwargs = dict(
            cafe=self.cafe,
            user=self.cafe_user,
            distributor=self.distributor,
            items=[{"product_id": self.product.pk, "quantity": Decimal("3")}],
            idempotency_key="order-race-key",
        )

        def racer():
            try:
                finished.wait(timeout=5)
                started.set()
                order = create_distributor_order(**kwargs)
                results.append(order.pk)
            except Exception as exc:  # pragma: no cover - asserted below
                errors.append(exc)
            finally:
                connections.close_all()

        thread = threading.Thread(target=racer)
        thread.start()
        try:
            with transaction.atomic():
                first = create_distributor_order(**kwargs)
                finished.set()
                started.wait(timeout=5)
                # Let the other request reach the idempotency/product checks
                # while this order is still uncommitted.
                time.sleep(0.5)
        finally:
            finished.set()
        thread.join(timeout=20)

        self.assertEqual(errors, [])
        self.assertEqual(results, [first.pk])
        self.assertEqual(
            DistributorOrder.objects.filter(
                cafe=self.cafe, idempotency_key="order-race-key"
            ).count(),
            1,
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, Decimal("3"))
        self.assertEqual(
            self.product.movements.filter(movement_type="reservation").count(), 1
        )


class DistributorProductApiValidationTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username="dist-owner-api", password="StrongPass123!"
        )
        self.distributor = Distributor.objects.create(
            owner=self.owner,
            name="پخش تست API",
            slug="test-distributor-api",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.owner,
            role=DistributorEmployee.Role.OWNER,
        )
        self.item = CatalogItem.objects.create(
            name="شیر", base_unit="milliliter", kind=CatalogItem.Kind.INGREDIENT
        )
        self.client.force_authenticate(self.owner)
        self.list_url = reverse("distributor-product-list")

    def payload(self, **overrides):
        data = {
            "catalog_item": self.item.pk,
            "sku": "MILK-1",
            "price": "50000",
            "stock_quantity": "20",
            "base_quantity": "1",
            "minimum_order_quantity": "1",
            "low_stock_threshold": "0",
        }
        data.update(overrides)
        return data

    def test_valid_product_is_created(self):
        response = self.client.post(self.list_url, self.payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            DistributorProduct.objects.filter(
                distributor=self.distributor, sku="MILK-1"
            ).exists()
        )

    def test_optional_numeric_fields_use_defaults(self):
        response = self.client.post(
            self.list_url,
            {"catalog_item": self.item.pk, "sku": "MILK-2", "price": "50000"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        product = DistributorProduct.objects.get(sku="MILK-2")
        self.assertEqual(product.base_quantity, Decimal("1.000"))
        self.assertEqual(product.stock_quantity, Decimal("0.000"))
        self.assertEqual(product.low_stock_threshold, Decimal("0.000"))
        self.assertEqual(product.minimum_order_quantity, Decimal("1.000"))

    def test_invalid_numeric_fields_are_rejected_on_create(self):
        invalid_cases = [
            ("base_quantity", "0"),
            ("base_quantity", "-1"),
            ("minimum_order_quantity", "0"),
            ("minimum_order_quantity", "-2"),
            ("price", "-1"),
            ("stock_quantity", "-1"),
            ("low_stock_threshold", "-1"),
        ]

        for field, value in invalid_cases:
            with self.subTest(field=field, value=value):
                response = self.client.post(
                    self.list_url, self.payload(**{field: value}), format="json"
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        self.assertFalse(
            DistributorProduct.objects.filter(distributor=self.distributor).exists()
        )

    def test_invalid_numeric_fields_are_rejected_on_update(self):
        product = DistributorProduct.objects.create(
            distributor=self.distributor,
            catalog_item=self.item,
            sku="MILK-1",
            price=Decimal("50000"),
            stock_quantity=Decimal("20"),
            base_quantity=Decimal("1"),
            minimum_order_quantity=Decimal("1"),
            low_stock_threshold=Decimal("0"),
        )
        detail_url = reverse("distributor-product-detail", args=[product.pk])
        invalid_cases = [
            ("base_quantity", "0"),
            ("minimum_order_quantity", "0"),
            ("price", "-1"),
            ("low_stock_threshold", "-1"),
        ]

        for field, value in invalid_cases:
            with self.subTest(field=field, value=value):
                response = self.client.patch(
                    detail_url, {field: value}, format="json"
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)
        product.refresh_from_db()
        self.assertEqual(product.base_quantity, Decimal("1.000"))
        self.assertEqual(product.minimum_order_quantity, Decimal("1.000"))
        self.assertEqual(product.price, Decimal("50000.00"))
        self.assertEqual(product.low_stock_threshold, Decimal("0.000"))


class CatalogItemManagementApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="catalog-staff", password="StrongPass123!", is_staff=True
        )
        self.user = User.objects.create_user(
            username="catalog-user", password="StrongPass123!"
        )
        self.list_url = reverse("commerce-catalog-list")

    def payload(self, **overrides):
        data = {
            "name": "شیر پرچرب",
            "kind": CatalogItem.Kind.INGREDIENT,
            "base_unit": CatalogItem.BaseUnit.MILLILITER,
            "sku": "MILK-100",
            "barcode": "626000000001",
        }
        data.update(overrides)
        return data

    def test_staff_creates_updates_and_deactivates_catalog_item(self):
        self.client.force_authenticate(self.staff)
        created = self.client.post(self.list_url, self.payload(), format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        item_id = created.data["id"]
        detail_url = reverse("commerce-catalog-detail", args=[item_id])
        updated = self.client.patch(
            detail_url,
            {"name": "  شیر   پرچرب  تازه ", "category": "لبنیات"},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["name"], "شیر پرچرب تازه")
        self.assertEqual(updated.data["category"], "لبنیات")
        deleted = self.client.delete(detail_url)
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        item = CatalogItem.objects.get(pk=item_id)
        self.assertFalse(item.is_active)
        self.assertTrue(CatalogItem.objects.filter(pk=item_id).exists())

    def test_non_staff_can_only_read_active_items(self):
        active = CatalogItem.objects.create(name="فعال", base_unit="gram")
        inactive = CatalogItem.objects.create(
            name="غیرفعال", base_unit="gram", is_active=False
        )
        self.client.force_authenticate(self.user)
        listed = self.client.get(self.list_url)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        results = listed.data["results"] if isinstance(listed.data, dict) else listed.data
        self.assertEqual([row["id"] for row in results], [active.pk])
        self.assertEqual(
            self.client.get(
                reverse("commerce-catalog-detail", args=[inactive.pk])
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(self.list_url, self.payload(), format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                reverse("commerce-catalog-detail", args=[active.pk]),
                {"name": "تغییر"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(
                reverse("commerce-catalog-detail", args=[active.pk])
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(None)
        self.assertEqual(
            self.client.get(self.list_url).status_code, status.HTTP_401_UNAUTHORIZED
        )

    def test_staff_sees_inactive_items_and_can_filter(self):
        active = CatalogItem.objects.create(name="فعال", base_unit="gram")
        inactive = CatalogItem.objects.create(
            name="غیرفعال", base_unit="gram", is_active=False
        )
        self.client.force_authenticate(self.staff)
        all_rows = self.client.get(self.list_url)
        rows = all_rows.data["results"] if isinstance(all_rows.data, dict) else all_rows.data
        self.assertEqual({row["id"] for row in rows}, {active.pk, inactive.pk})
        filtered = self.client.get(self.list_url, {"is_active": "false"})
        rows = filtered.data["results"] if isinstance(filtered.data, dict) else filtered.data
        self.assertEqual([row["id"] for row in rows], [inactive.pk])

    def test_duplicate_name_and_barcode_are_rejected(self):
        self.client.force_authenticate(self.staff)
        first = self.client.post(self.list_url, self.payload(), format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        duplicate_name = self.client.post(
            self.list_url,
            self.payload(name="  شیر   پرچرب ", barcode=""),
            format="json",
        )
        self.assertEqual(duplicate_name.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", duplicate_name.data)
        other_unit = self.client.post(
            self.list_url,
            self.payload(name="شیر پرچرب", base_unit="gram", barcode=""),
            format="json",
        )
        self.assertEqual(other_unit.status_code, status.HTTP_201_CREATED)
        duplicate_barcode = self.client.post(
            self.list_url,
            self.payload(name="کالای دیگر", barcode="626000000001"),
            format="json",
        )
        self.assertEqual(duplicate_barcode.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("barcode", duplicate_barcode.data)
        empty_name = self.client.post(
            self.list_url, self.payload(name="   ", barcode=""), format="json"
        )
        self.assertEqual(empty_name.status_code, status.HTTP_400_BAD_REQUEST)

    def test_soft_deleted_catalog_item_can_be_reactivated_but_not_duplicated(self):
        self.client.force_authenticate(self.staff)
        created = self.client.post(self.list_url, self.payload(), format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        detail_url = reverse("commerce-catalog-detail", args=[created.data["id"]])
        deleted = self.client.delete(detail_url)
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

        duplicate = self.client.post(
            self.list_url, self.payload(barcode=""), format="json"
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", duplicate.data)
        self.assertIn("is_active", str(duplicate.data))

        duplicate_barcode = self.client.post(
            self.list_url,
            self.payload(name="Another Catalog Item"),
            format="json",
        )
        self.assertEqual(duplicate_barcode.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("barcode", duplicate_barcode.data)

        reactivated = self.client.patch(
            detail_url, {"is_active": True}, format="json"
        )
        self.assertEqual(reactivated.status_code, status.HTTP_200_OK)
        self.assertTrue(reactivated.data["is_active"])

    def test_base_unit_cannot_change_once_linked(self):
        from apps.cafes.models import Cafe, CafeEmployee, Ingredient

        owner = get_user_model().objects.create_user(
            username="catalog-cafe-owner", password="StrongPass123!"
        )
        cafe = Cafe.objects.create(name="کافه کاتالوگ", slug="catalog-cafe")
        CafeEmployee.objects.create(
            cafe=cafe, user=owner, role=CafeEmployee.Role.MANAGER
        )
        item = CatalogItem.objects.create(
            name="قهوه", base_unit="kilogram", kind=CatalogItem.Kind.INGREDIENT
        )
        Ingredient.objects.create(
            cafe=cafe,
            name="قهوه",
            unit="gram",
            catalog_item=item,
            current_stock=Decimal("0"),
            low_stock_threshold=Decimal("1"),
        )
        detail_url = reverse("commerce-catalog-detail", args=[item.pk])
        self.client.force_authenticate(self.staff)
        blocked = self.client.patch(
            detail_url, {"base_unit": "gram"}, format="json"
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("base_unit", blocked.data)
        item.refresh_from_db()
        self.assertEqual(item.base_unit, "kilogram")
        renamed = self.client.patch(
            detail_url, {"name": "قهوه مرجع", "base_unit": "kilogram"}, format="json"
        )
        self.assertEqual(renamed.status_code, status.HTTP_200_OK)
        self.assertEqual(renamed.data["name"], "قهوه مرجع")
        unused = CatalogItem.objects.create(name="بی‌استفاده", base_unit="piece")
        changed = self.client.patch(
            reverse("commerce-catalog-detail", args=[unused.pk]),
            {"base_unit": "gram"},
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)
        self.assertEqual(changed.data["base_unit"], "gram")


class DistributorReceivingAndReturnTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username="returns-owner", password="StrongPass123!"
        )
        self.cafe_user = User.objects.create_user(
            username="returns-cafe", password="StrongPass123!"
        )
        self.cashier = User.objects.create_user(
            username="returns-cashier", password="StrongPass123!"
        )
        self.delivery_user = User.objects.create_user(
            username="returns-delivery", password="StrongPass123!"
        )
        self.cafe = Cafe.objects.create(
            name="کافه مرجوعی", slug="returns-cafe", mobile_phone="09120000001"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cafe_user, role=CafeEmployee.Role.MANAGER
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cashier, role=CafeEmployee.Role.CASHIER
        )
        self.distributor = Distributor.objects.create(
            owner=self.owner,
            name="پخش مرجوعی",
            slug="returns-distributor",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.owner,
            role=DistributorEmployee.Role.OWNER,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.delivery_user,
            role=DistributorEmployee.Role.DELIVERY,
        )
        self.item = CatalogItem.objects.create(
            name="شیر", base_unit="milliliter", kind=CatalogItem.Kind.INGREDIENT
        )
        Ingredient.objects.create(
            cafe=self.cafe,
            name="شیر",
            catalog_item=self.item,
            unit="milliliter",
            current_stock=Decimal("0"),
            low_stock_threshold=Decimal("1"),
        )
        self.product = DistributorProduct.objects.create(
            distributor=self.distributor,
            catalog_item=self.item,
            sku="RET-MILK",
            price=Decimal("50000"),
            stock_quantity=Decimal("20"),
            base_quantity=Decimal("500"),
            minimum_order_quantity=Decimal("1"),
        )

    def _order(self, quantity=Decimal("4"), deliver=True):
        order = create_distributor_order(
            cafe=self.cafe,
            user=self.cafe_user,
            distributor=self.distributor,
            items=[{"product_id": self.product.pk, "quantity": quantity}],
        )
        if deliver:
            for state in [
                DistributorOrder.Status.ACCEPTED,
                DistributorOrder.Status.PROCESSING,
                DistributorOrder.Status.SHIPPED,
                DistributorOrder.Status.DELIVERED,
            ]:
                order = transition_distributor_order(
                    order=order, new_status=state, user=self.owner
                )
        return order

    def test_cafe_procurement_requires_manager_or_accountant_role(self):
        order = self._order(Decimal("2"), deliver=False)
        catalog_url = reverse(
            "cafe-procurement-catalog", kwargs={"cafe_slug": self.cafe.slug}
        )
        orders_url = reverse(
            "cafe-procurement-order-list", kwargs={"cafe_slug": self.cafe.slug}
        )
        invoices_url = reverse(
            "cafe-procurement-invoice-list", kwargs={"cafe_slug": self.cafe.slug}
        )
        cancel_url = reverse(
            "cafe-procurement-order-cancel",
            kwargs={"cafe_slug": self.cafe.slug, "pk": order.pk},
        )

        self.client.force_authenticate(self.cashier)
        for url in (catalog_url, orders_url, invoices_url):
            with self.subTest(url=url):
                self.assertEqual(
                    self.client.get(url).status_code, status.HTTP_403_FORBIDDEN
                )
        self.assertEqual(
            self.client.post(cancel_url).status_code, status.HTTP_403_FORBIDDEN
        )
        order.refresh_from_db()
        self.assertEqual(order.status, DistributorOrder.Status.PENDING)

        self.client.force_authenticate(self.cafe_user)
        self.assertEqual(
            self.client.get(catalog_url).status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            self.client.post(cancel_url).status_code, status.HTTP_200_OK
        )

    def test_multi_membership_requires_workspace_header_and_uses_selected_distributor(self):
        second = Distributor.objects.create(
            owner=self.owner,
            name="پخش دوم",
            slug="second-distributor",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=second,
            user=self.owner,
            role=DistributorEmployee.Role.OWNER,
        )
        self.client.force_authenticate(self.owner)
        url = reverse("distributor-me")

        ambiguous = self.client.get(url)
        self.assertEqual(ambiguous.status_code, status.HTTP_400_BAD_REQUEST)

        selected = self.client.get(url, HTTP_X_DISTRIBUTOR_SLUG="second-distributor")
        self.assertEqual(selected.status_code, status.HTTP_200_OK)
        self.assertEqual(selected.data["slug"], "second-distributor")

        first = self.client.get(url, HTTP_X_DISTRIBUTOR_SLUG=self.distributor.slug)
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["slug"], self.distributor.slug)

        unknown = self.client.get(url, HTTP_X_DISTRIBUTOR_SLUG="not-mine")
        self.assertEqual(unknown.status_code, status.HTTP_403_FORBIDDEN)

    def test_workspace_header_must_match_membership_even_for_single_distributor(self):
        self.client.force_authenticate(self.owner)

        response = self.client.get(
            reverse("distributor-me"), HTTP_X_DISTRIBUTOR_SLUG="not-mine"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def _url(self, name, order):
        return reverse(
            name,
            kwargs={
                "cafe_slug": self.cafe.slug,
                "order_id": f"distributor-{order.pk}",
            },
        )

    def _confirm(self, order, payload=None):
        self.client.force_authenticate(self.cafe_user)
        url = self._url("cafe-supply-order-confirm-delivery", order)
        if payload is None:
            return self.client.post(url, format="json")
        return self.client.post(url, payload, format="json")

    def _receive_full(self, order):
        response = self._confirm(order)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response

    def test_partial_receipt_records_discrepancy_and_receives_good_quantity(self):
        order = self._order(Decimal("4"))
        item = order.items.get()

        response = self._confirm(
            order,
            {
                "items": [
                    {
                        "item_id": item.pk,
                        "received_quantity": "3",
                        "rejected_quantity": "1",
                        "discrepancy_note": "یک بسته معیوب بود",
                    }
                ]
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data["purchase_receipt_id"])
        self.assertIsNotNone(response.data["received_at"])
        self.assertTrue(response.data["has_discrepancy"])
        self.assertFalse(response.data["can_confirm_delivery"])
        line = response.data["items"][0]
        self.assertEqual(Decimal(str(line["received_quantity"])), Decimal("3"))
        self.assertEqual(Decimal(str(line["rejected_quantity"])), Decimal("1"))
        self.assertEqual(Decimal(str(line["shortfall_quantity"])), Decimal("0"))
        self.assertEqual(line["discrepancy_note"], "یک بسته معیوب بود")

        item.refresh_from_db()
        self.assertEqual(item.received_quantity, Decimal("3.000"))
        self.assertEqual(item.rejected_quantity, Decimal("1.000"))
        order.refresh_from_db()
        receipt = PurchaseReceipt.objects.get(pk=order.purchase_receipt_id)
        receipt_item = PurchaseReceiptItem.objects.get(receipt=receipt)
        self.assertEqual(receipt_item.quantity, Decimal("1500.000"))
        self.assertEqual(receipt_item.rejected_quantity, Decimal("500.000"))
        self.assertEqual(receipt_item.discrepancy_note, "یک بسته معیوب بود")
        self.assertEqual(receipt_item.line_total, Decimal("150000.00"))
        self.assertEqual(receipt.total_amount, Decimal("150000.00"))
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("1500.000"))
        self.assertEqual(ingredient.average_cost, Decimal("100.0000"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("17"))
        self.assertEqual(
            DistributorInventoryMovement.objects.filter(
                product=self.product,
                movement_type=DistributorInventoryMovement.Type.RETURN,
                stock_delta=Decimal("1"),
            ).count(),
            1,
        )
        entry = JournalEntry.objects.get(
            cafe=self.cafe, source_type="purchase_receipt", source_id=str(receipt.pk)
        )
        self.assertEqual(entry.lines.get(account__code="1100").debit, Decimal("150000.00"))
        self.assertEqual(entry.lines.get(account__code="2000").credit, Decimal("150000.00"))

        repeat = self._confirm(
            order,
            {
                "items": [
                    {
                        "item_id": item.pk,
                        "received_quantity": "1",
                        "rejected_quantity": "0",
                    }
                ]
            },
        )
        self.assertEqual(repeat.status_code, status.HTTP_200_OK)
        self.assertEqual(
            repeat.data["purchase_receipt_id"], response.data["purchase_receipt_id"]
        )
        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("1500.000"))
        self.assertEqual(PurchaseReceipt.objects.filter(cafe=self.cafe).count(), 1)

    def test_partial_receipt_shortfall_and_payload_validation(self):
        order = self._order(Decimal("4"))
        item = order.items.get()
        self.client.force_authenticate(self.cafe_user)
        url = self._url("cafe-supply-order-confirm-delivery", order)

        invalid_payloads = [
            {"items": []},
            {"items": [{"item_id": item.pk, "received_quantity": "3", "rejected_quantity": "2"}]},
            {"items": [{"item_id": item.pk, "received_quantity": "-1"}]},
            {"items": [{"item_id": 999999, "received_quantity": "1"}]},
            {"items": [{"item_id": item.pk, "received_quantity": "2"}, {"item_id": item.pk, "received_quantity": "1"}]},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(url, payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        self.assertIsNone(order.received_at)
        self.assertIsNone(order.purchase_receipt_id)

        response = self._confirm(
            order,
            {"items": [{"item_id": item.pk, "received_quantity": "2"}]},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(str(response.data["items"][0]["shortfall_quantity"])),
            Decimal("2"),
        )
        self.assertTrue(response.data["has_discrepancy"])
        receipt = PurchaseReceipt.objects.get(pk=response.data["purchase_receipt_id"])
        self.assertEqual(receipt.total_amount, Decimal("100000.00"))
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("1000.000"))
        self.product.refresh_from_db()
        # 20 initial - 4 shipped + 2 shortfall returned to distributor stock.
        self.assertEqual(self.product.stock_quantity, Decimal("18"))
        movement = DistributorInventoryMovement.objects.get(
            product=self.product,
            movement_type=DistributorInventoryMovement.Type.RETURN,
        )
        self.assertEqual(movement.stock_delta, Decimal("2"))
        self.assertEqual(movement.stock_after, Decimal("18"))
        self.assertIn("کسری", movement.note)

    def test_fully_rejected_delivery_closes_order_without_receipt(self):
        order = self._order(Decimal("2"))
        item = order.items.get()

        response = self._confirm(
            order,
            {
                "items": [
                    {
                        "item_id": item.pk,
                        "received_quantity": "0",
                        "rejected_quantity": "2",
                        "discrepancy_note": "همه معیوب",
                    }
                ]
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["purchase_receipt_id"])
        self.assertIsNotNone(response.data["received_at"])
        self.assertFalse(response.data["can_confirm_delivery"])
        self.assertTrue(response.data["has_discrepancy"])
        order.refresh_from_db()
        self.assertIsNone(order.purchase_receipt_id)
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("0.000"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("20"))
        self.client.force_authenticate(self.cafe_user)
        detail = self.client.get(self._url("cafe-supply-order-detail", order))
        self.assertFalse(detail.data["can_confirm_delivery"])
        self.assertTrue(detail.data["has_discrepancy"])

    def test_return_approval_adjusts_stock_receipt_and_finance(self):
        order = self._order(Decimal("4"))
        self._receive_full(order)
        item = order.items.get()
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("2000.000"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("16"))

        self.client.force_authenticate(self.cafe_user)
        returns_url = self._url("cafe-supply-order-return-list", order)
        created = self.client.post(
            returns_url,
            {
                "reason": "کیفیت نامناسب",
                "items": [{"order_item_id": item.pk, "quantity": "1"}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["status"], "pending")
        self.assertEqual(created.data["reason"], "کیفیت نامناسب")
        self.assertEqual(
            Decimal(str(created.data["items"][0]["line_total"])), Decimal("50000")
        )
        return_id = created.data["id"]

        too_much = self.client.post(
            returns_url,
            {"items": [{"order_item_id": item.pk, "quantity": "4"}]},
            format="json",
        )
        self.assertEqual(too_much.status_code, status.HTTP_400_BAD_REQUEST)
        listed = self.client.get(returns_url)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listed.data), 1)

        self.client.force_authenticate(self.cashier)
        self.assertEqual(
            self.client.post(
                returns_url,
                {"items": [{"order_item_id": item.pk, "quantity": "1"}]},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(self.owner)
        distributor_list = self.client.get(reverse("distributor-return-list"))
        self.assertEqual(distributor_list.status_code, status.HTTP_200_OK)
        rows = (
            distributor_list.data["results"]
            if isinstance(distributor_list.data, dict)
            else distributor_list.data
        )
        self.assertEqual([row["id"] for row in rows], [return_id])
        review_url = reverse("distributor-return-review", args=[return_id])

        other_owner = get_user_model().objects.create_user(
            username="other-dist-owner", password="StrongPass123!"
        )
        other_dist = Distributor.objects.create(
            owner=other_owner,
            name="پخش دیگر",
            slug="other-returns-dist",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=other_dist,
            user=other_owner,
            role=DistributorEmployee.Role.OWNER,
        )
        self.client.force_authenticate(other_owner)
        self.assertEqual(
            self.client.post(
                review_url, {"action": "approved"}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.client.force_authenticate(self.delivery_user)
        self.assertEqual(
            self.client.post(
                review_url, {"action": "approved"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(self.owner)
        reviewed = self.client.post(
            review_url,
            {"action": "approved", "note": "تأیید مرجوعی"},
            format="json",
        )
        self.assertEqual(reviewed.status_code, status.HTTP_200_OK)
        self.assertEqual(reviewed.data["status"], "approved")
        self.assertEqual(reviewed.data["review_note"], "تأیید مرجوعی")
        self.assertIsNotNone(reviewed.data["reviewed_at"])

        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("1500.000"))
        self.assertEqual(ingredient.average_cost, Decimal("100.0000"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("17"))
        self.assertEqual(
            DistributorInventoryMovement.objects.filter(
                product=self.product,
                movement_type=DistributorInventoryMovement.Type.RETURN,
            ).count(),
            1,
        )
        receipt = PurchaseReceipt.objects.get(
            pk=DistributorOrder.objects.get(pk=order.pk).purchase_receipt_id
        )
        receipt_item = PurchaseReceiptItem.objects.get(receipt=receipt)
        self.assertEqual(receipt_item.quantity, Decimal("1500.000"))
        self.assertEqual(receipt_item.line_total, Decimal("150000.00"))
        self.assertEqual(receipt.total_amount, Decimal("150000.00"))
        transaction = InventoryTransaction.objects.get(
            cafe=self.cafe,
            transaction_type=InventoryTransaction.TransactionType.PURCHASE_RETURN,
        )
        self.assertEqual(transaction.quantity_delta, Decimal("-500.000"))
        self.assertEqual(transaction.purchase_receipt_id, receipt.pk)
        entry = JournalEntry.objects.get(
            cafe=self.cafe, source_type="purchase_return", source_id=str(return_id)
        )
        self.assertEqual(entry.lines.get(account__code="2000").debit, Decimal("50000.00"))
        self.assertEqual(entry.lines.get(account__code="1100").credit, Decimal("50000.00"))
        self.assertEqual(
            self.client.post(
                review_url, {"action": "rejected"}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_return_approval_respects_negative_stock_policy(self):
        order = self._order(Decimal("4"))
        self._receive_full(order)
        item = order.items.get()
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("2000.000"))
        Ingredient.objects.filter(pk=ingredient.pk).update(
            current_stock=Decimal("300.000")
        )
        CafeOperationalSettings.objects.update_or_create(
            cafe=self.cafe, defaults={"allow_negative_stock": False}
        )
        self.client.force_authenticate(self.cafe_user)
        url = self._url("cafe-supply-order-return-list", order)
        created = self.client.post(
            url,
            {"items": [{"order_item_id": item.pk, "quantity": "1"}]},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        return_id = created.data["id"]

        self.client.force_authenticate(self.owner)
        review_url = reverse("distributor-return-review", args=[return_id])
        blocked = self.client.post(
            review_url, {"action": "approved"}, format="json"
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("quantity", blocked.data)
        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("300.000"))
        self.assertEqual(
            DistributorReturn.objects.get(pk=return_id).status, "pending"
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal("16"))
        order.refresh_from_db()
        receipt = PurchaseReceipt.objects.get(pk=order.purchase_receipt_id)
        self.assertEqual(receipt.total_amount, Decimal("200000.00"))
        self.assertFalse(
            InventoryTransaction.objects.filter(
                cafe=self.cafe,
                transaction_type=InventoryTransaction.TransactionType.PURCHASE_RETURN,
            ).exists()
        )
        self.assertFalse(
            JournalEntry.objects.filter(
                cafe=self.cafe, source_type="purchase_return"
            ).exists()
        )

        CafeOperationalSettings.objects.filter(cafe=self.cafe).update(
            allow_negative_stock=True
        )
        approved = self.client.post(
            review_url, {"action": "approved"}, format="json"
        )
        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        self.assertEqual(approved.data["status"], "approved")
        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("-200.000"))

    def test_final_return_reconciles_rounding_and_clears_unit_cost(self):
        self.product.price = Decimal("10.05")
        self.product.base_quantity = Decimal("1")
        self.product.save(update_fields=["price", "base_quantity", "updated_at"])
        order = self._order(Decimal("1"))
        self._receive_full(order)
        item = order.items.get()
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("1.000"))
        order.refresh_from_db()
        receipt = PurchaseReceipt.objects.get(pk=order.purchase_receipt_id)
        self.assertEqual(receipt.total_amount, Decimal("10.05"))

        self.client.force_authenticate(self.cafe_user)
        url = self._url("cafe-supply-order-return-list", order)
        return_ids = []
        for quantity in ("0.333", "0.333", "0.334"):
            created = self.client.post(
                url,
                {"items": [{"order_item_id": item.pk, "quantity": quantity}]},
                format="json",
            )
            self.assertEqual(created.status_code, status.HTTP_201_CREATED)
            return_ids.append(created.data["id"])

        self.client.force_authenticate(self.owner)
        credited = []
        for return_id in return_ids:
            approved = self.client.post(
                reverse("distributor-return-review", args=[return_id]),
                {"action": "approved"},
                format="json",
            )
            self.assertEqual(approved.status_code, status.HTTP_200_OK)
            credited.append(Decimal(str(approved.data["items"][0]["line_total"])))

        self.assertEqual(credited, [Decimal("3.35"), Decimal("3.35"), Decimal("3.35")])
        self.assertEqual(sum(credited), Decimal("10.05"))
        receipt.refresh_from_db()
        self.assertEqual(receipt.total_amount, Decimal("0.00"))
        receipt_item = PurchaseReceiptItem.objects.get(receipt=receipt)
        self.assertEqual(receipt_item.quantity, Decimal("0.000"))
        self.assertEqual(receipt_item.line_total, Decimal("0.00"))
        self.assertEqual(receipt_item.unit_cost, Decimal("0.0000"))
        ingredient.refresh_from_db()
        self.assertEqual(ingredient.current_stock, Decimal("0.000"))
        posted = sum(
            line.debit
            for line in JournalLine.objects.filter(
                entry__cafe=self.cafe,
                entry__source_type="purchase_return",
                account__code="2000",
            )
        )
        self.assertEqual(posted, Decimal("10.05"))

    def test_return_of_aggregated_order_lines_credits_exact_receipt_total(self):
        second = DistributorProduct.objects.create(
            distributor=self.distributor,
            catalog_item=self.item,
            sku="RET-MILK-2",
            price=Decimal("80000"),
            stock_quantity=Decimal("10"),
            base_quantity=Decimal("500"),
            minimum_order_quantity=Decimal("1"),
        )
        order = create_distributor_order(
            cafe=self.cafe,
            user=self.cafe_user,
            distributor=self.distributor,
            items=[
                {"product_id": self.product.pk, "quantity": Decimal("1")},
                {"product_id": second.pk, "quantity": Decimal("1")},
            ],
        )
        for state in [
            DistributorOrder.Status.ACCEPTED,
            DistributorOrder.Status.PROCESSING,
            DistributorOrder.Status.SHIPPED,
            DistributorOrder.Status.DELIVERED,
        ]:
            order = transition_distributor_order(
                order=order, new_status=state, user=self.owner
            )
        self._receive_full(order)
        order.refresh_from_db()
        receipt = PurchaseReceipt.objects.get(pk=order.purchase_receipt_id)
        self.assertEqual(receipt.total_amount, Decimal("130000.00"))
        receipt_item = PurchaseReceiptItem.objects.get(receipt=receipt)
        self.assertEqual(receipt_item.quantity, Decimal("1000.000"))

        items = list(order.items.order_by("id"))
        self.client.force_authenticate(self.cafe_user)
        created = self.client.post(
            self._url("cafe-supply-order-return-list", order),
            {
                "items": [
                    {"order_item_id": items[0].pk, "quantity": "1"},
                    {"order_item_id": items[1].pk, "quantity": "1"},
                ]
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(self.owner)
        approved = self.client.post(
            reverse("distributor-return-review", args=[created.data["id"]]),
            {"action": "approved"},
            format="json",
        )
        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        receipt.refresh_from_db()
        self.assertEqual(receipt.total_amount, Decimal("0.00"))
        receipt_item.refresh_from_db()
        self.assertEqual(receipt_item.quantity, Decimal("0.000"))
        self.assertEqual(receipt_item.line_total, Decimal("0.00"))
        self.assertEqual(receipt_item.unit_cost, Decimal("0.0000"))
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("0.000"))

    def test_receiving_reactivates_inactive_same_name_supplier(self):
        self.distributor.phone = "02112345678"
        self.distributor.save()
        Supplier.objects.create(
            cafe=self.cafe,
            name=self.distributor.name,
            phone="",
            is_active=False,
        )
        order = self._order(Decimal("2"))
        response = self._confirm(order)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data["purchase_receipt_id"])
        supplier = Supplier.objects.get(cafe=self.cafe, name=self.distributor.name)
        self.assertTrue(supplier.is_active)
        self.assertEqual(supplier.phone, "02112345678")
        receipt = PurchaseReceipt.objects.get(
            pk=response.data["purchase_receipt_id"]
        )
        self.assertEqual(receipt.supplier_id, supplier.pk)
        self.assertEqual(receipt.total_amount, Decimal("100000.00"))

    def test_return_rejected_keeps_stock_and_validation(self):
        pending_order = self._order(Decimal("2"), deliver=False)
        self.client.force_authenticate(self.cafe_user)
        pending_url = self._url("cafe-supply-order-return-list", pending_order)
        self.assertEqual(
            self.client.post(
                pending_url,
                {"items": [{"order_item_id": pending_order.items.get().pk, "quantity": "1"}]},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        bad_format = reverse(
            "cafe-supply-order-return-list",
            kwargs={"cafe_slug": self.cafe.slug, "order_id": "bad-1"},
        )
        self.assertEqual(self.client.get(bad_format).status_code, status.HTTP_404_NOT_FOUND)

        order = self._order(Decimal("2"))
        item = order.items.get()
        url = self._url("cafe-supply-order-return-list", order)
        unreceived = self.client.post(
            url,
            {"items": [{"order_item_id": item.pk, "quantity": "1"}]},
            format="json",
        )
        self.assertEqual(unreceived.status_code, status.HTTP_400_BAD_REQUEST)
        self._receive_full(order)
        self.client.force_authenticate(self.cafe_user)
        created = self.client.post(
            url,
            {"items": [{"order_item_id": item.pk, "quantity": "1"}]},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        return_id = created.data["id"]
        self.client.force_authenticate(self.owner)
        rejected = self.client.post(
            reverse("distributor-return-review", args=[return_id]),
            {"action": "rejected", "note": "خارج از شرایط مرجوعی"},
            format="json",
        )
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.assertEqual(rejected.data["status"], "rejected")
        self.assertEqual(rejected.data["review_note"], "خارج از شرایط مرجوعی")
        self.assertIsNotNone(rejected.data["reviewed_at"])
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        self.assertEqual(ingredient.current_stock, Decimal("1000.000"))
        receipt = PurchaseReceipt.objects.get(cafe=self.cafe)
        self.assertEqual(receipt.total_amount, Decimal("100000.00"))
        self.assertFalse(
            JournalEntry.objects.filter(
                cafe=self.cafe, source_type="purchase_return"
            ).exists()
        )
        self.assertEqual(
            DistributorReturn.objects.get(pk=return_id).status, "rejected"
        )
        self.client.force_authenticate(self.cafe_user)
        allowed_again = self.client.post(
            url,
            {"items": [{"order_item_id": item.pk, "quantity": "2"}]},
            format="json",
        )
        self.assertEqual(allowed_again.status_code, status.HTTP_201_CREATED)

    def test_pending_returns_are_summed_against_received_quantity(self):
        order = self._order(Decimal("4"))
        self._receive_full(order)
        item = order.items.get()
        self.client.force_authenticate(self.cafe_user)
        url = self._url("cafe-supply-order-return-list", order)

        for quantity in ("2", "2"):
            response = self.client.post(
                url,
                {"items": [{"order_item_id": item.pk, "quantity": quantity}]},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        over = self.client.post(
            url,
            {"items": [{"order_item_id": item.pk, "quantity": "1"}]},
            format="json",
        )
        self.assertEqual(over.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(len(self.client.get(url).data), 2)

    def test_purchase_receipt_accepts_rejected_quantity_and_note(self):
        self.client.force_authenticate(self.cafe_user)
        ingredient = Ingredient.objects.get(cafe=self.cafe, catalog_item=self.item)
        response = self.client.post(
            reverse(
                "cafe-purchase-receipt-list",
                kwargs={"cafe_slug": self.cafe.slug},
            ),
            {
                "lines": [
                    {
                        "ingredient": ingredient.pk,
                        "quantity": "10",
                        "rejected_quantity": "2",
                        "discrepancy_note": "دو عدد شکسته",
                        "line_total": "100000",
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        line = response.data["items"][0]
        self.assertEqual(Decimal(str(line["rejected_quantity"])), Decimal("2"))
        self.assertEqual(line["discrepancy_note"], "دو عدد شکسته")
        self.assertEqual(Decimal(str(line["quantity"])), Decimal("10"))
        self.assertEqual(response.data["total_amount"], "100000.00")


class DistributorInvoiceSettlementAndReportTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username="billing-owner", password="StrongPass123!"
        )
        self.sales_user = User.objects.create_user(
            username="billing-sales", password="StrongPass123!"
        )
        self.delivery_user = User.objects.create_user(
            username="billing-delivery", password="StrongPass123!"
        )
        self.cafe_user = User.objects.create_user(
            username="billing-cafe", password="StrongPass123!"
        )
        self.outsider = User.objects.create_user(
            username="billing-outsider", password="StrongPass123!"
        )
        self.cafe = Cafe.objects.create(
            name="کافه صورت‌حساب", slug="billing-cafe", mobile_phone="09120000002"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.cafe_user, role=CafeEmployee.Role.MANAGER
        )
        self.distributor = Distributor.objects.create(
            owner=self.owner,
            name="پخش صورت‌حساب",
            slug="billing-distributor",
            status=Distributor.Status.ACTIVE,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.owner,
            role=DistributorEmployee.Role.OWNER,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.sales_user,
            role=DistributorEmployee.Role.SALES,
        )
        DistributorEmployee.objects.create(
            distributor=self.distributor,
            user=self.delivery_user,
            role=DistributorEmployee.Role.DELIVERY,
        )
        self.item = CatalogItem.objects.create(
            name="شیر", base_unit="milliliter", kind=CatalogItem.Kind.INGREDIENT
        )
        Ingredient.objects.create(
            cafe=self.cafe,
            name="شیر",
            catalog_item=self.item,
            unit="milliliter",
            current_stock=Decimal("0"),
            low_stock_threshold=Decimal("1"),
        )
        self.product = DistributorProduct.objects.create(
            distributor=self.distributor,
            catalog_item=self.item,
            sku="INV-MILK",
            price=Decimal("50000"),
            stock_quantity=Decimal("20"),
            base_quantity=Decimal("500"),
            minimum_order_quantity=Decimal("1"),
            low_stock_threshold=Decimal("5"),
        )
        self.cafe_user = self.cafe_user

    def _order(self, quantity=Decimal("4"), deliver=True, cafe=None):
        order = create_distributor_order(
            cafe=cafe or self.cafe,
            user=self.cafe_user,
            distributor=self.distributor,
            items=[{"product_id": self.product.pk, "quantity": quantity}],
        )
        if deliver:
            for state in [
                DistributorOrder.Status.ACCEPTED,
                DistributorOrder.Status.PROCESSING,
                DistributorOrder.Status.SHIPPED,
                DistributorOrder.Status.DELIVERED,
            ]:
                order = transition_distributor_order(
                    order=order, new_status=state, user=self.owner
                )
        return order

    def _rows(self, data):
        return data["results"] if isinstance(data, dict) else data

    def test_invoice_issue_is_idempotent_and_scoped(self):
        order = self._order(Decimal("4"))
        url = reverse("distributor-order-invoice", args=[order.pk])
        self.client.force_authenticate(self.delivery_user)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(url, {}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(self.sales_user)
        created = self.client.post(url, {"note": "صورت‌حساب اول"}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["invoice_number"], f"INV-{order.pk:07d}")
        self.assertEqual(created.data["order_number"], order.order_number)
        self.assertEqual(Decimal(str(created.data["total"])), Decimal("200000.00"))
        self.assertEqual(Decimal(str(created.data["net_total"])), Decimal("200000.00"))
        self.assertEqual(Decimal(str(created.data["paid_amount"])), Decimal("0.00"))
        self.assertEqual(Decimal(str(created.data["balance"])), Decimal("200000.00"))
        self.assertEqual(created.data["note"], "صورت‌حساب اول")
        self.assertEqual(created.data["issued_by_name"], "billing-sales")
        self.assertEqual(len(created.data["items"]), 1)
        self.assertEqual(created.data["items"][0]["product_name"], "شیر")

        repeat = self.client.post(url, {}, format="json")
        self.assertEqual(repeat.status_code, status.HTTP_200_OK)
        self.assertEqual(repeat.data["id"], created.data["id"])
        self.assertEqual(
            DistributorInvoice.objects.filter(distributor=self.distributor).count(), 1
        )
        fetched = self.client.get(url)
        self.assertEqual(fetched.status_code, status.HTTP_200_OK)
        self.assertEqual(fetched.data["invoice_number"], created.data["invoice_number"])

        listing = self.client.get(reverse("distributor-invoice-list"))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(len(self._rows(listing.data)), 1)
        searched = self.client.get(
            reverse("distributor-invoice-list"), {"search": created.data["invoice_number"]}
        )
        self.assertEqual(len(self._rows(searched.data)), 1)
        missing = self.client.get(
            reverse("distributor-invoice-list"), {"search": "وجود ندارد"}
        )
        self.assertEqual(len(self._rows(missing.data)), 0)
        self.assertEqual(
            self.client.get(
                reverse("distributor-invoice-list"), {"payment_status": "unknown"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        detail = self.client.get(
            reverse("distributor-invoice-detail", args=[created.data["id"]])
        )
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["invoice_number"], created.data["invoice_number"])

        self.client.force_authenticate(self.cafe_user)
        cafe_list = self.client.get(
            reverse(
                "cafe-procurement-invoice-list",
                kwargs={"cafe_slug": self.cafe.slug},
            )
        )
        self.assertEqual(cafe_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row["invoice_number"] for row in cafe_list.data],
            [created.data["invoice_number"]],
        )

        self.client.force_authenticate(self.outsider)
        self.assertEqual(
            self.client.get(reverse("distributor-invoice-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        cancelled_order = self._order(Decimal("1"), deliver=False)
        self.client.force_authenticate(self.owner)
        cancelled = self.client.post(
            reverse("distributor-order-set-status", args=[cancelled_order.pk]),
            {"status": DistributorOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        blocked = self.client.post(
            reverse("distributor-order-invoice", args=[cancelled_order.pk]),
            {},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", blocked.data)

    def test_record_payment_partial_full_and_validation(self):
        order = self._order(Decimal("4"))
        url = reverse("distributor-order-payments", args=[order.pk])

        self.client.force_authenticate(self.delivery_user)
        denied = self.client.post(
            url,
            {"amount": "50000", "method": "transfer", "reference": "TRX-1"},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.sales_user)
        partial = self.client.post(
            url,
            {
                "amount": "50000",
                "method": "transfer",
                "reference": "TRX-1",
                "note": "علی‌الحساب",
            },
            format="json",
        )
        self.assertEqual(partial.status_code, status.HTTP_201_CREATED, partial.data)
        self.assertEqual(Decimal(str(partial.data["amount"])), Decimal("50000.00"))
        self.assertEqual(partial.data["method_display"], "حواله/کارت‌به‌کارت")
        self.assertEqual(partial.data["order_number"], order.order_number)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, DistributorOrder.PaymentStatus.PARTIAL)

        for payload, field in (
            ({"amount": "200000", "method": "cash"}, "amount"),
            ({"amount": "0", "method": "cash"}, "amount"),
            ({"amount": "-10", "method": "cash"}, "amount"),
            ({"amount": "abc", "method": "cash"}, "amount"),
            ({"amount": "1000", "method": "crypto"}, "method"),
        ):
            response = self.client.post(url, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, payload)
            self.assertIn(field, response.data)
        self.assertEqual(order.payments.count(), 1)

        listed = self.client.get(url)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(listed.data), 1)
        all_payments = self.client.get(reverse("distributor-payment-list"))
        self.assertEqual(all_payments.status_code, status.HTTP_200_OK)
        self.assertEqual(len(self._rows(all_payments.data)), 1)
        filtered = self.client.get(
            reverse("distributor-payment-list"), {"method": "transfer"}
        )
        self.assertEqual(len(self._rows(filtered.data)), 1)
        self.assertEqual(
            self.client.get(
                reverse("distributor-payment-list"), {"method": "crypto"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(
                reverse("distributor-payment-list"), {"order": "abc"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        invoice = self.client.post(
            reverse("distributor-order-invoice", args=[order.pk]), {}, format="json"
        )
        self.assertEqual(invoice.status_code, status.HTTP_201_CREATED, invoice.data)
        self.assertEqual(Decimal(str(invoice.data["paid_amount"])), Decimal("50000.00"))
        self.assertEqual(Decimal(str(invoice.data["balance"])), Decimal("150000.00"))
        self.assertEqual(len(invoice.data["payments"]), 1)

        rest = self.client.post(
            url, {"amount": "150000", "method": "cash"}, format="json"
        )
        self.assertEqual(rest.status_code, status.HTTP_201_CREATED, rest.data)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, DistributorOrder.PaymentStatus.PAID)
        extra = self.client.post(
            url, {"amount": "1", "method": "cash"}, format="json"
        )
        self.assertEqual(extra.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", extra.data)

        pending = self._order(Decimal("2"), deliver=False)
        pending_url = reverse("distributor-order-payments", args=[pending.pk])
        paid_pending = self.client.post(
            pending_url, {"amount": "10000", "method": "cash"}, format="json"
        )
        self.assertEqual(paid_pending.status_code, status.HTTP_201_CREATED)
        blocked_cancel = self.client.post(
            reverse("distributor-order-set-status", args=[pending.pk]),
            {"status": DistributorOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(blocked_cancel.status_code, status.HTTP_400_BAD_REQUEST)
        pending.refresh_from_db()
        self.assertEqual(pending.status, DistributorOrder.Status.PENDING)
        self.assertEqual(pending.payment_status, DistributorOrder.PaymentStatus.PARTIAL)

    def test_payment_and_return_credit_settles_balance(self):
        order = self._order(Decimal("4"))
        self.client.force_authenticate(self.cafe_user)
        received = self.client.post(
            reverse(
                "cafe-supply-order-confirm-delivery",
                kwargs={
                    "cafe_slug": self.cafe.slug,
                    "order_id": f"distributor-{order.pk}",
                },
            ),
            format="json",
        )
        self.assertEqual(received.status_code, status.HTTP_200_OK, received.data)
        item = order.items.get()
        created_return = self.client.post(
            reverse(
                "cafe-supply-order-return-list",
                kwargs={
                    "cafe_slug": self.cafe.slug,
                    "order_id": f"distributor-{order.pk}",
                },
            ),
            {
                "reason": "کیفیت نامناسب",
                "items": [{"order_item_id": item.pk, "quantity": "1"}],
            },
            format="json",
        )
        self.assertEqual(created_return.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(self.owner)
        reviewed = self.client.post(
            reverse("distributor-return-review", args=[created_return.data["id"]]),
            {"action": "approved", "note": "تأیید مرجوعی"},
            format="json",
        )
        self.assertEqual(reviewed.status_code, status.HTTP_200_OK, reviewed.data)

        invoice_url = reverse("distributor-order-invoice", args=[order.pk])
        issued = self.client.post(invoice_url, {}, format="json")
        self.assertEqual(issued.status_code, status.HTTP_201_CREATED, issued.data)
        self.assertEqual(Decimal(str(issued.data["total"])), Decimal("200000.00"))
        self.assertEqual(
            Decimal(str(issued.data["return_credit"])), Decimal("50000.00")
        )
        self.assertEqual(Decimal(str(issued.data["net_total"])), Decimal("150000.00"))
        self.assertEqual(Decimal(str(issued.data["balance"])), Decimal("150000.00"))

        payments_url = reverse("distributor-order-payments", args=[order.pk])
        over = self.client.post(
            payments_url, {"amount": "150001", "method": "cash"}, format="json"
        )
        self.assertEqual(over.status_code, status.HTTP_400_BAD_REQUEST)
        settled = self.client.post(
            payments_url, {"amount": "150000", "method": "card"}, format="json"
        )
        self.assertEqual(settled.status_code, status.HTTP_201_CREATED, settled.data)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, DistributorOrder.PaymentStatus.PAID)
        fetched = self.client.get(invoice_url)
        self.assertEqual(Decimal(str(fetched.data["balance"])), Decimal("0.00"))
        self.assertEqual(Decimal(str(fetched.data["paid_amount"])), Decimal("150000.00"))

    def test_sales_report_groups_products_and_cafes(self):
        first = self._order(Decimal("4"))
        cancelled_order = self._order(Decimal("2"), deliver=False)
        self.client.force_authenticate(self.owner)
        cancelled = self.client.post(
            reverse("distributor-order-set-status", args=[cancelled_order.pk]),
            {"status": DistributorOrder.Status.CANCELLED},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)

        today = timezone.localdate()
        url = reverse("distributor-report-sales")
        report = self.client.get(
            url, {"from": today.isoformat(), "to": today.isoformat()}
        )
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["summary"]["order_count"], 1)
        self.assertEqual(report.data["summary"]["cancelled_count"], 1)
        self.assertEqual(report.data["summary"]["item_quantity"], Decimal("4"))
        self.assertEqual(
            Decimal(str(report.data["summary"]["subtotal"])), Decimal("200000.00")
        )
        self.assertEqual(
            Decimal(str(report.data["summary"]["total"])), Decimal("200000.00")
        )
        product_row = report.data["products"][0]
        self.assertEqual(product_row["product_name"], "شیر")
        self.assertEqual(product_row["sku"], "INV-MILK")
        self.assertEqual(product_row["quantity"], Decimal("4"))
        self.assertEqual(
            Decimal(str(product_row["revenue"])), Decimal("200000.00")
        )
        self.assertEqual(product_row["order_count"], 1)
        cafe_row = report.data["cafes"][0]
        self.assertEqual(cafe_row["cafe_name"], self.cafe.name)
        self.assertEqual(cafe_row["order_count"], 1)
        self.assertEqual(Decimal(str(cafe_row["total"])), Decimal("200000.00"))

        old = self.client.get(
            url, {"from": "2020-01-01", "to": "2020-01-31"}
        )
        self.assertEqual(old.data["summary"]["order_count"], 0)
        self.assertEqual(old.data["products"], [])
        self.assertEqual(
            self.client.get(
                url, {"from": today.isoformat(), "to": "2020-01-01"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(url, {"from": "not-a-date"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        csv_response = self.client.get(
            url, {"from": today.isoformat(), "to": today.isoformat(), "export": "csv"}
        )
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        self.assertTrue(csv_response["Content-Type"].startswith("text/csv"))
        content = csv_response.content.decode("utf-8-sig")
        self.assertIn("نام محصول,کد کالا,بسته,تعداد سفارش,مقدار فروش,درآمد", content)
        self.assertIn("شیر,INV-MILK,,1,4.000,200000.00", content)

        xlsx_response = self.client.get(
            url, {"from": today.isoformat(), "to": today.isoformat(), "export": "xlsx"}
        )
        self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)
        from io import BytesIO

        from openpyxl import load_workbook

        sheet = load_workbook(BytesIO(xlsx_response.content)).active
        self.assertEqual(sheet.cell(row=1, column=1).value, "نام محصول")
        self.assertEqual(sheet.cell(row=2, column=1).value, "شیر")
        self.assertEqual(float(sheet.cell(row=2, column=6).value), 200000.0)
        self.assertEqual(
            self.client.get(url, {"export": "pdf"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.client.force_authenticate(self.cafe_user)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(first.pk)

    def test_inventory_report_filters_and_exports(self):
        sugar = CatalogItem.objects.create(
            name="شکر", base_unit="gram", kind=CatalogItem.Kind.INGREDIENT
        )
        DistributorProduct.objects.create(
            distributor=self.distributor,
            catalog_item=sugar,
            sku="INV-SUGAR",
            price=Decimal("20000"),
            stock_quantity=Decimal("3"),
            reserved_quantity=Decimal("1"),
            low_stock_threshold=Decimal("2"),
            base_quantity=Decimal("1000"),
            minimum_order_quantity=Decimal("1"),
        )
        self.client.force_authenticate(self.owner)
        url = reverse("distributor-report-inventory")
        report = self.client.get(url)
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["summary"]["product_count"], 2)
        self.assertEqual(report.data["summary"]["low_stock_count"], 1)
        self.assertEqual(report.data["summary"]["out_of_stock_count"], 0)
        self.assertEqual(
            Decimal(str(report.data["summary"]["stock_value"])), Decimal("1060000.00")
        )
        by_name = {row["product_name"]: row for row in report.data["products"]}
        self.assertFalse(by_name["شیر"]["is_low_stock"])
        self.assertTrue(by_name["شکر"]["is_low_stock"])
        self.assertEqual(by_name["شکر"]["available_quantity"], Decimal("2.000"))

        low = self.client.get(url, {"low_stock": "true"})
        self.assertEqual(
            [row["product_name"] for row in low.data["products"]], ["شکر"]
        )
        enough = self.client.get(url, {"low_stock": "false"})
        self.assertEqual(
            [row["product_name"] for row in enough.data["products"]], ["شیر"]
        )
        self.assertEqual(
            self.client.get(url, {"low_stock": "maybe"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        searched = self.client.get(url, {"search": "شکر"})
        self.assertEqual(searched.data["summary"]["product_count"], 1)
        searched_sku = self.client.get(url, {"search": "INV-MILK"})
        self.assertEqual(
            [row["product_name"] for row in searched_sku.data["products"]], ["شیر"]
        )

        csv_response = self.client.get(url, {"export": "csv"})
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        content = csv_response.content.decode("utf-8-sig")
        self.assertTrue(content.startswith("شناسه کالا,نام کالا,کد کالا,بسته,موجودی,"))
        self.assertIn("شکر,INV-SUGAR", content)
        xlsx_response = self.client.get(url, {"export": "xlsx"})
        self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)
        from io import BytesIO

        from openpyxl import load_workbook

        sheet = load_workbook(BytesIO(xlsx_response.content)).active
        self.assertEqual(sheet.cell(row=1, column=2).value, "نام کالا")
        self.assertEqual(
            {sheet.cell(row=2, column=2).value, sheet.cell(row=3, column=2).value},
            {"شیر", "شکر"},
        )

    def test_outstanding_report_tracks_balance_overdue_and_payments(self):
        order = self._order(Decimal("4"))
        pending = self._order(Decimal("2"), deliver=False)
        self.client.force_authenticate(self.owner)
        invoice_url = reverse("distributor-order-invoice", args=[order.pk])
        invoice = self.client.post(invoice_url, {}, format="json")
        self.assertEqual(invoice.status_code, status.HTTP_201_CREATED)

        old_delivery = timezone.now() - timedelta(days=40)
        DistributorOrder.objects.filter(pk=order.pk).update(delivered_at=old_delivery)
        url = reverse("distributor-report-outstanding")
        report = self.client.get(url)
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["summary"]["order_count"], 2)
        self.assertEqual(report.data["summary"]["cafe_count"], 1)
        self.assertEqual(report.data["summary"]["overdue_count"], 1)
        self.assertEqual(
            Decimal(str(report.data["summary"]["outstanding"])), Decimal("300000.00")
        )
        self.assertEqual(
            Decimal(str(report.data["summary"]["overdue_amount"])), Decimal("200000.00")
        )
        rows = {row["order_number"]: row for row in report.data["orders"]}
        delivered_row = rows[order.order_number]
        self.assertTrue(delivered_row["is_overdue"])
        self.assertEqual(delivered_row["days_overdue"], 10)
        self.assertEqual(delivered_row["invoice_number"], invoice.data["invoice_number"])
        self.assertEqual(
            Decimal(str(delivered_row["balance"])), Decimal("200000.00")
        )
        self.assertFalse(rows[pending.order_number]["is_overdue"])
        self.assertEqual(rows[pending.order_number]["invoice_number"], "")
        cafe_row = report.data["cafes"][0]
        self.assertEqual(cafe_row["cafe_name"], self.cafe.name)
        self.assertEqual(cafe_row["order_count"], 2)
        self.assertEqual(Decimal(str(cafe_row["balance"])), Decimal("300000.00"))
        self.assertEqual(Decimal(str(cafe_row["overdue_amount"])), Decimal("200000.00"))

        relaxed = self.client.get(url, {"term_days": "60"})
        self.assertEqual(relaxed.data["summary"]["overdue_count"], 0)
        self.assertEqual(
            Decimal(str(relaxed.data["summary"]["overdue_amount"])), Decimal("0.00")
        )
        self.assertEqual(
            self.client.get(url, {"term_days": "abc"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        paid = self.client.post(
            reverse("distributor-order-payments", args=[order.pk]),
            {"amount": "50000", "method": "cash"},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_201_CREATED)
        after = self.client.get(url)
        self.assertEqual(
            Decimal(str(after.data["summary"]["outstanding"])), Decimal("250000.00")
        )
        self.assertEqual(
            Decimal(str(after.data["summary"]["paid_amount"])), Decimal("50000.00")
        )
        self.assertEqual(
            Decimal(str(after.data["summary"]["overdue_amount"])), Decimal("150000.00")
        )

        csv_response = self.client.get(url, {"export": "csv"})
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        content = csv_response.content.decode("utf-8-sig")
        self.assertTrue(content.startswith("شماره سفارش,کافه,وضعیت,وضعیت پرداخت,"))
        self.assertIn(invoice.data["invoice_number"], content)
        xlsx_response = self.client.get(url, {"export": "xlsx"})
        self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)
        from io import BytesIO

        from openpyxl import load_workbook

        sheet = load_workbook(BytesIO(xlsx_response.content)).active
        self.assertEqual(sheet.cell(row=1, column=1).value, "شماره سفارش")

    def test_cafe_procurement_endpoints_accept_slug_and_cancel_order(self):
        self.client.force_authenticate(self.cafe_user)
        catalog = self.client.get(
            reverse(
                "cafe-procurement-catalog", kwargs={"cafe_slug": self.cafe.slug}
            )
        )
        self.assertEqual(catalog.status_code, status.HTTP_200_OK)
        self.assertEqual(catalog.data[0]["sku"], "INV-MILK")

        orders_url = reverse(
            "cafe-procurement-order-list", kwargs={"cafe_slug": self.cafe.slug}
        )
        created = self.client.post(
            orders_url,
            {
                "distributor_id": self.distributor.pk,
                "items": [{"product_id": self.product.pk, "quantity": "2"}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        listed = self.client.get(orders_url)
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual([row["order_number"] for row in listed.data], [created.data["order_number"]])

        cancelled = self.client.post(
            reverse(
                "cafe-procurement-order-cancel",
                kwargs={"cafe_slug": self.cafe.slug, "pk": created.data["id"]},
            )
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK, cancelled.data)
        self.assertEqual(cancelled.data["status"], DistributorOrder.Status.CANCELLED)

    def test_procurement_order_ignores_client_supplied_shipping_fee(self):
        self.client.force_authenticate(self.cafe_user)
        orders_url = reverse(
            "cafe-procurement-order-list", kwargs={"cafe_slug": self.cafe.slug}
        )

        created = self.client.post(
            orders_url,
            {
                "distributor_id": self.distributor.pk,
                "items": [{"product_id": self.product.pk, "quantity": "2"}],
                "shipping_fee": "999999.00",
            },
            format="json",
        )

        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        order = DistributorOrder.objects.get(pk=created.data["id"])
        self.assertEqual(order.shipping_fee, Decimal("0.00"))
        self.assertEqual(order.total, order.subtotal)
        self.assertEqual(created.data["shipping_fee"], "0.00")
