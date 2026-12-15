import io
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import qrcode
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from django.utils.text import slugify

from .models import (
    Addon,
    Cafe,
    CafeCart,
    CafeCartItem,
    CafeCartItemAddon,
    CafeEmployee,
    CafeInvoice,
    DigitalMenuSettings,
    CafeOrder,
    CafeOrderItem,
    CafeOrderItemAddon,
    CafePartnershipRequest,
    CafeProduct,
    CafeProductAddon,
    CafeTable,
    ProductCategory,
)


def unique_cafe_slug(name: str) -> str:
    base = slugify(name, allow_unicode=True)[:180] or "cafe"
    slug = base
    counter = 2
    while Cafe.objects.filter(slug=slug).exists():
        suffix = f"-{counter}"
        slug = f"{base[: 180 - len(suffix)]}{suffix}"
        counter += 1
    return slug


def _lock_pending_request(partnership_request: CafePartnershipRequest):
    locked = CafePartnershipRequest.objects.select_for_update().get(
        pk=partnership_request.pk
    )
    if locked.status != CafePartnershipRequest.Status.PENDING:
        raise ValidationError("این درخواست قبلاً بررسی شده است.")
    return locked


@transaction.atomic
def approve_partnership_request(
    partnership_request: CafePartnershipRequest,
    *,
    username: str,
    reviewer,
    reason: str = "",
) -> Cafe:
    """Create the cafe for an approved request and give its first manager access."""
    partnership_request = _lock_pending_request(partnership_request)

    manager = get_user_model().objects.filter(username__iexact=username.strip()).first()
    if manager is None:
        raise ValidationError({"username": "کاربری با این نام کاربری یافت نشد."})

    cafe = Cafe.objects.create(
        name=partnership_request.cafe_name,
        slug=unique_cafe_slug(partnership_request.cafe_name),
        city=partnership_request.city,
        mobile_phone=partnership_request.phone,
        status=Cafe.Status.ACTIVE,
    )
    CafeEmployee.objects.create(
        cafe=cafe, user=manager, role=CafeEmployee.Role.MANAGER
    )

    partnership_request.status = CafePartnershipRequest.Status.APPROVED
    partnership_request.cafe = cafe
    partnership_request.reviewed_by = reviewer
    partnership_request.reviewed_at = timezone.now()
    partnership_request.decision_reason = reason
    partnership_request.save(
        update_fields=[
            "status",
            "cafe",
            "reviewed_by",
            "reviewed_at",
            "decision_reason",
            "updated_at",
        ]
    )
    return cafe


@transaction.atomic
def reject_partnership_request(
    partnership_request: CafePartnershipRequest,
    *,
    reviewer,
    reason: str = "",
) -> CafePartnershipRequest:
    partnership_request = _lock_pending_request(partnership_request)

    partnership_request.status = CafePartnershipRequest.Status.REJECTED
    partnership_request.reviewed_by = reviewer
    partnership_request.reviewed_at = timezone.now()
    partnership_request.decision_reason = reason
    partnership_request.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "decision_reason",
            "updated_at",
        ]
    )
    return partnership_request


def ensure_not_last_manager(membership: CafeEmployee) -> None:
    """A cafe must keep at least one active manager."""
    if membership.role != CafeEmployee.Role.MANAGER or not membership.is_active:
        return
    other_managers = CafeEmployee.objects.filter(
        cafe=membership.cafe,
        role=CafeEmployee.Role.MANAGER,
        is_active=True,
    ).exclude(pk=membership.pk)
    if not other_managers.exists():
        raise ValidationError("کافه باید حداقل یک مدیر فعال داشته باشد.")


def deactivate_table(table: CafeTable) -> CafeTable:
    """Keep the row so carts and orders that reference the table stay intact."""
    if table.is_active:
        table.is_active = False
        table.save(update_fields=["is_active", "updated_at"])
    return table


def ensure_category_has_no_products(category: ProductCategory) -> None:
    if category.products.exists():
        raise ValidationError(
            "این دسته‌بندی محصول دارد؛ ابتدا محصول‌های آن را جابه‌جا یا بایگانی کنید."
        )


def archive_product(product: CafeProduct) -> CafeProduct:
    """Keep the row so carts and orders that reference it stay intact."""
    if product.status != CafeProduct.Status.ARCHIVED:
        product.status = CafeProduct.Status.ARCHIVED
        product.save(update_fields=["status", "updated_at"])
    return product


def deactivate_addon(addon: Addon) -> Addon:
    """Keep the row so products, carts and orders that reference it stay intact."""
    if addon.status != Addon.Status.INACTIVE:
        addon.status = Addon.Status.INACTIVE
        addon.save(update_fields=["status", "updated_at"])
    return addon


def public_menu(cafe: Cafe) -> dict:
    """The menu a customer sees: active categories with their sellable products."""
    categories = list(
        ProductCategory.objects.filter(cafe=cafe, is_active=True).order_by(
            "sort_order", "id"
        )
    )
    products = (
        CafeProduct.objects.filter(
            cafe=cafe,
            status__in=[CafeProduct.Status.PUBLISHED, CafeProduct.Status.UNAVAILABLE],
        )
        .filter(Q(category__isnull=True) | Q(category__is_active=True))
        .prefetch_related(
            Prefetch(
                "addon_links",
                queryset=CafeProductAddon.objects.filter(
                    addon__status=Addon.Status.ACTIVE
                ).select_related("addon"),
                to_attr="menu_addons",
            )
        )
        .order_by("id")
    )

    grouped = {category.id: [] for category in categories}
    uncategorized = []
    for product in products:
        bucket = grouped.get(product.category_id)
        if bucket is None:
            uncategorized.append(product)
        else:
            bucket.append(product)

    menu_categories = []
    for category in categories:
        if grouped[category.id]:
            category.menu_products = grouped[category.id]
            menu_categories.append(category)

    menu_settings = DigitalMenuSettings.objects.filter(cafe=cafe).first()
    if menu_settings is None:
        # Keep the legacy public menu readable until a manager opens and saves
        # the new settings screen for the first time.
        menu_settings = DigitalMenuSettings(cafe=cafe, is_published=True)

    return {
        "cafe": cafe,
        "settings": menu_settings,
        "categories": menu_categories,
        "uncategorized_products": uncategorized,
    }


def table_qr_url(table: CafeTable) -> str:
    """The front end address that one table's QR code opens."""
    return f"{settings.FRONTEND_BASE_URL}/menu/{table.cafe.slug}?tableToken={table.qr_token}"


def build_table_qr_png(table: CafeTable) -> bytes:
    """The QR code image of one table as PNG bytes using the cafe's QR color."""
    menu_settings = DigitalMenuSettings.objects.filter(cafe=table.cafe).first()
    fill_color = "black"
    if menu_settings is not None:
        if menu_settings.qr_color_mode == DigitalMenuSettings.QrColorMode.CUSTOM:
            fill_color = menu_settings.qr_custom_color or "black"
        elif menu_settings.qr_color_mode == DigitalMenuSettings.QrColorMode.BRAND:
            fill_color = table.cafe.brand_color or "black"
    if isinstance(fill_color, str) and fill_color.startswith("#") and len(fill_color) == 7:
        try:
            channels = [int(fill_color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
            linear = [
                channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
                for channel in channels
            ]
            luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
            if luminance > 0.48:
                fill_color = "black"
        except ValueError:
            fill_color = "black"
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(table_qr_url(table))
    qr.make(fit=True)
    image = qr.make_image(fill_color=fill_color, back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@transaction.atomic
def rotate_table_qr_token(table: CafeTable) -> CafeTable:
    """Give the table a fresh token; the QR already printed stops working."""
    locked = CafeTable.objects.select_for_update().get(pk=table.pk)
    locked.qr_token = uuid4()
    locked.save(update_fields=["qr_token", "updated_at"])
    return locked


def table_by_qr_token(qr_token) -> CafeTable:
    """Find the table a scanned QR code belongs to."""
    table = (
        CafeTable.objects.select_related("cafe")
        .filter(qr_token=qr_token, is_active=True)
        .first()
    )
    if table is None:
        raise ValidationError("این QR به هیچ میز فعالی مربوط نیست.")
    if table.cafe.status != Cafe.Status.ACTIVE:
        raise ValidationError("این کافه فعال نیست.")
    return table


CART_MAX_QUANTITY = 99


@transaction.atomic
def open_cart(table: CafeTable) -> CafeCart:
    """A guest cart of one table; the response carries its session token."""
    table = CafeTable.objects.select_for_update().select_related("cafe").get(pk=table.pk)
    now = timezone.now()
    cutoff = now - timedelta(hours=settings.CAFE_CART_EXPIRY_HOURS)
    CafeCart.objects.filter(
        table=table,
        status=CafeCart.Status.ACTIVE,
        updated_at__lte=cutoff,
    ).update(status=CafeCart.Status.ABANDONED, updated_at=now)
    active_count = CafeCart.objects.filter(
        table=table, status=CafeCart.Status.ACTIVE
    ).count()
    if active_count >= settings.CAFE_TABLE_MAX_ACTIVE_CARTS:
        raise ValidationError(
            "تعداد سبدهای فعال این میز به سقف مجاز رسیده است. لطفاً کمی بعد دوباره تلاش کنید."
        )
    return CafeCart.objects.create(cafe=table.cafe, table=table)


def _cart_expiry_cutoff():
    return timezone.now() - timedelta(hours=settings.CAFE_CART_EXPIRY_HOURS)


def _ensure_cart_not_expired(cart: CafeCart) -> None:
    if cart.updated_at <= _cart_expiry_cutoff():
        cart.status = CafeCart.Status.ABANDONED
        cart.save(update_fields=["status", "updated_at"])
        raise ValidationError(
            "مهلت این سبد خرید به پایان رسیده است. صفحه را دوباره باز کنید."
        )


def abandon_expired_cafe_carts() -> int:
    """Mark all active guest carts past the inactivity window as abandoned."""
    now = timezone.now()
    cutoff = now - timedelta(hours=settings.CAFE_CART_EXPIRY_HOURS)
    return CafeCart.objects.filter(
        status=CafeCart.Status.ACTIVE,
        updated_at__lte=cutoff,
    ).update(status=CafeCart.Status.ABANDONED, updated_at=now)


def cart_for_session(*, table: CafeTable, session_token) -> CafeCart:
    """The live cart this phone opened on this table."""
    cart = (
        CafeCart.objects.filter(
            session_token=session_token,
            table=table,
            cafe=table.cafe,
            status=CafeCart.Status.ACTIVE,
        )
        .select_related("table")
        .first()
    )
    if cart is None:
        raise ValidationError("سبد خرید شما پیدا نشد. صفحه را دوباره باز کنید.")
    _ensure_cart_not_expired(cart)
    return cart


def _menu_product(cafe: Cafe, product_id: int) -> CafeProduct:
    product = CafeProduct.objects.filter(pk=product_id, cafe=cafe).first()
    if product is None:
        raise ValidationError({"cafe_product": "این محصول در منوی این کافه نیست."})
    if product.status != CafeProduct.Status.PUBLISHED:
        raise ValidationError({"cafe_product": "این محصول فعلاً قابل سفارش نیست."})
    return product


def _chosen_addons(product: CafeProduct, addon_ids) -> list[Addon]:
    ids = set(addon_ids or [])
    if not ids:
        return []
    links = product.addon_links.select_related("addon").filter(addon_id__in=ids)
    allowed = {
        link.addon_id: link.addon
        for link in links
        if link.addon.status == Addon.Status.ACTIVE
    }
    if set(allowed) != ids:
        raise ValidationError(
            {"addon_ids": "افزودنی انتخاب‌شده برای این محصول مجاز نیست."}
        )
    return [allowed[addon_id] for addon_id in sorted(allowed)]


def _unit_price(product: CafeProduct, addons) -> Decimal:
    return product.price + sum(
        (addon.price for addon in addons), Decimal("0.00")
    )


def _ensure_item_quantity(quantity: int) -> None:
    if quantity < 1:
        raise ValidationError({"quantity": "تعداد باید حداقل ۱ باشد."})
    if quantity > CART_MAX_QUANTITY:
        raise ValidationError(
            {"quantity": f"حداکثر تعداد هر قلم {CART_MAX_QUANTITY} است."}
        )


def _same_addons(item: CafeCartItem, addons) -> bool:
    return {link.addon_id for link in item.addons.all()} == {
        addon.pk for addon in addons
    }


@transaction.atomic
def add_cart_item(*, cart: CafeCart, product_id: int, quantity: int, addon_ids=()):
    """Add a product to the guest cart; the same line and addons merge."""
    cart = _active_cart(cart)
    _ensure_item_quantity(quantity)
    product = _menu_product(cart.cafe, product_id)
    addons = _chosen_addons(product, addon_ids)

    for item in cart.items.filter(cafe_product=product).prefetch_related("addons"):
        if _same_addons(item, addons):
            new_quantity = item.quantity + quantity
            _ensure_item_quantity(new_quantity)
            item.quantity = new_quantity
            item.save(update_fields=["quantity", "updated_at"])
            cart.save(update_fields=["updated_at"])
            return item

    item = CafeCartItem.objects.create(
        cart=cart,
        cafe_product=product,
        quantity=quantity,
        unit_price=_unit_price(product, addons),
    )
    CafeCartItemAddon.objects.bulk_create(
        [
            CafeCartItemAddon(cart_item=item, addon=addon, price=addon.price)
            for addon in addons
        ]
    )
    cart.save(update_fields=["updated_at"])
    return item


def _active_cart(cart: CafeCart) -> CafeCart:
    cart = CafeCart.objects.select_for_update().get(pk=cart.pk)
    if cart.status != CafeCart.Status.ACTIVE:
        raise ValidationError("این سبد خرید دیگر فعال نیست.")
    _ensure_cart_not_expired(cart)
    return cart


@transaction.atomic
def set_cart_item_quantity(*, cart: CafeCart, item_id: int, quantity: int):
    cart = _active_cart(cart)
    _ensure_item_quantity(quantity)
    item = cart.items.filter(pk=item_id).first()
    if item is None:
        raise ValidationError("این قلم در سبد خرید شما نیست.")
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    cart.save(update_fields=["updated_at"])
    return item


@transaction.atomic
def remove_cart_item(*, cart: CafeCart, item_id: int) -> None:
    cart = _active_cart(cart)
    deleted, _ = cart.items.filter(pk=item_id).delete()
    if not deleted:
        raise ValidationError("این قلم در سبد خرید شما نیست.")
    cart.save(update_fields=["updated_at"])


@transaction.atomic
def place_cafe_order(*, cart: CafeCart, notes: str = "") -> CafeOrder:
    """Turn a guest cart into an unpaid order of the same table."""
    cart = _active_cart(cart)
    if cart.cafe.status != Cafe.Status.ACTIVE:
        raise ValidationError("این کافه فعال نیست.")
    if not cart.table.is_active:
        raise ValidationError("این میز غیرفعال است.")

    items = list(
        cart.items.select_related("cafe_product").prefetch_related("addons__addon")
    )
    if not items:
        raise ValidationError("سبد خرید خالی است.")

    lines = []
    subtotal = Decimal("0.00")
    for item in items:
        product = item.cafe_product
        if product.status != CafeProduct.Status.PUBLISHED:
            raise ValidationError(f"«{product.name}» دیگر قابل سفارش نیست.")
        addons = [link.addon for link in item.addons.all()]
        allowed = product.addon_links.filter(
            addon__status=Addon.Status.ACTIVE
        ).values_list("addon_id", flat=True)
        if any(addon.status != Addon.Status.ACTIVE for addon in addons) or not {
            addon.pk for addon in addons
        } <= set(allowed):
            raise ValidationError(
                f"افزودنی‌های «{product.name}» تغییر کرده‌اند؛ سبد را دوباره بررسی کنید."
            )
        unit_price = _unit_price(product, addons)
        total_price = unit_price * item.quantity
        subtotal += total_price
        lines.append((item, product, addons, unit_price, total_price))

    order = CafeOrder.objects.create(
        cafe=cart.cafe,
        table=cart.table,
        session_token=cart.session_token,
        order_number=f"new-{uuid4().hex}",
        subtotal=subtotal,
        total_price=subtotal,
        notes=notes,
    )
    order.order_number = f"CF-{order.pk:06d}"
    order.save(update_fields=["order_number"])

    for item, product, addons, unit_price, total_price in lines:
        order_item = CafeOrderItem.objects.create(
            order=order,
            cafe_product=product,
            product_title=product.name,
            unit_price=unit_price,
            quantity=item.quantity,
            total_price=total_price,
        )
        CafeOrderItemAddon.objects.bulk_create(
            [
                CafeOrderItemAddon(
                    order_item=order_item,
                    addon=addon,
                    addon_title=addon.name,
                    price=addon.price,
                )
                for addon in addons
            ]
        )

    cart.status = CafeCart.Status.CONVERTED
    cart.save(update_fields=["status", "updated_at"])
    return order


@transaction.atomic
def create_public_cafe_order(
    *,
    cafe: Cafe,
    items: list[dict],
    table_number: str = "",
    table_token=None,
    notes: str = "",
) -> CafeOrder:
    """Create an order from the public menu using server-owned prices and products."""
    cafe = Cafe.objects.select_for_update().get(pk=cafe.pk)
    if cafe.status != Cafe.Status.ACTIVE:
        raise ValidationError("این کافه فعال نیست.")

    menu_settings = DigitalMenuSettings.objects.filter(cafe=cafe).first()
    if menu_settings is None or not menu_settings.is_published:
        raise ValidationError("منوی این کافه منتشر نشده است.")
    if not menu_settings.ordering_enabled:
        raise ValidationError("سفارش‌گیری آنلاین این کافه فعال نیست.")

    table = None
    if menu_settings.qr_mode == DigitalMenuSettings.QrMode.PER_TABLE:
        if not table_token:
            raise ValidationError({"table_token": "برای سفارش، QR اختصاصی میز را اسکن کنید."})
        table = table_by_qr_token(table_token)
        if table.cafe_id != cafe.pk:
            raise ValidationError({"table_token": "این QR متعلق به این کافه نیست."})
    elif table_number:
        table = CafeTable.objects.filter(
            cafe=cafe, table_number=table_number.strip(), is_active=True
        ).first()
        if table is None:
            raise ValidationError({"table_number": "شماره میز معتبر یا فعال نیست."})
    elif menu_settings.require_table_number:
        raise ValidationError({"table_number": "شماره میز را وارد کنید."})

    if not items:
        raise ValidationError({"items": "سبد سفارش خالی است."})

    order_lines = []
    subtotal = Decimal("0.00")
    for line in items:
        product = _menu_product(cafe, line["cafe_product"])
        addons = _chosen_addons(product, line.get("addon_ids", []))
        quantity = line["quantity"]
        _ensure_item_quantity(quantity)
        unit_price = _unit_price(product, addons)
        line_total = unit_price * quantity
        subtotal += line_total
        order_lines.append((product, addons, quantity, unit_price, line_total))

    order = CafeOrder.objects.create(
        cafe=cafe,
        table=table,
        session_token=uuid4(),
        order_number=f"new-{uuid4().hex}",
        status=CafeOrder.Status.PENDING_APPROVAL,
        subtotal=subtotal,
        total_price=subtotal,
        notes=notes,
    )
    order.order_number = f"CF-{order.pk:06d}"
    order.save(update_fields=["order_number"])

    for product, addons, quantity, unit_price, line_total in order_lines:
        order_item = CafeOrderItem.objects.create(
            order=order,
            cafe_product=product,
            product_title=product.name,
            unit_price=unit_price,
            quantity=quantity,
            total_price=line_total,
        )
        CafeOrderItemAddon.objects.bulk_create([
            CafeOrderItemAddon(
                order_item=order_item,
                addon=addon,
                addon_title=addon.name,
                price=addon.price,
            )
            for addon in addons
        ])
    return order


def order_for_session(*, table: CafeTable, order_number: str, session_token):
    order = (
        CafeOrder.objects.filter(
            cafe=table.cafe,
            table=table,
            order_number=order_number,
            session_token=session_token,
        )
        .select_related("table")
        .prefetch_related("items__addons")
        .first()
    )
    if order is None:
        raise ValidationError("این سفارش پیدا نشد.")
    return order


CAFE_ORDER_STATUS_TRANSITIONS = {
    CafeOrder.Status.PENDING_APPROVAL: {
        CafeOrder.Status.REGISTERED,
        CafeOrder.Status.REJECTED,
    },
    CafeOrder.Status.REGISTERED: {
        CafeOrder.Status.PREPARING,
        CafeOrder.Status.CANCELLED,
    },
    CafeOrder.Status.PREPARING: {
        CafeOrder.Status.SERVED,
        CafeOrder.Status.CANCELLED,
    },
    CafeOrder.Status.SERVED: set(),
    CafeOrder.Status.CANCELLED: set(),
    CafeOrder.Status.REJECTED: set(),
}


@transaction.atomic
def advance_cafe_order_status(*, order: CafeOrder, new_status: str) -> CafeOrder:
    """The cafe moves one order forward; skipping a step is refused."""
    order = CafeOrder.objects.select_for_update().get(pk=order.pk)
    if new_status not in CAFE_ORDER_STATUS_TRANSITIONS[order.status]:
        raise ValidationError("تغییر وضعیت از وضعیت فعلی سفارش مجاز نیست.")
    order.status = new_status
    order.save(update_fields=["status", "updated_at"])
    return order


@transaction.atomic
def accept_cafe_order(*, order: CafeOrder) -> CafeInvoice:
    """Approve a guest order and create exactly one persistent POS invoice."""
    order = CafeOrder.objects.select_for_update().get(pk=order.pk)
    if order.status == CafeOrder.Status.PENDING_APPROVAL:
        order.status = CafeOrder.Status.REGISTERED
        order.save(update_fields=["status", "updated_at"])
    elif order.status not in {
        CafeOrder.Status.REGISTERED,
        CafeOrder.Status.PREPARING,
        CafeOrder.Status.SERVED,
    }:
        raise ValidationError("این سفارش قابل تأیید نیست.")

    invoice = CafeInvoice.objects.filter(order=order).first()
    if invoice is None:
        invoice = CafeInvoice.objects.create(
            cafe=order.cafe,
            order=order,
            invoice_number=f"TEMP-{uuid4().hex[:24]}",
            status=CafeInvoice.Status.PENDING_PAYMENT,
            subtotal=order.subtotal,
            total_price=order.total_price,
        )
        invoice.invoice_number = f"RIN-{invoice.pk:07d}"
        invoice.save(update_fields=["invoice_number", "updated_at"])
    return invoice


@transaction.atomic
def set_cafe_order_payment(*, order: CafeOrder, paid: bool) -> CafeOrder:
    """Cash payment is recorded by hand; the gateway comes later."""
    order = CafeOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in {
        CafeOrder.Status.PENDING_APPROVAL,
        CafeOrder.Status.CANCELLED,
        CafeOrder.Status.REJECTED,
    }:
        raise ValidationError("این سفارش هنوز تأیید نشده یا قابل پرداخت نیست.")
    order.payment_status = (
        CafeOrder.PaymentStatus.PAID if paid else CafeOrder.PaymentStatus.UNPAID
    )
    order.save(update_fields=["payment_status", "updated_at"])
    invoice = CafeInvoice.objects.select_for_update().filter(order=order).first()
    if invoice is None:
        # Backfill invoices for orders created before the approval/invoice workflow.
        invoice = accept_cafe_order(order=order)
    invoice.status = (
        CafeInvoice.Status.PAID if paid else CafeInvoice.Status.PENDING_PAYMENT
    )
    invoice.paid_at = timezone.now() if paid else None
    invoice.save(update_fields=["status", "paid_at", "updated_at"])
    return order
