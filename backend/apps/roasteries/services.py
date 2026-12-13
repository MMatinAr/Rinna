from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count, Prefetch, Q, QuerySet
from django.db.models.functions import Round
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import Customer

from .models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryEmployee,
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

    A user may only work for one roastery, so an owner who already belongs to
    another roastery is rejected instead of silently losing that membership.
    """
    conflict = (
        RoasteryEmployee.objects.filter(user=roastery.owner)
        .exclude(roastery=roastery)
        .exists()
    )
    if conflict:
        raise ValidationError("این کاربر پیش‌تر کارمند رستری دیگری است.")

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
        rating_average=Round(Avg("products__reviews__rating"), 2),
        rating_count=Count("products__reviews", distinct=True),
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
            rating_average=Round(Avg("reviews__rating"), 2),
            rating_count=Count("reviews", distinct=True),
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
    username: str,
    reviewer,
    reason: str = "",
) -> Roastery:
    """Create the roastery for an approved request and bind its owner account."""
    partnership_request = _lock_pending_request(partnership_request)

    owner = get_user_model().objects.filter(username__iexact=username.strip()).first()
    if owner is None:
        raise ValidationError({"username": "کاربری با این نام کاربری یافت نشد."})
    if Roastery.objects.filter(owner=owner).exists():
        raise ValidationError({"username": "این کاربر پیش‌تر مالک رستری دیگری است."})
    if RoasteryEmployee.objects.filter(user=owner).exists():
        raise ValidationError({"username": "این کاربر پیش‌تر کارمند رستری دیگری است."})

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
    partnership_request.decision_reason = reason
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
    reason: str = "",
) -> RoasteryPartnershipRequest:
    partnership_request = _lock_pending_request(partnership_request)

    partnership_request.status = RoasteryPartnershipRequest.Status.REJECTED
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


def add_to_cart(
    *, user, roastery_product_variant: RoasteryProductVariant, quantity: int
) -> RoasteryCart:
    variant = roastery_product_variant
    cart, _ = RoasteryCart.objects.get_or_create(
        roastery=variant.roastery_product.roastery,
        customer=get_customer_profile(user),
        status=RoasteryCart.Status.ACTIVE,
        defaults={"created_by_user": user},
    )
    item = cart.items.filter(roastery_product_variant=variant).first()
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


def set_cart_item_quantity(*, item: RoasteryCartItem, quantity: int) -> RoasteryCartItem:
    _ensure_stock(item.roastery_product_variant, quantity)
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

    order = RoasteryPurchaseOrder.objects.create(
        roastery=cart.roastery,
        customer=cart.customer,
        created_by_user=user,
        shipping_method=method,
        shipping_method_name=method.name,
        shipping_method_type=method.method_type,
        shipping_cost=method.shipping_cost,
        subtotal=subtotal,
        total_price=subtotal + method.shipping_cost,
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
                package_size=f"{variant.quantity} {variant.get_unit_display()}",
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
    *, order: RoasteryPurchaseOrder, new_status: str
) -> RoasteryPurchaseOrder:
    """Roastery-side status change; stock goes back only when the order is cancelled."""
    order = RoasteryPurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if new_status not in ORDER_STATUS_TRANSITIONS[order.order_status]:
        raise ValidationError("تغییر وضعیت از وضعیت فعلی سفارش مجاز نیست.")
    if new_status == RoasteryPurchaseOrder.Status.CANCELLED:
        _cancel(order)
    else:
        order.order_status = new_status
        order.save(update_fields=["order_status", "updated_at"])
    return order


@transaction.atomic
def cancel_buyer_order(*, order: RoasteryPurchaseOrder) -> RoasteryPurchaseOrder:
    """The buyer may cancel only before the roastery starts preparing the order."""
    order = RoasteryPurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if order.order_status != RoasteryPurchaseOrder.Status.REGISTERED:
        raise ValidationError("فقط سفارش ثبت‌شده پیش از شروع آماده‌سازی قابل لغو است.")
    _cancel(order)
    return order


def _cancel(order: RoasteryPurchaseOrder) -> None:
    items = list(order.items.all())
    variants = _lock_variants(item.roastery_product_variant_id for item in items)
    for item in items:
        variant = variants[item.roastery_product_variant_id]
        variant.stock_quantity += item.quantity
        variant.save(update_fields=["stock_quantity", "updated_at"])
    order.order_status = RoasteryPurchaseOrder.Status.CANCELLED
    order.inventory_returned_at = timezone.now()
    order.save(
        update_fields=["order_status", "inventory_returned_at", "updated_at"]
    )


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
    for field, value in fields.items():
        setattr(review, field, value)
    review.save(update_fields=[*fields, "updated_at"])
    return review
