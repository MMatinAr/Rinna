from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from apps.cafes.models import Cafe, CafeEmployee, Ingredient
from .models import CatalogItem, Distributor, DistributorEmployee, DistributorOrder, DistributorProduct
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
