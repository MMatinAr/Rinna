from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import (
    Business,
    BusinessDistributor,
    BusinessProduct,
    WholesaleCart,
    WholesaleCartItem,
    WholesaleOrder,
    WholesaleOrderItem,
    WholesaleReview,
)

ORDER_TRANSITIONS = {
    WholesaleOrder.Status.PENDING: {
        WholesaleOrder.Status.ACCEPTED,
        WholesaleOrder.Status.CANCELLED,
    },
    WholesaleOrder.Status.ACCEPTED: {
        WholesaleOrder.Status.PROCESSING,
        WholesaleOrder.Status.CANCELLED,
    },
    WholesaleOrder.Status.PROCESSING: {WholesaleOrder.Status.SHIPPED},
    WholesaleOrder.Status.SHIPPED: {WholesaleOrder.Status.DELIVERED},
    WholesaleOrder.Status.DELIVERED: set(),
    WholesaleOrder.Status.CANCELLED: set(),
}


def get_or_create_cart(user) -> WholesaleCart:
    cart, _ = WholesaleCart.objects.get_or_create(buyer=user)
    return cart


def _ensure_orderable(product: BusinessProduct) -> None:
    business = product.business
    if not product.is_active or not business.is_public:
        raise ValidationError("این محصول در حال حاضر برای فروش فعال نیست.")


def _validate_quantity(product: BusinessProduct, quantity: int) -> int:
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
        raise ValidationError({"quantity": "تعداد باید عددی بزرگ‌تر از صفر باشد."})
    if quantity < product.moq:
        raise ValidationError({"quantity": f"حداقل مقدار سفارش {product.moq} است."})
    if quantity > product.stock:
        raise ValidationError({"quantity": "موجودی کافی نیست."})
    return quantity


def add_cart_item(user, product: BusinessProduct, quantity: int) -> WholesaleCart:
    _ensure_orderable(product)
    quantity = _validate_quantity(product, quantity)
    with transaction.atomic():
        cart = get_or_create_cart(user)
        item = (
            WholesaleCartItem.objects.select_for_update()
            .filter(cart=cart, product=product)
            .first()
        )
        if item is None:
            WholesaleCartItem.objects.create(
                cart=cart, product=product, quantity=quantity
            )
        else:
            next_quantity = item.quantity + quantity
            if next_quantity > product.stock:
                raise ValidationError({"quantity": "موجودی کافی نیست."})
            item.quantity = next_quantity
            item.save(update_fields=["quantity", "updated_at"])
        cart.save(update_fields=["updated_at"])
    return cart


def set_cart_item_quantity(item: WholesaleCartItem, quantity: int) -> WholesaleCart:
    product = item.product
    _ensure_orderable(product)
    quantity = _validate_quantity(product, quantity)
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item.cart


def _restore_stock(order: WholesaleOrder) -> None:
    for item in order.items.select_related("product"):
        if item.product_id is None:
            continue
        product = BusinessProduct.objects.select_for_update().get(pk=item.product_id)
        product.stock += item.quantity
        product.save(update_fields=["stock", "updated_at"])


def _reserve_stock(order: WholesaleOrder) -> None:
    for item in order.items.select_related("product"):
        if item.product_id is None:
            raise ValidationError("کالای این سفارش دیگر در دسترس نیست.")
        product = BusinessProduct.objects.select_for_update().get(pk=item.product_id)
        if not product.is_active:
            raise ValidationError(f"کالای «{item.product_name}» غیرفعال شده است.")
        if product.stock < item.quantity:
            raise ValidationError(f"موجودی «{item.product_name}» برای بازگردانی سفارش کافی نیست.")
        product.stock -= item.quantity
        product.save(update_fields=["stock", "updated_at"])


def place_order(
    user,
    business: Business,
    buyer_name: str,
    buyer_phone: str,
    city: str,
    area: str = "",
    address: str = "",
    note: str = "",
) -> WholesaleOrder:
    if not business.is_public:
        raise ValidationError("این فروشنده در حال حاضر امکان دریافت سفارش ندارد.")
    buyer_name = (buyer_name or "").strip()
    buyer_phone = (buyer_phone or "").strip()
    city = (city or "").strip()
    area = (area or "").strip()
    address = (address or "").strip()
    note = (note or "").strip()
    errors = {}
    if not buyer_name:
        errors["buyer_name"] = "نام خریدار را وارد کنید."
    if not buyer_phone:
        errors["buyer_phone"] = "شماره تماس را وارد کنید."
    if not city:
        errors["city"] = "شهر تحویل را انتخاب کنید."
    if not address:
        errors["address"] = "نشانی کامل را وارد کنید."
    if errors:
        raise ValidationError(errors)
    service_cities = business.service_cities or []
    if service_cities and city not in service_cities:
        raise ValidationError({"city": "این فروشنده به شهر انتخابی ارسال ندارد."})

    with transaction.atomic():
        cart = get_or_create_cart(user)
        cart_items = list(
            WholesaleCartItem.objects.select_for_update()
            .filter(cart=cart, product__business=business)
            .select_related("product")
        )
        if not cart_items:
            raise ValidationError("سبد خرید برای این فروشنده کالایی ندارد.")

        lines = []
        subtotal = 0
        shipping_cost = 0
        max_delivery_days = 1
        for item in cart_items:
            product = BusinessProduct.objects.select_for_update().get(
                pk=item.product_id
            )
            _ensure_orderable(product)
            if item.quantity > product.stock:
                raise ValidationError(
                    {"quantity": f"موجودی «{product.name}» کافی نیست."}
                )
            if item.quantity < product.moq:
                raise ValidationError(
                    {"quantity": f"حداقل مقدار سفارش «{product.name}» {product.moq} است."}
                )
            unit_price = product.unit_price_for(item.quantity)
            line_total = unit_price * item.quantity
            subtotal += line_total
            if product.shipping_cost > shipping_cost:
                shipping_cost = product.shipping_cost
            max_delivery_days = max(max_delivery_days, product.delivery_days or 1)
            lines.append((product, item.quantity, unit_price, line_total))

        free_shipping = any(
            product.free_shipping_from > 0
            and subtotal >= product.free_shipping_from
            for product, _, _, _ in lines
        )
        if free_shipping:
            shipping_cost = 0

        distributor_link = None
        if business.delivery_mode == Business.DeliveryMode.NETWORK:
            links = list(
                BusinessDistributor.objects.filter(
                    business=business,
                    is_active=True,
                    distributor__status="active",
                ).select_related("distributor")
            )
            matching = [link for link in links if link.distributor.city == city]
            distributor_link = matching[0] if matching else (links[0] if links else None)

        estimated_days = (
            distributor_link.estimated_days if distributor_link else max_delivery_days
        )
        order = WholesaleOrder.objects.create(
            buyer=user,
            business=business,
            buyer_name=buyer_name,
            buyer_phone=buyer_phone,
            city=city,
            area=area,
            address=address,
            note=note,
            subtotal=subtotal,
            shipping_cost=shipping_cost,
            total=subtotal + shipping_cost,
            distributor_name=distributor_link.distributor.name if distributor_link else "",
            distributor_phone=distributor_link.distributor.phone if distributor_link else "",
            estimated_delivery=timezone.now() + timedelta(days=estimated_days),
        )
        order.order_number = f"WS-{order.pk:06d}"
        order.save(update_fields=["order_number"])

        for product, quantity, unit_price, line_total in lines:
            WholesaleOrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                unit=product.unit,
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
            product.stock -= quantity
            product.save(update_fields=["stock", "updated_at"])

        WholesaleCartItem.objects.filter(pk__in=[item.pk for item in cart_items]).delete()

    return order


def cancel_buyer_order(order: WholesaleOrder) -> WholesaleOrder:
    if order.status not in (
        WholesaleOrder.Status.PENDING,
        WholesaleOrder.Status.ACCEPTED,
    ):
        raise ValidationError("این سفارش دیگر قابل لغو نیست.")
    with transaction.atomic():
        order = WholesaleOrder.objects.select_for_update().get(pk=order.pk)
        if order.status not in (
            WholesaleOrder.Status.PENDING,
            WholesaleOrder.Status.ACCEPTED,
        ):
            raise ValidationError("این سفارش دیگر قابل لغو نیست.")
        _restore_stock(order)
        order.status = WholesaleOrder.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
    return order


def transition_order(order: WholesaleOrder, new_status: str) -> WholesaleOrder:
    if new_status not in WholesaleOrder.Status.values:
        raise ValidationError({"status": "وضعیت سفارش معتبر نیست."})
    with transaction.atomic():
        order = WholesaleOrder.objects.select_for_update().get(pk=order.pk)
        allowed = ORDER_TRANSITIONS.get(order.status, set())
        if new_status not in allowed:
            raise ValidationError(
                {"status": "تغییر وضعیت سفارش از این مرحله مجاز نیست."}
            )
        if new_status == WholesaleOrder.Status.CANCELLED:
            _restore_stock(order)
        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
    return order


def admin_cancel_order(order: WholesaleOrder) -> WholesaleOrder:
    with transaction.atomic():
        order = WholesaleOrder.objects.select_for_update().get(pk=order.pk)
        if order.status == WholesaleOrder.Status.CANCELLED:
            raise ValidationError("این سفارش قبلاً لغو شده است.")
        if order.status == WholesaleOrder.Status.DELIVERED:
            raise ValidationError("سفارش تحویل‌شده قابل لغو نیست.")
        _restore_stock(order)
        order.status = WholesaleOrder.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
    return order


def admin_restore_order(order: WholesaleOrder) -> WholesaleOrder:
    with transaction.atomic():
        order = WholesaleOrder.objects.select_for_update().get(pk=order.pk)
        if order.status != WholesaleOrder.Status.CANCELLED:
            raise ValidationError("فقط سفارش لغوشده را می‌توان به انتظار تأیید برگرداند.")
        _reserve_stock(order)
        order.status = WholesaleOrder.Status.PENDING
        order.save(update_fields=["status", "updated_at"])
    return order


def create_review(order: WholesaleOrder, buyer, rating, comment: str) -> WholesaleReview:
    if order.buyer_id != buyer.id:
        raise ValidationError("فقط خریدار این سفارش می‌تواند نظر ثبت کند.")
    if order.status == WholesaleOrder.Status.CANCELLED:
        raise ValidationError("برای سفارش لغوشده امکان ثبت نظر وجود ندارد.")
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        rating = 0
    if rating < 1 or rating > 5:
        raise ValidationError({"rating": "امتیاز باید بین ۱ تا ۵ باشد."})
    comment = (comment or "").strip()
    if not comment:
        raise ValidationError({"comment": "متن نظر را بنویسید."})
    if WholesaleReview.objects.filter(order=order).exists():
        raise ValidationError("برای این سفارش قبلاً نظر ثبت شده است.")
    return WholesaleReview.objects.create(
        order=order,
        business=order.business,
        buyer=buyer,
        rating=rating,
        comment=comment[:1000],
    )


def attach_distributor(
    business: Business, distributor, estimated_days: int = 2
) -> BusinessDistributor:
    if distributor.status != "active":
        raise ValidationError({"distributor": "این شرکت پخش فعال نیست."})
    try:
        estimated_days = int(estimated_days)
    except (TypeError, ValueError):
        estimated_days = 2
    if estimated_days < 1:
        estimated_days = 1
    link, _ = BusinessDistributor.objects.get_or_create(
        business=business,
        distributor=distributor,
        defaults={"estimated_days": estimated_days, "is_active": True},
    )
    if not link.is_active or link.estimated_days != estimated_days:
        link.is_active = True
        link.estimated_days = estimated_days
        link.save(update_fields=["is_active", "estimated_days"])
    return link
