from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Q, QuerySet, Sum
from django.db.models.functions import Round
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import Customer

from .models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryEmployee,
    RoasteryInventoryMovement,
    RoasteryPartnershipRequest,
    RoasteryProduct,
    RoasteryProductReview,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryPurchaseOrderItem,
    RoasteryShippingMethod,
)


@transaction.atomic
def archive_product(product: RoasteryProduct) -> RoasteryProduct:
    """Keep the row so orders and carts that reference it stay intact."""
    if product.publication_status != RoasteryProduct.PublicationStatus.ARCHIVED:
        product.publication_status = RoasteryProduct.PublicationStatus.ARCHIVED
        product.save(update_fields=["publication_status", "updated_at"])
    return product


@transaction.atomic
def ensure_owner_membership(roastery: Roastery) -> RoasteryEmployee:
    """Give the roastery owner an admin membership, creating it once.

    A user may own or work for several roasteries, so an existing membership in
    another roastery is not a conflict.
    """
    membership, created = RoasteryEmployee.objects.get_or_create(
        roastery=roastery,
        user=roastery.owner,
        defaults={"role": RoasteryEmployee.Role.ADMIN},
    )
    if not created and membership.role != RoasteryEmployee.Role.ADMIN:
        membership.role = RoasteryEmployee.Role.ADMIN
        membership.save(update_fields=["role", "updated_at"])
    return membership


def buyer_visible_roasteries() -> QuerySet[Roastery]:
    """Active roasteries a buyer may browse, with product count and rating summary."""
    return Roastery.objects.filter(status=Roastery.Status.ACTIVE).annotate(
        product_count=Count(
            "products",
            filter=Q(
                products__publication_status=RoasteryProduct.PublicationStatus.PUBLISHED
            ),
            distinct=True,
        ),
        rating_average=Round(
            Avg(
                "products__reviews__rating",
                filter=Q(
                    products__reviews__status=RoasteryProductReview.Status.APPROVED
                ),
            ),
            2,
        ),
        rating_count=Count(
            "products__reviews",
            filter=Q(
                products__reviews__status=RoasteryProductReview.Status.APPROVED
            ),
            distinct=True,
        ),
    )


def buyer_visible_products() -> QuerySet[RoasteryProduct]:
    """Published products of active roasteries, with only active variants and rating summary."""
    return (
        RoasteryProduct.objects.filter(
            publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
            roastery__status=Roastery.Status.ACTIVE,
        )
        .select_related("roastery")
        .prefetch_related(
            Prefetch(
                "variants",
                queryset=RoasteryProductVariant.objects.filter(is_active=True),
                to_attr="active_variants",
            )
        )
        .annotate(
            rating_average=Round(
                Avg(
                    "reviews__rating",
                    filter=Q(
                        reviews__status=RoasteryProductReview.Status.APPROVED
                    ),
                ),
                2,
            ),
            rating_count=Count(
                "reviews",
                filter=Q(reviews__status=RoasteryProductReview.Status.APPROVED),
                distinct=True,
            ),
        )
    )


def unique_roastery_slug(name: str) -> str:
    base = slugify(name, allow_unicode=True)[:180] or "roastery"
    slug = base
    counter = 2
    while Roastery.objects.filter(slug=slug).exists():
        suffix = f"-{counter}"
        slug = f"{base[: 180 - len(suffix)]}{suffix}"
        counter += 1
    return slug


def _lock_pending_request(partnership_request: RoasteryPartnershipRequest):
    locked = RoasteryPartnershipRequest.objects.select_for_update().get(
        pk=partnership_request.pk
    )
    if locked.status != RoasteryPartnershipRequest.Status.PENDING:
        raise ValidationError("این درخواست قبلاً بررسی شده است.")
    return locked


@transaction.atomic
def approve_partnership_request(
    partnership_request: RoasteryPartnershipRequest,
    *,
    reviewer,
) -> Roastery:
    """Create the roastery for an approved request and bind its owner account.

    The owner is the signed-in applicant; requests created before sign-in was
    required fall back to the registered user whose phone matches the request.
    """
    partnership_request = _lock_pending_request(partnership_request)

    owner = partnership_request.applicant
    if owner is None:
        owner = get_user_model().objects.filter(phone=partnership_request.phone).first()
    if owner is None:
        raise ValidationError(
            {"phone": "کاربری با این شماره در سامانه ثبت‌نام نکرده است."}
        )
    if not owner.is_active:
        raise ValidationError({"applicant": "حساب کاربری متقاضی غیرفعال است."})
    roastery = Roastery.objects.create(
        owner=owner,
        name=partnership_request.roastery_name,
        slug=unique_roastery_slug(partnership_request.roastery_name),
        city=partnership_request.city,
        mobile_phone=partnership_request.phone,
        status=Roastery.Status.ACTIVE,
    )
    ensure_owner_membership(roastery)

    partnership_request.status = RoasteryPartnershipRequest.Status.APPROVED
    partnership_request.roastery = roastery
    partnership_request.reviewed_by = reviewer
    partnership_request.reviewed_at = timezone.now()
    partnership_request.decision_reason = ""
    partnership_request.save(
        update_fields=[
            "status",
            "roastery",
            "reviewed_by",
            "reviewed_at",
            "decision_reason",
            "updated_at",
        ]
    )
    return roastery


@transaction.atomic
def reject_partnership_request(
    partnership_request: RoasteryPartnershipRequest,
    *,
    reviewer,
) -> RoasteryPartnershipRequest:
    partnership_request = _lock_pending_request(partnership_request)

    partnership_request.status = RoasteryPartnershipRequest.Status.REJECTED
    partnership_request.reviewed_by = reviewer
    partnership_request.reviewed_at = timezone.now()
    partnership_request.decision_reason = ""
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


def orderable_variants() -> QuerySet[RoasteryProductVariant]:
    """Variants a buyer may put in a cart: active, published and from an active roastery."""
    return RoasteryProductVariant.objects.filter(
        is_active=True,
        roastery_product__publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
        roastery_product__roastery__status=Roastery.Status.ACTIVE,
    ).select_related("roastery_product__roastery")


def get_customer_profile(user) -> Customer:
    profile, _ = Customer.objects.get_or_create(user=user)
    return profile


def _ensure_stock(variant: RoasteryProductVariant, quantity: int) -> None:
    if quantity > variant.stock_quantity:
        raise ValidationError(
            {"quantity": "موجودی این بسته برای تعداد درخواستی کافی نیست."}
        )


@transaction.atomic
def add_to_cart(
    *, user, roastery_product_variant: RoasteryProductVariant, quantity: int, cafe=None
) -> RoasteryCart:
    variant_id = roastery_product_variant.pk
    buyer_lookup = (
        {"cafe": cafe} if cafe is not None else {"customer": get_customer_profile(user)}
    )
    cart, _ = RoasteryCart.objects.get_or_create(
        roastery_id=roastery_product_variant.roastery_product.roastery_id,
        status=RoasteryCart.Status.ACTIVE,
        defaults={"created_by_user": user},
        **buyer_lookup,
    )
    cart = RoasteryCart.objects.select_for_update().get(pk=cart.pk)
    variant = _lock_variants([variant_id])[variant_id]
    item = (
        cart.items.select_for_update()
        .filter(roastery_product_variant=variant)
        .first()
    )
    if item is None:
        _ensure_stock(variant, quantity)
        RoasteryCartItem.objects.create(
            cart=cart,
            roastery_product_variant=variant,
            quantity=quantity,
            unit_price=variant.price,
        )
    else:
        item.quantity += quantity
        _ensure_stock(variant, item.quantity)
        item.save(update_fields=["quantity", "updated_at"])
    return cart


@transaction.atomic
def set_cart_item_quantity(*, item: RoasteryCartItem, quantity: int) -> RoasteryCartItem:
    cart = RoasteryCart.objects.select_for_update().get(pk=item.cart_id)
    if cart.status != RoasteryCart.Status.ACTIVE:
        raise ValidationError("این سبد خرید دیگر فعال نیست.")
    item = RoasteryCartItem.objects.select_for_update().get(pk=item.pk)
    variant = _lock_variants([item.roastery_product_variant_id])[
        item.roastery_product_variant_id
    ]
    _ensure_stock(variant, quantity)
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item


def _lock_variants(variant_ids) -> dict[int, RoasteryProductVariant]:
    """Lock the variants in a stable order so concurrent checkouts cannot oversell."""
    return {
        variant.pk: variant
        for variant in RoasteryProductVariant.objects.select_for_update()
        .filter(pk__in=sorted(variant_ids))
        .select_related("roastery_product")
        .order_by("pk")
    }


@transaction.atomic
def place_order(
    *,
    user,
    cart: RoasteryCart,
    shipping_method: RoasteryShippingMethod,
    **delivery,
) -> RoasteryPurchaseOrder:
    """Turn an active cart into an order: re-check price and stock, then deduct it."""
    cart = RoasteryCart.objects.select_for_update().get(pk=cart.pk)
    if cart.status != RoasteryCart.Status.ACTIVE:
        raise ValidationError("این سبد خرید دیگر فعال نیست.")
    if cart.roastery.status != Roastery.Status.ACTIVE:
        raise ValidationError("این رستری در حال حاضر سفارش نمی‌پذیرد.")

    items = list(cart.items.select_related("roastery_product_variant__roastery_product"))
    if not items:
        raise ValidationError("سبد خرید خالی است.")

    method = RoasteryShippingMethod.objects.filter(
        pk=shipping_method.pk, roastery=cart.roastery, is_active=True
    ).first()
    if method is None:
        raise ValidationError({"shipping_method": "روش ارسال انتخاب‌شده معتبر نیست."})

    variants = _lock_variants(item.roastery_product_variant_id for item in items)
    lines = []
    subtotal = Decimal("0.00")
    for item in items:
        variant = variants[item.roastery_product_variant_id]
        product = variant.roastery_product
        if (
            not variant.is_active
            or product.publication_status != RoasteryProduct.PublicationStatus.PUBLISHED
            or variant.stock_quantity < item.quantity
        ):
            raise ValidationError(f"«{product.name}» دیگر با این تعداد قابل سفارش نیست.")
        total_price = variant.price * item.quantity
        subtotal += total_price
        lines.append((variant, item.quantity, total_price))

    shipping_cost = (
        Decimal("0.00")
        if method.method_type == RoasteryShippingMethod.MethodType.PICKUP
        else method.shipping_cost
    )
    order = RoasteryPurchaseOrder.objects.create(
        roastery=cart.roastery,
        customer=cart.customer,
        cafe=cart.cafe,
        created_by_user=user,
        shipping_method=method,
        shipping_method_name=method.name,
        shipping_method_type=method.method_type,
        shipping_cost=shipping_cost,
        subtotal=subtotal,
        total_price=subtotal + shipping_cost,
        payment_status=RoasteryPurchaseOrder.PaymentStatus.UNPAID,
        inventory_deducted_at=timezone.now(),
        **delivery,
    )
    order.order_number = f"RN-{order.pk:06d}"
    order.save(update_fields=["order_number"])

    RoasteryPurchaseOrderItem.objects.bulk_create(
        [
            RoasteryPurchaseOrderItem(
                order=order,
                roastery_product_variant=variant,
                product_name=variant.roastery_product.name,
                package_size=variant.package_size_display(),
                unit_price=variant.price,
                quantity=quantity,
                total_price=total_price,
            )
            for variant, quantity, total_price in lines
        ]
    )
    for variant, quantity, _ in lines:
        variant.stock_quantity -= quantity
        variant.save(update_fields=["stock_quantity", "updated_at"])
        _record_roastery_movement(
            variant=variant,
            movement_type=RoasteryInventoryMovement.Type.SALE,
            delta=-quantity,
            order=order,
            reference=order.order_number,
            note="کسر موجودی هنگام ثبت سفارش",
            user=user,
        )

    cart.status = RoasteryCart.Status.CONVERTED
    cart.save(update_fields=["status", "updated_at"])
    return order


ORDER_STATUS_TRANSITIONS = {
    RoasteryPurchaseOrder.Status.REGISTERED: {
        RoasteryPurchaseOrder.Status.PROCESSING,
        RoasteryPurchaseOrder.Status.CANCELLED,
    },
    RoasteryPurchaseOrder.Status.PROCESSING: {
        RoasteryPurchaseOrder.Status.SHIPPED,
        RoasteryPurchaseOrder.Status.CANCELLED,
    },
    RoasteryPurchaseOrder.Status.SHIPPED: {RoasteryPurchaseOrder.Status.DELIVERED},
    RoasteryPurchaseOrder.Status.DELIVERED: set(),
    RoasteryPurchaseOrder.Status.CANCELLED: set(),
}


@transaction.atomic
def advance_order_status(
    *, order: RoasteryPurchaseOrder, new_status: str, user=None
) -> RoasteryPurchaseOrder:
    """Roastery-side status change; stock goes back only when the order is cancelled."""
    order = RoasteryPurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if new_status not in ORDER_STATUS_TRANSITIONS[order.order_status]:
        raise ValidationError("تغییر وضعیت از وضعیت فعلی سفارش مجاز نیست.")
    if new_status == RoasteryPurchaseOrder.Status.CANCELLED:
        _cancel(order, user=user)
    else:
        order.order_status = new_status
        order.save(update_fields=["order_status", "updated_at"])
    return order


@transaction.atomic
def cancel_buyer_order(
    *, order: RoasteryPurchaseOrder, user=None
) -> RoasteryPurchaseOrder:
    """The buyer may cancel only before the roastery starts preparing the order."""
    order = RoasteryPurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if order.order_status != RoasteryPurchaseOrder.Status.REGISTERED:
        raise ValidationError("فقط سفارش ثبت‌شده پیش از شروع آماده‌سازی قابل لغو است.")
    _cancel(order, user=user)
    return order


def _cancel(order: RoasteryPurchaseOrder, user=None) -> None:
    items = list(order.items.all())
    variants = _lock_variants(item.roastery_product_variant_id for item in items)
    for item in items:
        variant = variants[item.roastery_product_variant_id]
        variant.stock_quantity += item.quantity
        variant.save(update_fields=["stock_quantity", "updated_at"])
        _record_roastery_movement(
            variant=variant,
            movement_type=RoasteryInventoryMovement.Type.CANCEL_RETURN,
            delta=item.quantity,
            order=order,
            reference=order.order_number,
            note="برگشت موجودی پس از لغو سفارش",
            user=user,
        )
    order.order_status = RoasteryPurchaseOrder.Status.CANCELLED
    order.inventory_returned_at = timezone.now()
    order.save(
        update_fields=["order_status", "inventory_returned_at", "updated_at"]
    )


def _record_roastery_movement(
    *,
    variant: RoasteryProductVariant,
    movement_type: str,
    delta: int,
    stock_after: int = None,
    order: RoasteryPurchaseOrder = None,
    reference: str = "",
    note: str = "",
    user=None,
) -> RoasteryInventoryMovement:
    """Append one row to the immutable stock ledger of a package variant."""
    created_by = user if getattr(user, "is_authenticated", False) else None
    return RoasteryInventoryMovement.objects.create(
        roastery_id=variant.roastery_product.roastery_id,
        variant=variant,
        movement_type=movement_type,
        quantity_delta=delta,
        stock_after=variant.stock_quantity if stock_after is None else stock_after,
        order=order,
        reference=(reference or "")[:80],
        note=(note or "")[:240],
        created_by=created_by,
    )


def record_roastery_opening_stock(
    *, variant: RoasteryProductVariant, user=None
) -> RoasteryInventoryMovement | None:
    """Record the initial stock of a newly created variant, if any."""
    if variant.stock_quantity <= 0:
        return None
    return _record_roastery_movement(
        variant=variant,
        movement_type=RoasteryInventoryMovement.Type.OPENING,
        delta=variant.stock_quantity,
        note="موجودی اولیه هنگام ثبت بسته",
        user=user,
    )


def record_roastery_variant_stock_edit(
    *, variant: RoasteryProductVariant, previous_stock: int, user=None
) -> RoasteryInventoryMovement | None:
    """Record a stock change made through the variant edit form."""
    delta = variant.stock_quantity - previous_stock
    if delta == 0:
        return None
    return _record_roastery_movement(
        variant=variant,
        movement_type=RoasteryInventoryMovement.Type.ADJUSTMENT,
        delta=delta,
        note="تغییر موجودی هنگام ویرایش بسته",
        user=user,
    )


@transaction.atomic
def adjust_roastery_variant_stock(
    *, variant: RoasteryProductVariant, delta, note: str, user
) -> RoasteryProductVariant:
    """Apply a signed stock correction with a mandatory reason."""
    if isinstance(delta, bool) or not isinstance(delta, int):
        raise ValidationError({"delta": "مقدار اصلاح موجودی باید عدد صحیح باشد."})
    reason = (note or "").strip()
    if not reason:
        raise ValidationError({"note": "علت اصلاح موجودی الزامی است."})
    if delta == 0:
        raise ValidationError({"delta": "مقدار اصلاح موجودی نمی‌تواند صفر باشد."})
    locked = (
        RoasteryProductVariant.objects.select_for_update()
        .select_related("roastery_product")
        .get(pk=variant.pk)
    )
    next_stock = locked.stock_quantity + delta
    if next_stock < 0:
        raise ValidationError({"delta": "موجودی پس از اصلاح نمی‌تواند منفی شود."})
    locked.stock_quantity = next_stock
    locked.save(update_fields=["stock_quantity", "updated_at"])
    _record_roastery_movement(
        variant=locked,
        movement_type=RoasteryInventoryMovement.Type.ADJUSTMENT,
        delta=delta,
        note=reason,
        user=user,
    )
    return locked


def parse_roastery_report_range(query_params, *, today=None) -> tuple[date, date]:
    """Parse inclusive ?from=&to= dates; defaults to the last 30 days."""
    today = today or timezone.localdate()
    raw_from = (query_params.get("from") or "").strip()
    raw_to = (query_params.get("to") or "").strip()
    errors = {}

    def parse(value, field, label):
        try:
            return date.fromisoformat(value)
        except ValueError:
            errors[field] = f"{label} باید به شکل سال-ماه-روز باشد."

    from_date = parse(raw_from, "from", "تاریخ شروع") if raw_from else None
    to_date = parse(raw_to, "to", "تاریخ پایان") if raw_to else None
    if errors:
        raise ValidationError(errors)
    if from_date is None and to_date is None:
        to_date = today
        from_date = today - timedelta(days=29)
    elif from_date is None:
        from_date = to_date - timedelta(days=29)
    elif to_date is None:
        to_date = today
    if from_date > to_date:
        raise ValidationError({"to": "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد."})
    return from_date, to_date


def build_roastery_sales_report(
    *, roastery: Roastery, from_date: date, to_date: date
) -> dict:
    """Sales in an inclusive date range, broken down by package variant."""
    orders = RoasteryPurchaseOrder.objects.filter(
        roastery=roastery,
        created_at__date__gte=from_date,
        created_at__date__lte=to_date,
    )
    active_orders = orders.exclude(order_status=RoasteryPurchaseOrder.Status.CANCELLED)
    totals = active_orders.aggregate(
        revenue=Sum("subtotal"), shipping=Sum("shipping_cost"), total=Sum("total_price")
    )
    rows = (
        RoasteryPurchaseOrderItem.objects.filter(order__in=active_orders)
        .values("roastery_product_variant_id", "product_name", "package_size")
        .annotate(
            order_count=Count("order_id", distinct=True),
            quantity=Sum("quantity"),
            revenue=Sum("total_price"),
        )
        .order_by("-revenue", "product_name", "package_size")
    )
    products = [
        {
            "variant_id": row["roastery_product_variant_id"],
            "product_name": row["product_name"],
            "package_size": row["package_size"],
            "order_count": row["order_count"],
            "quantity": row["quantity"] or 0,
            "revenue": row["revenue"] or Decimal("0.00"),
        }
        for row in rows
    ]
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "summary": {
            "order_count": active_orders.count(),
            "cancelled_count": orders.filter(
                order_status=RoasteryPurchaseOrder.Status.CANCELLED
            ).count(),
            "item_quantity": sum(item["quantity"] for item in products),
            "revenue": totals["revenue"] or Decimal("0.00"),
            "shipping": totals["shipping"] or Decimal("0.00"),
            "total": totals["total"] or Decimal("0.00"),
        },
        "products": products,
    }


ROASTERY_LOW_STOCK_THRESHOLD = 5


def build_roastery_inventory_report(
    *,
    roastery: Roastery,
    low_stock_threshold: int = ROASTERY_LOW_STOCK_THRESHOLD,
    low_stock=None,
    search: str = "",
) -> dict:
    """Current stock of every package variant with low-stock and value flags."""
    if low_stock_threshold < 0:
        raise ValidationError(
            {"threshold": "حد موجودی کم باید عدد صحیح نامنفی باشد."}
        )
    variants = (
        RoasteryProductVariant.objects.filter(roastery_product__roastery=roastery)
        .select_related("roastery_product")
        .order_by("roastery_product__name", "quantity", "id")
    )
    search = (search or "").strip()
    if search:
        variants = variants.filter(
            Q(roastery_product__name__icontains=search)
            | Q(roastery_product__product_code__icontains=search)
        )
    rows = []
    for variant in variants:
        is_low = variant.stock_quantity <= low_stock_threshold
        if low_stock is True and not is_low:
            continue
        if low_stock is False and is_low:
            continue
        rows.append(
            {
                "variant_id": variant.pk,
                "product_id": variant.roastery_product_id,
                "product_name": variant.roastery_product.name,
                "product_code": variant.roastery_product.product_code or "",
                "publication_status": variant.roastery_product.publication_status,
                "package_size": variant.package_size_display(),
                "unit": variant.unit,
                "stock_quantity": variant.stock_quantity,
                "is_low_stock": is_low,
                "is_active": variant.is_active,
                "price": variant.price,
                "stock_value": variant.price * variant.stock_quantity,
            }
        )
    return {
        "low_stock_threshold": low_stock_threshold,
        "summary": {
            "variant_count": len(rows),
            "total_units": sum(row["stock_quantity"] for row in rows),
            "low_stock_count": sum(1 for row in rows if row["is_low_stock"]),
            "stock_value": sum(
                (row["stock_value"] for row in rows), Decimal("0.00")
            ),
        },
        "variants": rows,
    }


def build_roastery_outstanding_report(*, roastery: Roastery) -> dict:
    """Non-cancelled orders that are not marked paid, grouped by buyer."""
    orders = (
        RoasteryPurchaseOrder.objects.filter(roastery=roastery)
        .exclude(order_status=RoasteryPurchaseOrder.Status.CANCELLED)
        .exclude(payment_status__iexact="paid")
        .select_related("cafe", "customer__user")
        .order_by("-created_at", "-id")
    )
    buyers = {}
    order_rows = []
    for order in orders:
        if order.cafe_id:
            buyer_type = "cafe"
            buyer_id = order.cafe_id
            buyer_name = order.cafe.name
        else:
            buyer_type = "customer"
            buyer_id = order.customer_id
            user = order.customer.user if order.customer_id else None
            buyer_name = (
                order.recipient_name
                or (user.get_full_name() if user is not None else "")
                or (user.get_username() if user is not None else "")
            )
        key = (buyer_type, buyer_id)
        bucket = buyers.setdefault(
            key,
            {
                "buyer_type": buyer_type,
                "buyer_id": buyer_id,
                "buyer_name": buyer_name,
                "order_count": 0,
                "outstanding": Decimal("0.00"),
            },
        )
        bucket["order_count"] += 1
        bucket["outstanding"] += order.total_price
        order_rows.append(
            {
                "order_number": order.order_number,
                "buyer_type": buyer_type,
                "buyer_name": buyer_name,
                "order_status": order.order_status,
                "payment_status": order.payment_status,
                "total_price": order.total_price,
                "created_at": order.created_at,
            }
        )
    buyer_rows = sorted(
        buyers.values(), key=lambda row: (-row["outstanding"], row["buyer_name"])
    )
    return {
        "summary": {
            "order_count": len(order_rows),
            "buyer_count": len(buyer_rows),
            "outstanding": sum(
                (row["outstanding"] for row in buyer_rows), Decimal("0.00")
            ),
        },
        "buyers": buyer_rows,
        "orders": order_rows,
    }


def add_review(
    *, user, product: RoasteryProduct, rating: int, comment: str = ""
) -> RoasteryProductReview:
    """Only a buyer with a delivered order of this product may rate it, and only once."""
    delivered = RoasteryPurchaseOrderItem.objects.filter(
        order__customer__user=user,
        order__order_status=RoasteryPurchaseOrder.Status.DELIVERED,
        roastery_product_variant__roastery_product=product,
    ).exists()
    if not delivered:
        raise ValidationError(
            "ثبت نظر فقط برای خریدارانی که سفارش تحویل‌شده از این محصول دارند ممکن است."
        )
    if RoasteryProductReview.objects.filter(roastery_product=product, user=user).exists():
        raise ValidationError("شما قبلاً برای این محصول نظر ثبت کرده‌اید؛ آن را ویرایش کنید.")
    return RoasteryProductReview.objects.create(
        roastery_product=product, user=user, rating=rating, comment=comment
    )


def update_review(*, review: RoasteryProductReview, **fields) -> RoasteryProductReview:
    """An edited review goes back to moderation and drops the old reply."""
    for field, value in fields.items():
        setattr(review, field, value)
    review.status = RoasteryProductReview.Status.PENDING
    review.reply = ""
    review.replied_at = None
    review.save(
        update_fields=[
            *fields,
            "status",
            "reply",
            "replied_at",
            "updated_at",
        ]
    )
    return review


@transaction.atomic
def moderate_review(
    *, review: RoasteryProductReview, status: str
) -> RoasteryProductReview:
    """Approve or reject a review from the roastery workspace."""
    if status not in (
        RoasteryProductReview.Status.APPROVED,
        RoasteryProductReview.Status.REJECTED,
    ):
        raise ValidationError({"status": "وضعیت بررسی نظر معتبر نیست."})
    review.status = status
    review.save(update_fields=["status", "updated_at"])
    return review


@transaction.atomic
def reply_to_review(
    *, review: RoasteryProductReview, reply: str
) -> RoasteryProductReview:
    """Publish the roastery's answer under an approved review."""
    if review.status != RoasteryProductReview.Status.APPROVED:
        raise ValidationError(
            {"reply": "پاسخ فقط برای نظر تأییدشده قابل ثبت است."}
        )
    reply = (reply or "").strip()
    if not reply:
        raise ValidationError({"reply": "متن پاسخ را وارد کنید."})
    review.reply = reply
    review.replied_at = timezone.now()
    review.save(update_fields=["reply", "replied_at", "updated_at"])
    return review


PAYMENT_STATUS_TRANSITIONS = {
    RoasteryPurchaseOrder.PaymentStatus.UNPAID: frozenset(
        {RoasteryPurchaseOrder.PaymentStatus.PAID}
    ),
    RoasteryPurchaseOrder.PaymentStatus.PAID: frozenset(
        {RoasteryPurchaseOrder.PaymentStatus.REFUNDED}
    ),
    RoasteryPurchaseOrder.PaymentStatus.REFUNDED: frozenset(),
}


@transaction.atomic
def update_order_payment_status(
    *, order: RoasteryPurchaseOrder, payment_status: str
) -> RoasteryPurchaseOrder:
    if payment_status not in RoasteryPurchaseOrder.PaymentStatus.values:
        raise ValidationError({"payment_status": "وضعیت پرداخت معتبر نیست."})
    order = RoasteryPurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if payment_status == order.payment_status:
        return order
    allowed = PAYMENT_STATUS_TRANSITIONS.get(order.payment_status, frozenset())
    if payment_status not in allowed:
        raise ValidationError(
            {
                "payment_status": (
                    "تغییر وضعیت پرداخت از «{}» به «{}» مجاز نیست.".format(
                        order.get_payment_status_display(),
                        RoasteryPurchaseOrder.PaymentStatus(payment_status).label,
                    )
                )
            }
        )
    if (
        payment_status == RoasteryPurchaseOrder.PaymentStatus.PAID
        and order.order_status == RoasteryPurchaseOrder.Status.CANCELLED
    ):
        raise ValidationError(
            {
                "payment_status": (
                    "سفارش لغوشده را نمی‌توان پرداخت‌شده ثبت کرد."
                )
            }
        )
    order.payment_status = payment_status
    order.save(update_fields=["payment_status", "updated_at"])
    return order
