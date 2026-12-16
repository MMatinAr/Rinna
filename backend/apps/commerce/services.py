from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Distributor, DistributorEmployee, DistributorOrder, DistributorOrderItem, DistributorProduct, DistributorPriceHistory


@transaction.atomic
def create_distributor_order(*, cafe, user, distributor, items, delivery_address="", requested_delivery_date=None, notes="", shipping_fee=Decimal("0")):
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
        order_number="TEMP", subtotal=subtotal, shipping_fee=shipping_fee,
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
    if new_status == DistributorOrder.Status.CANCELLED:
        for line in lines:
            product = DistributorProduct.objects.select_for_update().get(pk=line.product_id)
            product.reserved_quantity -= line.quantity
            product.save(update_fields=["reserved_quantity", "updated_at"])
        locked.cancelled_at = timezone.now()
    elif new_status == DistributorOrder.Status.SHIPPED:
        for line in lines:
            product = DistributorProduct.objects.select_for_update().get(pk=line.product_id)
            if product.reserved_quantity < line.quantity or product.stock_quantity < line.quantity:
                raise ValidationError("موجودی رزروشده برای ارسال کافی نیست.")
            product.reserved_quantity -= line.quantity
            product.stock_quantity -= line.quantity
            product.save(update_fields=["reserved_quantity", "stock_quantity", "updated_at"])
        locked.shipped_at = timezone.now()
    elif new_status == DistributorOrder.Status.ACCEPTED:
        locked.accepted_at = timezone.now()
    elif new_status == DistributorOrder.Status.DELIVERED:
        locked.delivered_at = timezone.now()
    locked.status = new_status
    locked.save(update_fields=["status", "accepted_at", "shipped_at", "delivered_at", "cancelled_at", "updated_at"])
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
