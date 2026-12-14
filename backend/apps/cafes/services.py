import io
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
    CafeEmployee,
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

    return {
        "cafe": cafe,
        "categories": menu_categories,
        "uncategorized_products": uncategorized,
    }


def table_qr_url(table: CafeTable) -> str:
    """The front end address that one table's QR code opens."""
    return f"{settings.FRONTEND_BASE_URL}/cafe/{table.cafe.slug}/table/{table.qr_token}"


def build_table_qr_png(table: CafeTable) -> bytes:
    """The QR code image of one table as PNG bytes."""
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(table_qr_url(table))
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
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
