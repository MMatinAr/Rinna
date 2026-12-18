from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.cafes.models import (
    Ingredient,
    InventoryTransaction,
    PurchaseReceipt,
    PurchaseReceiptItem,
    Supplier,
)
from apps.cafes.services import (
    _allow_negative_stock,
    _recalculate_ingredient_average_cost,
    create_purchase_receipt,
)
from .models import Distributor, DistributorEmployee, DistributorInventoryMovement, DistributorOrder, DistributorOrderEvent, DistributorOrderItem, DistributorProduct, DistributorPriceHistory, DistributorReturn, DistributorReturnItem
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


def _parse_receipt_items(items, order_items):
    """Normalize received/rejected quantities for every line of one order."""
    if items is None:
        return {
            item.pk: {
                "received": item.quantity,
                "rejected": Decimal("0"),
                "note": "",
            }
            for item in order_items
        }
    by_id = {item.pk: item for item in order_items}
    result = {}
    for row in items:
        try:
            item_id = int(row["item_id"])
        except (KeyError, TypeError, ValueError):
            raise ValidationError({"items": "شناسه ردیف سفارش معتبر نیست."})
        if item_id in result or item_id not in by_id:
            raise ValidationError({"items": "ردیف سفارش نامعتبر یا تکراری است."})
        try:
            received = Decimal(str(row.get("received_quantity", 0)))
            rejected = Decimal(str(row.get("rejected_quantity", 0)))
        except (InvalidOperation, TypeError, ValueError):
            raise ValidationError({"items": "مقادیر دریافت‌شده یا معیوب معتبر نیستند."})
        if received < 0 or rejected < 0:
            raise ValidationError(
                {"items": "مقادیر دریافت‌شده و معیوب نمی‌توانند منفی باشند."}
            )
        order_item = by_id[item_id]
        if received + rejected > order_item.quantity:
            raise ValidationError(
                {
                    "items": "جمع مقدار دریافت‌شده و معیوب «"
                    f"{order_item.product_name}» از مقدار سفارش بیشتر است."
                }
            )
        result[item_id] = {
            "received": received,
            "rejected": rejected,
            "note": str(row.get("discrepancy_note") or "")[:240],
        }
    if len(result) != len(by_id):
        raise ValidationError(
            {"items": "همهٔ ردیف‌های سفارش باید مقدار دریافت‌شده داشته باشند."}
        )
    return result


@transaction.atomic
def receive_distributor_order(*, order, user, items=None):
    locked = DistributorOrder.objects.select_for_update().select_related("cafe", "distributor").get(pk=order.pk)
    if locked.status != DistributorOrder.Status.DELIVERED:
        raise ValidationError({"status": "فقط سفارش تحویل‌شده قابل ورود به انبار است."})
    if locked.received_at is not None or locked.purchase_receipt_id:
        return locked
    order_items = list(locked.items.select_related("product__catalog_item").order_by("id"))
    received_map = _parse_receipt_items(items, order_items)
    for line in order_items:
        entry = received_map[line.pk]
        line.received_quantity = entry["received"]
        line.rejected_quantity = entry["rejected"]
        line.discrepancy_note = entry["note"]
        line.save(
            update_fields=["received_quantity", "rejected_quantity", "discrepancy_note"]
        )
    accepted_lines = [line for line in order_items if received_map[line.pk]["received"] > 0]
    catalog_ids = {line.product.catalog_item_id for line in accepted_lines}
    ingredients = {
        row.catalog_item_id: row
        for row in Ingredient.objects.filter(cafe=locked.cafe, catalog_item_id__in=catalog_ids, is_active=True)
    }
    missing = [line.product_name for line in accepted_lines if line.product.catalog_item_id not in ingredients]
    if missing:
        raise ValidationError({"mapping": "ابتدا مواد اولیه متناظر را به کاتالوگ مشترک وصل کنید: " + "، ".join(missing)})
    grouped = {}
    for line in accepted_lines:
        entry = received_map[line.pk]
        ingredient = ingredients[line.product.catalog_item_id]
        try:
            quantity = convert_quantity(
                entry["received"] * line.product.base_quantity,
                line.product.catalog_item.base_unit,
                ingredient.unit,
            )
            rejected_quantity = convert_quantity(
                entry["rejected"] * line.product.base_quantity,
                line.product.catalog_item.base_unit,
                ingredient.unit,
            )
        except ValidationError:
            raise ValidationError({"unit": f"واحد کاتالوگ «{line.product_name}» با واحد ماده اولیه کافه هم‌بعد نیست."})
        line_total = (line.unit_price * entry["received"]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        current = grouped.setdefault(ingredient.pk, {
            "ingredient": ingredient.pk,
            "quantity": Decimal("0"),
            "rejected_quantity": Decimal("0"),
            "line_total": Decimal("0.00"),
            "notes": [],
        })
        current["quantity"] += quantity
        current["rejected_quantity"] += rejected_quantity
        current["line_total"] += line_total
        if entry["note"]:
            current["notes"].append(entry["note"])
    # Stock was fully deducted at shipment; every unit the cafe did not receive
    # (rejected or simply missing/short) goes back into the distributor stock.
    undelivered_lines = [
        line
        for line in order_items
        if line.quantity - received_map[line.pk]["received"] > 0
    ]
    for line in sorted(undelivered_lines, key=lambda row: row.product_id):
        entry = received_map[line.pk]
        shortage = line.quantity - entry["received"] - entry["rejected"]
        undelivered = entry["rejected"] + shortage
        product = DistributorProduct.objects.select_for_update().get(
            pk=line.product_id
        )
        product.stock_quantity += undelivered
        product.save(update_fields=["stock_quantity", "updated_at"])
        if entry["rejected"] > 0 and shortage > 0:
            note = "بازگشت مقدار معیوب و کسری سفارش هنگام تحویل"
        elif shortage > 0:
            note = "بازگشت کسری سفارش هنگام تحویل"
        else:
            note = "بازگشت مقدار معیوب/ردشده هنگام تحویل سفارش"
        DistributorInventoryMovement.objects.create(
            product=product,
            movement_type=DistributorInventoryMovement.Type.RETURN,
            stock_delta=undelivered,
            stock_after=product.stock_quantity,
            reserved_after=product.reserved_quantity,
            reference=locked.order_number,
            note=note,
            created_by=user,
        )
    receipt = None
    has_discrepancy = any(
        (line.quantity - entry["received"] - entry["rejected"]) > 0
        or entry["rejected"] > 0
        for line in order_items
        for entry in (received_map[line.pk],)
    )
    if grouped:
        supplier = Supplier.objects.filter(
            cafe=locked.cafe, name=locked.distributor.name
        ).first()
        if supplier is None:
            supplier = Supplier.objects.create(
                cafe=locked.cafe,
                name=locked.distributor.name,
                phone=locked.distributor.phone,
                is_active=True,
            )
        elif not supplier.is_active:
            supplier.is_active = True
            if not supplier.phone and locked.distributor.phone:
                supplier.phone = locked.distributor.phone
            supplier.save(update_fields=["is_active", "phone", "updated_at"])
        receipt_lines = [
            {
                "ingredient": row["ingredient"],
                "quantity": row["quantity"],
                "rejected_quantity": row["rejected_quantity"],
                "discrepancy_note": "؛ ".join(row["notes"])[:240],
                "line_total": row["line_total"].quantize(Decimal("0.01")),
            }
            for row in grouped.values()
        ]
        receipt = create_purchase_receipt(
            cafe=locked.cafe, supplier_id=supplier.pk, lines=receipt_lines,
            notes=f"ورود از سفارش پخش {locked.order_number}", user=user,
        )
        locked.purchase_receipt = receipt
    locked.received_at = timezone.now()
    locked.received_by = user
    locked.save(update_fields=["purchase_receipt", "received_at", "received_by", "updated_at"])
    if receipt is not None:
        note = f"دریافت کالا و ثبت رسید انبار {receipt.receipt_number}"
    else:
        note = "دریافت کالا بدون مقدار سالم (ثبت مغایرت کامل)"
    if has_discrepancy:
        note += " همراه با مغایرت تعداد/کیفیت"
    DistributorOrderEvent.objects.create(
        order=locked, from_status=locked.status, to_status=locked.status,
        actor=user, note=note[:240],
    )
    return locked


@transaction.atomic
def create_distributor_return(*, order, user, items, reason=""):
    locked = DistributorOrder.objects.select_for_update().select_related("cafe", "distributor").get(pk=order.pk)
    if locked.status != DistributorOrder.Status.DELIVERED or locked.received_at is None:
        raise ValidationError({"status": "مرجوعی فقط برای سفارش دریافت‌شده ممکن است."})
    order_items = {
        item.pk: item
        for item in locked.items.select_related("product__catalog_item").order_by("id")
    }
    if not items:
        raise ValidationError({"items": "حداقل یک ردیف برای مرجوعی لازم است."})
    parsed = []
    seen = set()
    for row in items:
        try:
            item_id = int(row["order_item_id"])
            quantity = Decimal(str(row["quantity"]))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            raise ValidationError({"items": "هر ردیف باید شناسه ردیف سفارش و مقدار معتبر داشته باشد."})
        if item_id in seen or item_id not in order_items:
            raise ValidationError({"items": "ردیف سفارش نامعتبر یا تکراری است."})
        if quantity <= 0:
            raise ValidationError({"items": "مقدار مرجوعی باید بیشتر از صفر باشد."})
        seen.add(item_id)
        parsed.append((order_items[item_id], quantity))
    requested = {}
    for item_id, quantity in DistributorReturnItem.objects.filter(
        return_request__order=locked,
        return_request__status__in=[
            DistributorReturn.Status.PENDING,
            DistributorReturn.Status.APPROVED,
        ],
        order_item_id__in=seen,
    ).values_list("order_item_id", "quantity"):
        requested[item_id] = requested.get(item_id, Decimal("0")) + quantity
    for order_item, quantity in parsed:
        already = requested.get(order_item.pk, Decimal("0"))
        received = (
            order_item.received_quantity
            if order_item.received_quantity is not None
            else order_item.quantity
        )
        if quantity > received - already:
            raise ValidationError(
                {
                    "items": "مقدار مرجوعی «"
                    f"{order_item.product_name}» از مقدار قابل مرجوع بیشتر است."
                }
            )
    return_request = DistributorReturn.objects.create(
        order=locked, cafe=locked.cafe, distributor=locked.distributor,
        requested_by=user, reason=reason or "",
    )
    DistributorReturnItem.objects.bulk_create([
        DistributorReturnItem(
            return_request=return_request,
            order_item=order_item,
            quantity=quantity,
            unit_price=order_item.unit_price,
            line_total=(order_item.unit_price * quantity).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
        )
        for order_item, quantity in parsed
    ])
    DistributorOrderEvent.objects.create(
        order=locked, from_status=locked.status, to_status=locked.status,
        actor=user, note=f"ثبت درخواست مرجوعی #{return_request.pk}",
    )
    return return_request


@transaction.atomic
def review_distributor_return(*, return_request, user, action, note=""):
    locked = DistributorReturn.objects.select_for_update().select_related(
        "order", "cafe", "distributor"
    ).get(pk=return_request.pk)
    if locked.status != DistributorReturn.Status.PENDING:
        raise ValidationError({"status": "این درخواست مرجوعی قبلاً بررسی شده است."})
    if action not in {
        DistributorReturn.Status.APPROVED,
        DistributorReturn.Status.REJECTED,
    }:
        raise ValidationError({"action": "تصمیم باید approved یا rejected باشد."})
    order = DistributorOrder.objects.select_for_update().select_related(
        "cafe", "distributor"
    ).get(pk=locked.order_id)
    now = timezone.now()
    if action == DistributorReturn.Status.REJECTED:
        locked.status = DistributorReturn.Status.REJECTED
        locked.reviewed_by = user
        locked.reviewed_at = now
        locked.review_note = note or ""
        locked.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
        DistributorOrderEvent.objects.create(
            order=order, from_status=order.status, to_status=order.status,
            actor=user, note=f"رد درخواست مرجوعی #{locked.pk}",
        )
        return locked
    if order.status != DistributorOrder.Status.DELIVERED or order.received_at is None:
        raise ValidationError({"status": "سفارش در وضعیت قابل مرجوع نیست."})
    receipt = (
        PurchaseReceipt.objects.select_for_update().filter(pk=order.purchase_receipt_id).first()
        if order.purchase_receipt_id
        else None
    )
    if receipt is None or receipt.status != PurchaseReceipt.Status.ACTIVE:
        raise ValidationError({"status": "رسید خرید فعال برای این سفارش وجود ندارد."})
    return_items = list(
        locked.items.select_related("order_item__product__catalog_item").order_by("id")
    )
    catalog_ids = {
        row.order_item.product.catalog_item_id for row in return_items
    }
    ingredients = {
        row.catalog_item_id: row
        for row in Ingredient.objects.select_for_update()
        .filter(cafe=order.cafe, catalog_item_id__in=catalog_ids, is_active=True)
        .order_by("id")
    }
    missing = [
        row.order_item.product_name
        for row in return_items
        if row.order_item.product.catalog_item_id not in ingredients
    ]
    if missing:
        raise ValidationError(
            {"mapping": "ماده اولیه متناظر برای مرجوعی پیدا نشد: " + "، ".join(missing)}
        )
    receipt_items = {
        item.ingredient_id: item
        for item in PurchaseReceiptItem.objects.select_for_update()
        .filter(receipt=receipt)
        .order_by("id")
    }
    ingredient_quantities = {}
    total_returned_amount = Decimal("0.00")
    for return_item in return_items:
        order_item = return_item.order_item
        product = DistributorProduct.objects.select_for_update().get(
            pk=order_item.product_id
        )
        ingredient = ingredients[product.catalog_item_id]
        try:
            ingredient_quantity = convert_quantity(
                return_item.quantity * product.base_quantity,
                product.catalog_item.base_unit,
                ingredient.unit,
            )
        except ValidationError:
            raise ValidationError(
                {
                    "unit": f"واحد کاتالوگ «{order_item.product_name}» با واحد ماده اولیه کافه هم‌بعد نیست."
                }
            )
        receipt_item = receipt_items.get(ingredient.pk)
        if receipt_item is None or receipt_item.quantity < ingredient_quantity:
            raise ValidationError(
                {
                    "quantity": "مقدار مرجوعی «"
                    f"{order_item.product_name}» از مقدار موجود در رسید خرید بیشتر است."
                }
            )
        if not _allow_negative_stock(order.cafe):
            projected_stock = ingredient.current_stock - (
                ingredient_quantities.get(ingredient.pk, Decimal("0"))
                + ingredient_quantity
            )
            if projected_stock < 0:
                raise ValidationError(
                    {
                        "quantity": "موجودی «"
                        f"{ingredient.name}» کافی نیست و سیاست منع موجودی منفی فعال است."
                    }
                )
        receipt_item.quantity -= ingredient_quantity
        if receipt_item.quantity == 0:
            # The final return takes whatever amount is left on the aggregated
            # receipt line so the receipt and the finance posting reconcile to
            # zero even when per-return rounding differs by a cent.
            amount_reduction = receipt_item.line_total
            receipt_item.line_total = Decimal("0.00")
            receipt_item.unit_cost = Decimal("0.0000")
            if return_item.line_total != amount_reduction:
                return_item.line_total = amount_reduction
                return_item.save(update_fields=["line_total"])
        else:
            if receipt_item.line_total < return_item.line_total:
                raise ValidationError(
                    {"amount": "مبلغ مرجوعی از مبلغ ردیف رسید خرید بیشتر است."}
                )
            amount_reduction = return_item.line_total
            receipt_item.line_total -= amount_reduction
            receipt_item.unit_cost = (
                receipt_item.line_total / receipt_item.quantity
            ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        receipt_item.save(
            update_fields=["quantity", "line_total", "unit_cost"]
        )
        total_returned_amount += amount_reduction
        ingredient_quantities[ingredient.pk] = (
            ingredient_quantities.get(ingredient.pk, Decimal("0")) + ingredient_quantity
        )
        product.stock_quantity += return_item.quantity
        product.save(update_fields=["stock_quantity", "updated_at"])
        DistributorInventoryMovement.objects.create(
            product=product,
            movement_type=DistributorInventoryMovement.Type.RETURN,
            stock_delta=return_item.quantity,
            stock_after=product.stock_quantity,
            reserved_after=product.reserved_quantity,
            reference=order.order_number,
            note=f"مرجوعی تأییدشده #{locked.pk}",
            created_by=user,
        )
    ingredients_by_pk = {row.pk: row for row in ingredients.values()}
    for ingredient_pk, quantity in ingredient_quantities.items():
        ingredient = ingredients_by_pk[ingredient_pk]
        ingredient.current_stock -= quantity
        ingredient.average_cost = _recalculate_ingredient_average_cost(ingredient)
        ingredient.save(
            update_fields=["current_stock", "average_cost", "updated_at"]
        )
        InventoryTransaction.objects.create(
            cafe=order.cafe,
            ingredient=ingredient,
            transaction_type=InventoryTransaction.TransactionType.PURCHASE_RETURN,
            quantity_delta=-quantity,
            balance_after=ingredient.current_stock,
            purchase_receipt=receipt,
            notes=f"مرجوعی سفارش {order.order_number} #{locked.pk}",
            created_by=user,
        )
    receipt.total_amount = max(
        Decimal("0.00"), receipt.total_amount - total_returned_amount
    )
    receipt.save(update_fields=["total_amount", "updated_at"])
    if total_returned_amount > 0:
        from apps.finance.services import post_purchase_return

        post_purchase_return(
            cafe=order.cafe,
            return_id=locked.pk,
            receipt=receipt,
            amount=total_returned_amount,
            user=user,
            memo=f"مرجوعی سفارش {order.order_number} / رسید {receipt.receipt_number}",
        )
    locked.status = DistributorReturn.Status.APPROVED
    locked.reviewed_by = user
    locked.reviewed_at = now
    locked.review_note = note or ""
    locked.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
    DistributorOrderEvent.objects.create(
        order=order, from_status=order.status, to_status=order.status,
        actor=user, note=f"تأیید مرجوعی #{locked.pk}",
    )
    return locked
