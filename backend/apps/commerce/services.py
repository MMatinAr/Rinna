from decimal import Decimal
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.cafes.models import Ingredient, Supplier
from apps.cafes.services import create_purchase_receipt
from .models import Distributor, DistributorEmployee, DistributorInventoryMovement, DistributorOrder, DistributorOrderEvent, DistributorOrderItem, DistributorProduct, DistributorPriceHistory
from .units import convert_quantity


@transaction.atomic
def create_distributor_order(*, cafe, user, distributor, items, delivery_address="", requested_delivery_date=None, notes="", shipping_fee=Decimal("0"), idempotency_key=""):
    if idempotency_key:
        existing = DistributorOrder.objects.filter(cafe=cafe, idempotency_key=idempotency_key).first()
        if existing is not None:
            return existing
    if distributor.status != Distributor.Status.ACTIVE:
        raise ValidationError("این شرکت پخش در حال حاضر سفارش نمی‌پذیرد.")
    if not items:
        raise ValidationError({"items": "سبد سفارش خالی است."})
    ids = sorted({int(row["product_id"]) for row in items})
    products = {p.pk: p for p in DistributorProduct.objects.select_for_update().filter(pk__in=ids, distributor=distributor, is_active=True).select_related("catalog_item").order_by("pk")}
    if len(products) != len(ids):
        raise ValidationError({"items": "یک یا چند محصول دیگر قابل سفارش نیست."})
    normalized = []
    subtotal = Decimal("0")
    for row in items:
        product = products[int(row["product_id"])]
        quantity = Decimal(str(row["quantity"]))
        if quantity <= 0 or quantity < product.minimum_order_quantity:
            raise ValidationError({"quantity": f"حداقل سفارش «{product.catalog_item.name}» {product.minimum_order_quantity} است."})
        if product.available_quantity < quantity:
            raise ValidationError({"stock": f"موجودی «{product.catalog_item.name}» کافی نیست."})
        line_total = (product.price * quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        normalized.append((product, quantity, line_total))
    order = DistributorOrder.objects.create(
        distributor=distributor, cafe=cafe, created_by=user,
        order_number=f"TEMP-{uuid4().hex}", idempotency_key=idempotency_key,
        subtotal=subtotal, shipping_fee=shipping_fee,
        total=subtotal + shipping_fee, delivery_address=delivery_address,
        requested_delivery_date=requested_delivery_date, notes=notes,
    )
    order.order_number = f"DP-{order.pk:07d}"
    order.save(update_fields=["order_number"])
    DistributorOrderItem.objects.bulk_create([
        DistributorOrderItem(
            order=order, product=product, product_name=product.catalog_item.name,
            sku=product.sku, package_label=product.package_label,
            unit_price=product.price, quantity=quantity, line_total=line_total,
        ) for product, quantity, line_total in normalized
    ])
    for product, quantity, _ in normalized:
        product.reserved_quantity += quantity
        product.save(update_fields=["reserved_quantity", "updated_at"])
        DistributorInventoryMovement.objects.create(
            product=product, movement_type=DistributorInventoryMovement.Type.RESERVATION,
            reserved_delta=quantity, stock_after=product.stock_quantity,
            reserved_after=product.reserved_quantity, reference=order.order_number,
            note="رزرو موجودی برای سفارش کافه", created_by=user,
        )
    DistributorOrderEvent.objects.create(
        order=order, from_status="", to_status=order.status, actor=user, note="ثبت سفارش توسط کافه"
    )
    return order


ORDER_TRANSITIONS = {
    DistributorOrder.Status.PENDING: {DistributorOrder.Status.ACCEPTED, DistributorOrder.Status.CANCELLED},
    DistributorOrder.Status.ACCEPTED: {DistributorOrder.Status.PROCESSING, DistributorOrder.Status.CANCELLED},
    DistributorOrder.Status.PROCESSING: {DistributorOrder.Status.SHIPPED, DistributorOrder.Status.CANCELLED},
    DistributorOrder.Status.SHIPPED: {DistributorOrder.Status.DELIVERED},
    DistributorOrder.Status.DELIVERED: set(),
    DistributorOrder.Status.CANCELLED: set(),
}


@transaction.atomic
def transition_distributor_order(*, order, new_status, user):
    locked = DistributorOrder.objects.select_for_update().get(pk=order.pk)
    if new_status not in ORDER_TRANSITIONS.get(locked.status, set()):
        raise ValidationError({"status": "تغییر وضعیت انتخاب‌شده مجاز نیست."})
    lines = list(locked.items.select_related("product").order_by("product_id"))
    previous_status = locked.status
    if new_status == DistributorOrder.Status.CANCELLED:
        for line in lines:
            product = DistributorProduct.objects.select_for_update().get(pk=line.product_id)
            product.reserved_quantity -= line.quantity
            product.save(update_fields=["reserved_quantity", "updated_at"])
            DistributorInventoryMovement.objects.create(
                product=product, movement_type=DistributorInventoryMovement.Type.RELEASE,
                reserved_delta=-line.quantity, stock_after=product.stock_quantity,
                reserved_after=product.reserved_quantity, reference=locked.order_number,
                note="لغو سفارش و آزادسازی موجودی", created_by=user,
            )
        locked.cancelled_at = timezone.now()
    elif new_status == DistributorOrder.Status.SHIPPED:
        for line in lines:
            product = DistributorProduct.objects.select_for_update().get(pk=line.product_id)
            if product.reserved_quantity < line.quantity or product.stock_quantity < line.quantity:
                raise ValidationError("موجودی رزروشده برای ارسال کافی نیست.")
            product.reserved_quantity -= line.quantity
            product.stock_quantity -= line.quantity
            product.save(update_fields=["reserved_quantity", "stock_quantity", "updated_at"])
            DistributorInventoryMovement.objects.create(
                product=product, movement_type=DistributorInventoryMovement.Type.SHIPMENT,
                stock_delta=-line.quantity, reserved_delta=-line.quantity,
                stock_after=product.stock_quantity, reserved_after=product.reserved_quantity,
                reference=locked.order_number, note="کسر موجودی هنگام ارسال سفارش", created_by=user,
            )
        locked.shipped_at = timezone.now()
    elif new_status == DistributorOrder.Status.ACCEPTED:
        locked.accepted_at = timezone.now()
    elif new_status == DistributorOrder.Status.DELIVERED:
        locked.delivered_at = timezone.now()
    locked.status = new_status
    locked.save(update_fields=["status", "accepted_at", "shipped_at", "delivered_at", "cancelled_at", "updated_at"])
    DistributorOrderEvent.objects.create(
        order=locked, from_status=previous_status, to_status=new_status, actor=user
    )
    return locked


@transaction.atomic
def update_distributor_product_price(*, product, new_price, user, note=""):
    new_price = Decimal(str(new_price))
    if new_price < 0:
        raise ValidationError({"price": "قیمت نمی‌تواند منفی باشد."})
    locked = DistributorProduct.objects.select_for_update().get(pk=product.pk)
    if locked.price == new_price:
        return locked
    DistributorPriceHistory.objects.create(product=locked, previous_price=locked.price, new_price=new_price, changed_by=user, note=note)
    locked.price = new_price
    locked.save(update_fields=["price", "updated_at"])
    return locked


@transaction.atomic
def adjust_distributor_stock(*, product, delta, user, note):
    delta = Decimal(str(delta))
    if delta == 0:
        raise ValidationError({"delta": "مقدار اصلاح موجودی نمی‌تواند صفر باشد."})
    locked = DistributorProduct.objects.select_for_update().get(pk=product.pk)
    next_stock = locked.stock_quantity + delta
    if next_stock < locked.reserved_quantity:
        raise ValidationError({"delta": "موجودی جدید از مقدار رزروشده کمتر می‌شود."})
    if next_stock < 0:
        raise ValidationError({"delta": "موجودی نمی‌تواند منفی شود."})
    locked.stock_quantity = next_stock
    locked.save(update_fields=["stock_quantity", "updated_at"])
    DistributorInventoryMovement.objects.create(
        product=locked, movement_type=DistributorInventoryMovement.Type.ADJUSTMENT,
        stock_delta=delta, stock_after=locked.stock_quantity,
        reserved_after=locked.reserved_quantity, note=note, created_by=user,
    )
    return locked


@transaction.atomic
def receive_distributor_order(*, order, user):
    locked = DistributorOrder.objects.select_for_update().select_related("cafe", "distributor").get(pk=order.pk)
    if locked.status != DistributorOrder.Status.DELIVERED:
        raise ValidationError({"status": "فقط سفارش تحویل‌شده قابل ورود به انبار است."})
    if locked.purchase_receipt_id:
        return locked
    lines = list(locked.items.select_related("product__catalog_item").order_by("id"))
    catalog_ids = {line.product.catalog_item_id for line in lines}
    ingredients = {
        row.catalog_item_id: row
        for row in Ingredient.objects.filter(cafe=locked.cafe, catalog_item_id__in=catalog_ids, is_active=True)
    }
    missing = [line.product_name for line in lines if line.product.catalog_item_id not in ingredients]
    if missing:
        raise ValidationError({"mapping": "ابتدا مواد اولیه متناظر را به کاتالوگ مشترک وصل کنید: " + "، ".join(missing)})
    grouped = {}
    for line in lines:
        ingredient = ingredients[line.product.catalog_item_id]
        try:
            quantity = convert_quantity(
                line.quantity * line.product.base_quantity,
                line.product.catalog_item.base_unit,
                ingredient.unit,
            )
        except ValidationError:
            raise ValidationError({"unit": f"واحد کاتالوگ «{line.product_name}» با واحد ماده اولیه کافه هم‌بعد نیست."})
        current = grouped.setdefault(ingredient.pk, {"ingredient": ingredient.pk, "quantity": Decimal("0"), "line_total": Decimal("0")})
        current["quantity"] += quantity
        current["line_total"] += line.line_total
    supplier, _ = Supplier.objects.get_or_create(
        cafe=locked.cafe, name=locked.distributor.name,
        defaults={"phone": locked.distributor.phone, "is_active": True},
    )
    receipt = create_purchase_receipt(
        cafe=locked.cafe, supplier_id=supplier.pk, lines=list(grouped.values()),
        notes=f"ورود از سفارش پخش {locked.order_number}", user=user,
    )
    locked.purchase_receipt = receipt
    locked.received_at = timezone.now()
    locked.received_by = user
    locked.save(update_fields=["purchase_receipt", "received_at", "received_by", "updated_at"])
    DistributorOrderEvent.objects.create(
        order=locked, from_status=locked.status, to_status=locked.status,
        actor=user, note=f"دریافت کالا و ثبت رسید انبار {receipt.receipt_number}",
    )
    return locked
