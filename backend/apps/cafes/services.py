import hashlib
import io
import secrets
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import qrcode
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Prefetch, Q, Sum
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError as APIValidationError

from apps.accounts.serializers import normalize_email, normalize_iran_mobile
from apps.accounts.services import blacklist_user_sessions as _blacklist_user_sessions
from apps.commerce.units import convert_quantity, units_compatible
from apps.notifications.models import SmsMessage
from apps.notifications.services import queue_sms

from .models import (
    Addon,
    AddonRecipeItem,
    Cafe,
    CafeCart,
    CafeCartItem,
    CafeCartItemAddon,
    CafeEmployee,
    CafeEmployeeActivity,
    CafeEmployeeInvitation,
    CafeIdempotencyRecord,
    CafeInvoice,
    CafeInvoiceItem,
    CafeInvoiceItemAddon,
    CafeInvoiceItemIngredient,
    CafeInvoiceRefund,
    CafeInvoiceRefundItem,
    CafeProductCompanionGroup,
    CafeShift,
    CompanionGroup,
    CompanionGroupOption,
    DigitalMenuSettings,
    DigitalMenuPublication,
    Expense,
    ExpenseCategory,
    CafeOperationalSettings,
    CafeOrder,
    CafeOrderItem,
    CafePaymentMethod,
    CafeOrderItemAddon,
    CafePartnershipRequest,
    CafeProduct,
    CafeProductAddon,
    CafeTable,
    Ingredient,
    InventoryTransaction,
    MenuPriceProposal,
    ProductCategory,
    ProductRecipeItem,
    PurchaseReceipt,
    PurchaseReceiptItem,
    RecipeImportJob,
    RecipeImportRow,
    Supplier,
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
    reviewer,
) -> Cafe:
    """Create the cafe for an approved request and give its manager access.

    The manager is the signed-in applicant; requests created before sign-in was
    required fall back to the registered user whose phone matches the request.
    """
    partnership_request = _lock_pending_request(partnership_request)

    manager = partnership_request.applicant
    if manager is None:
        manager = (
            get_user_model().objects.filter(phone=partnership_request.phone).first()
        )
    if manager is None:
        raise ValidationError(
            {"phone": "کاربری با این شماره در سامانه ثبت‌نام نکرده است."}
        )
    if not manager.is_active:
        raise ValidationError({"applicant": "حساب کاربری متقاضی غیرفعال است."})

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
    partnership_request.decision_reason = ""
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
) -> CafePartnershipRequest:
    partnership_request = _lock_pending_request(partnership_request)

    partnership_request.status = CafePartnershipRequest.Status.REJECTED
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


INVITATION_TTL = timedelta(days=7)


def _hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_employee_invitation_link(token: str) -> str:
    return f"{settings.FRONTEND_BASE_URL}/invite/{token}"


def build_employee_invitation_sms_text(*, cafe_name, role, link):
    role_label = (
        CafeEmployee.Role(role).label
        if role in CafeEmployee.Role.values
        else role
    )
    return (
        f"کافه {cafe_name} از شما درخواست همکاری در نقش {role_label} دارد. "
        f"برای شروع همکاری از طریق لینک وارد سامانه شوید:\n{link}"
    )


def _log_employee_activity(*, membership, actor, action, details=None) -> None:
    CafeEmployeeActivity.objects.create(
        cafe=membership.cafe,
        membership=membership,
        actor=actor,
        action=action,
        details=details or {},
    )


def _issue_employee_invitation(*, membership, actor):
    now = timezone.now()
    token = secrets.token_urlsafe(32)
    CafeEmployeeInvitation.objects.filter(
        membership=membership, status=CafeEmployeeInvitation.Status.PENDING
    ).update(status=CafeEmployeeInvitation.Status.REVOKED, updated_at=now)
    invitation = CafeEmployeeInvitation.objects.create(
        cafe=membership.cafe,
        membership=membership,
        token_hash=_hash_invitation_token(token),
        expires_at=now + INVITATION_TTL,
        created_by=actor,
    )
    link = build_employee_invitation_link(token)
    if membership.user.phone:
        queue_sms(
            phone=membership.user.phone,
            body=build_employee_invitation_sms_text(
                cafe_name=membership.cafe.name, role=membership.role, link=link
            ),
            purpose=SmsMessage.Purpose.CAFE_EMPLOYEE_INVITATION,
            metadata={
                "cafe_id": membership.cafe_id,
                "membership_id": membership.pk,
                "invitation_id": invitation.pk,
            },
        )
    return invitation, token


@transaction.atomic
def add_existing_cafe_employee(*, cafe, user, role, actor):
    """Attach an existing active user to the cafe immediately (legacy username flow)."""
    if role not in CafeEmployee.Role.values:
        raise ValidationError({"role": "نقش انتخاب‌شده معتبر نیست."})
    membership, created = CafeEmployee.objects.get_or_create(
        cafe=cafe, user=user, defaults={"role": role, "is_active": True}
    )
    if not created:
        raise ValidationError({"username": "این کاربر پیش‌تر عضو این کافه است."})
    _log_employee_activity(
        membership=membership, actor=actor,
        action=CafeEmployeeActivity.Action.INVITED,
        details={"mode": "username", "role": role},
    )
    return membership


@transaction.atomic
def invite_cafe_employee_by_phone(*, cafe, actor, phone, role):
    """Create or reuse a user by mobile and issue a one-time activation token."""
    if role not in CafeEmployee.Role.values:
        raise ValidationError({"role": "نقش انتخاب‌شده معتبر نیست."})
    User = get_user_model()
    target = User.objects.filter(phone=phone).first()
    if target is None:
        if User.objects.filter(username__iexact=phone).exists():
            raise ValidationError({"phone": "نام کاربری این شماره قبلاً ثبت شده است."})
        target = User(username=phone, phone=phone, is_active=False)
        target.set_unusable_password()
        target.save()
    membership = (
        CafeEmployee.objects.select_for_update()
        .filter(cafe=cafe, user=target)
        .first()
    )
    if membership is not None and membership.is_active:
        raise ValidationError({"phone": "این کاربر پیش‌تر عضو این کافه است."})
    if membership is None:
        membership = CafeEmployee.objects.create(
            cafe=cafe, user=target, role=role, is_active=False
        )
    else:
        if CafeEmployeeInvitation.objects.filter(
            membership=membership, status=CafeEmployeeInvitation.Status.PENDING
        ).exists():
            raise ValidationError({"phone": "برای این شماره دعوت در انتظار پذیرش وجود دارد."})
        membership.role = role
        membership.is_active = False
        membership.save(update_fields=["role", "is_active", "updated_at"])
    invitation, token = _issue_employee_invitation(membership=membership, actor=actor)
    _log_employee_activity(
        membership=membership, actor=actor,
        action=CafeEmployeeActivity.Action.INVITED,
        details={"mode": "phone", "role": role, "invitation_id": invitation.pk},
    )
    return membership, invitation, token


@transaction.atomic
def resend_employee_invitation(*, membership, actor):
    membership = (
        CafeEmployee.objects.select_for_update()
        .select_related("cafe", "user")
        .get(pk=membership.pk)
    )
    if membership.is_active:
        raise ValidationError("این کارمند فعال است و به دعوت نیاز ندارد.")
    if not membership.invitations.exists():
        raise ValidationError("برای این کارمند دعوتی ثبت نشده است.")
    invitation, token = _issue_employee_invitation(membership=membership, actor=actor)
    _log_employee_activity(
        membership=membership, actor=actor,
        action=CafeEmployeeActivity.Action.INVITATION_RESENT,
        details={"invitation_id": invitation.pk},
    )
    return invitation, token


def _resolve_pending_invitation(token, *, for_update=False):
    if not token:
        raise ValidationError({"token": "توکن دعوت‌نامه لازم است."})
    queryset = CafeEmployeeInvitation.objects.select_related(
        "membership__user", "membership__cafe", "cafe"
    )
    if for_update:
        queryset = queryset.select_for_update()
    invitation = queryset.filter(
        token_hash=_hash_invitation_token(str(token).strip())
    ).first()
    if invitation is None:
        raise ValidationError({"token": "دعوت‌نامه معتبر نیست."})
    if invitation.status != CafeEmployeeInvitation.Status.PENDING:
        raise ValidationError({"token": "این دعوت‌نامه قبلاً استفاده یا لغو شده است."})
    if invitation.expires_at < timezone.now():
        invitation.status = CafeEmployeeInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        raise ValidationError(
            {"token": "این دعوت‌نامه منقضی شده است؛ از مدیر کافه ارسال مجدد بخواهید."}
        )
    return invitation


def get_cafe_employee_invitation(*, token):
    """Public invitation details shown on the self-registration page."""
    invitation = _resolve_pending_invitation(token)
    membership = invitation.membership
    user = membership.user
    return {
        "cafe": {"name": membership.cafe.name, "slug": membership.cafe.slug},
        "role": membership.role,
        "role_display": membership.get_role_display(),
        "phone": user.phone,
        "expires_at": invitation.expires_at.isoformat(),
        "mode": "login" if user.has_usable_password() else "register",
    }


@transaction.atomic
def accept_cafe_employee_invitation(*, token, username=None, email=None, password=None):
    User = get_user_model()
    invitation = _resolve_pending_invitation(token, for_update=True)
    membership = invitation.membership
    user = membership.user
    now = timezone.now()
    username = (username or "").strip()
    if not user.has_usable_password():
        if not username:
            raise ValidationError({"username": "نام کاربری را وارد کنید."})
        if (
            User.objects.filter(username__iexact=username)
            .exclude(pk=user.pk)
            .exists()
        ):
            raise ValidationError({"username": "این نام کاربری قبلا ثبت شده است."})
        normalized_email = normalize_email(email)
        if normalized_email and (
            User.objects.filter(email__iexact=normalized_email)
            .exclude(pk=user.pk)
            .exists()
        ):
            raise ValidationError({"email": "این رایانامه قبلا ثبت شده است."})
        if not password:
            raise ValidationError(
                {"password": "تعیین گذرواژه برای فعال‌سازی حساب لازم است."}
            )
        from django.contrib.auth.password_validation import validate_password

        user.username = username
        user.email = normalized_email
        try:
            validate_password(password, user)
        except ValidationError as error:
            raise ValidationError({"password": list(error.messages)})
        user.set_password(password)
        user.is_active = True
        user.save(update_fields=["username", "email", "password", "is_active"])
    else:
        if not username:
            raise ValidationError(
                {"username": "نام کاربری یا شماره موبایل را وارد کنید."}
            )
        identifier_matches = username.casefold() == user.username.casefold()
        if not identifier_matches:
            try:
                identifier_matches = normalize_iran_mobile(username) == user.phone
            except APIValidationError:
                identifier_matches = False
        if not identifier_matches:
            raise ValidationError(
                {"username": "نام کاربری یا شماره موبایل با این دعوت‌نامه هم‌خوان نیست."}
            )
        if not password or not user.check_password(password):
            raise ValidationError({"password": "گذرواژه نادرست است."})
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])
    membership.is_active = True
    membership.save(update_fields=["is_active", "updated_at"])
    invitation.status = CafeEmployeeInvitation.Status.ACCEPTED
    invitation.accepted_at = now
    invitation.save(update_fields=["status", "accepted_at", "updated_at"])
    _log_employee_activity(
        membership=membership, actor=user,
        action=CafeEmployeeActivity.Action.INVITATION_ACCEPTED,
        details={"invitation_id": invitation.pk},
    )
    return membership, user


@transaction.atomic
def update_cafe_employee(*, membership, actor, role=None, is_active=None):
    membership = (
        CafeEmployee.objects.select_for_update()
        .select_related("cafe", "user")
        .get(pk=membership.pk)
    )
    old_role = membership.role
    old_active = membership.is_active
    new_role = old_role if role is None else role
    new_active = old_active if is_active is None else bool(is_active)
    if new_role not in CafeEmployee.Role.values:
        raise ValidationError({"role": "نقش انتخاب‌شده معتبر نیست."})
    if (
        old_role == CafeEmployee.Role.MANAGER
        and old_active
        and (new_role != CafeEmployee.Role.MANAGER or not new_active)
    ):
        ensure_not_last_manager(membership)
    membership.role = new_role
    membership.is_active = new_active
    membership.save(update_fields=["role", "is_active", "updated_at"])
    if new_role != old_role:
        _log_employee_activity(
            membership=membership, actor=actor,
            action=CafeEmployeeActivity.Action.ROLE_CHANGED,
            details={"from": old_role, "to": new_role},
        )
    if old_active and not new_active:
        CafeEmployeeInvitation.objects.filter(
            membership=membership, status=CafeEmployeeInvitation.Status.PENDING
        ).update(status=CafeEmployeeInvitation.Status.REVOKED, updated_at=timezone.now())
        revoked = _blacklist_user_sessions(membership.user)
        _log_employee_activity(
            membership=membership, actor=actor,
            action=CafeEmployeeActivity.Action.DEACTIVATED,
            details={"sessions_revoked": revoked},
        )
    elif not old_active and new_active:
        _log_employee_activity(
            membership=membership, actor=actor,
            action=CafeEmployeeActivity.Action.REACTIVATED,
            details={"role": new_role},
        )
    return membership


@transaction.atomic
def deactivate_cafe_employee_membership(*, membership, actor):
    membership = (
        CafeEmployee.objects.select_for_update()
        .select_related("cafe", "user")
        .get(pk=membership.pk)
    )
    had_active = membership.is_active
    if had_active:
        ensure_not_last_manager(membership)
    revoked_invitations = CafeEmployeeInvitation.objects.filter(
        membership=membership, status=CafeEmployeeInvitation.Status.PENDING
    ).update(status=CafeEmployeeInvitation.Status.REVOKED, updated_at=timezone.now())
    if had_active:
        membership.is_active = False
        membership.save(update_fields=["is_active", "updated_at"])
    revoked_sessions = _blacklist_user_sessions(membership.user) if had_active else 0
    if had_active or revoked_invitations:
        _log_employee_activity(
            membership=membership, actor=actor,
            action=CafeEmployeeActivity.Action.REMOVED,
            details={
                "was_active": had_active,
                "sessions_revoked": revoked_sessions,
                "revoked_invitations": revoked_invitations,
            },
        )
    return membership


@transaction.atomic
def revoke_cafe_employee_sessions(*, membership, actor):
    membership = (
        CafeEmployee.objects.select_for_update()
        .select_related("cafe", "user")
        .get(pk=membership.pk)
    )
    revoked = _blacklist_user_sessions(membership.user)
    _log_employee_activity(
        membership=membership, actor=actor,
        action=CafeEmployeeActivity.Action.SESSIONS_REVOKED,
        details={"revoked": revoked},
    )
    return revoked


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


def deactivate_companion_group(group: CompanionGroup) -> CompanionGroup:
    """Deactivate a companion group instead of deleting its configuration."""
    if group.is_active:
        group.is_active = False
        group.save(update_fields=["is_active", "updated_at"])
    return group


def _validate_companion_selection(product: CafeProduct, addons) -> None:
    """Enforce each active companion group's min/max selection on chosen addons."""
    chosen_ids = {addon.pk for addon in addons}
    available_addon_ids = set(
        product.addon_links.filter(addon__status=Addon.Status.ACTIVE).values_list(
            "addon_id", flat=True
        )
    )
    groups = (
        CompanionGroup.objects.filter(
            is_active=True,
            product_links__cafe_product=product,
        )
        .prefetch_related("options")
        .distinct()
    )
    for group in groups:
        # Only options the product actively offers count, the same set the public
        # menu shows. A group with no such option is skipped instead of blocking
        # every order. Bounds larger than the available options are clamped.
        option_ids = {
            option.addon_id for option in group.options.all()
        } & available_addon_ids
        if not option_ids:
            continue
        min_select = min(group.min_select, len(option_ids))
        max_select = min(group.max_select, len(option_ids))
        selected = len(chosen_ids & option_ids)
        if selected > max_select:
            raise ValidationError(
                {
                    "addon_ids": (
                        f"از گروه «{group.name}» حداکثر {max_select} گزینه "
                        "قابل انتخاب است."
                    )
                }
            )
        if selected < min_select:
            raise ValidationError(
                {
                    "addon_ids": (
                        f"از گروه «{group.name}» حداقل {min_select} گزینه "
                        "باید انتخاب شود."
                    )
                }
            )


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
            ),
            Prefetch(
                "companion_group_links",
                queryset=CafeProductCompanionGroup.objects.filter(
                    group__is_active=True
                )
                .select_related("group")
                .prefetch_related(
                    Prefetch(
                        "group__options",
                        queryset=CompanionGroupOption.objects.filter(
                            addon__status=Addon.Status.ACTIVE
                        ).select_related("addon"),
                        to_attr="active_options",
                    )
                ),
                to_attr="menu_companion_groups",
            ),
        )
        .order_by("sort_order", "id")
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


@transaction.atomic
def publish_digital_menu(
    cafe: Cafe, *, user=None, note: str = ""
) -> DigitalMenuPublication:
    """Snapshot the current visible menu and publish it as a new version."""
    settings_obj, _ = DigitalMenuSettings.objects.get_or_create(
        cafe=cafe, defaults={"is_published": True}
    )
    settings_obj = DigitalMenuSettings.objects.select_for_update().get(
        pk=settings_obj.pk
    )

    from rest_framework.utils.encoders import JSONEncoder as DRFJSONEncoder

    import json

    from .serializers import PublicCafeMenuSerializer

    snapshot = json.loads(
        json.dumps(
            PublicCafeMenuSerializer(public_menu(cafe)).data,
            cls=DRFJSONEncoder,
        )
    )

    last = DigitalMenuPublication.objects.filter(cafe=cafe).order_by("-version").first()
    version = (last.version if last is not None else 0) + 1
    publication = DigitalMenuPublication.objects.create(
        cafe=cafe,
        version=version,
        published_by=user,
        note=note or "",
        snapshot=snapshot,
    )
    settings_obj.active_publication = publication
    settings_obj.is_published = True
    settings_obj.save(
        update_fields=["active_publication", "is_published", "updated_at"]
    )
    return publication


@transaction.atomic
def unpublish_digital_menu(cafe: Cafe) -> DigitalMenuSettings:
    """Close public access without deleting the published history."""
    settings_obj, _ = DigitalMenuSettings.objects.get_or_create(
        cafe=cafe, defaults={"is_published": True}
    )
    settings_obj = DigitalMenuSettings.objects.select_for_update().get(
        pk=settings_obj.pk
    )
    settings_obj.is_published = False
    settings_obj.save(update_fields=["is_published", "updated_at"])
    return settings_obj


def active_digital_menu_publication(cafe: Cafe) -> DigitalMenuPublication | None:
    """Return the publication that is currently public, if any."""
    settings_obj = (
        DigitalMenuSettings.objects.select_related("active_publication")
        .filter(cafe=cafe)
        .first()
    )
    if settings_obj is None or not settings_obj.is_published:
        return None
    publication = settings_obj.active_publication
    if publication is None or publication.cafe_id != cafe.pk:
        return None
    return publication


def _contract_menu_item(product: dict, category_id) -> dict:
    companions = [
        {
            "id": addon.get("id"),
            "name": addon.get("name"),
            "price": addon.get("price"),
        }
        for addon in (product.get("addons") or [])
    ]
    companion_groups = [
        {
            "id": group.get("id"),
            "name": group.get("name"),
            "minSelect": group.get("min_select"),
            "maxSelect": group.get("max_select"),
            "companions": [
                {
                    "id": addon.get("id"),
                    "name": addon.get("name"),
                    "price": addon.get("price"),
                }
                for addon in (group.get("addons") or [])
            ],
        }
        for group in (product.get("companion_groups") or [])
    ]
    return {
        "id": product.get("id"),
        "name": product.get("name"),
        "categoryId": category_id,
        "description": product.get("description") or "",
        "image": product.get("image"),
        "price": product.get("price"),
        "available": product.get("status") == CafeProduct.Status.PUBLISHED,
        "companions": companions,
        "companionGroups": companion_groups,
    }


def digital_menu_public_payload(
    cafe: Cafe,
    *,
    shape: str = "old",
    publication: DigitalMenuPublication | None = None,
) -> dict:
    """Build the public response from the active immutable publication."""
    settings_obj = (
        DigitalMenuSettings.objects.select_related("active_publication")
        .filter(cafe=cafe)
        .first()
    )
    if publication is None and settings_obj is not None and settings_obj.is_published:
        candidate = settings_obj.active_publication
        if candidate is not None and candidate.cafe_id == cafe.pk:
            publication = candidate
    if publication is None:
        from django.core.exceptions import ObjectDoesNotExist

        raise ObjectDoesNotExist("No active digital menu publication.")
    snapshot = publication.snapshot or {}
    settings_payload = snapshot.get("settings")
    if settings_payload is None:
        # Legacy snapshots created before settings were part of the snapshot.
        if settings_obj is None:
            settings_obj = DigitalMenuSettings(cafe=cafe, is_published=True)
        from .serializers import PublicDigitalMenuSettingsSerializer

        settings_payload = PublicDigitalMenuSettingsSerializer(settings_obj).data
    DigitalMenuPublication.objects.filter(pk=publication.pk).update(
        scan_count=F("scan_count") + 1
    )
    publication_meta = {
        "version": publication.version,
        "published_at": publication.published_at,
    }

    if shape == "new":
        categories = [
            {
                "id": category.get("id"),
                "name": category.get("name"),
                "description": category.get("description") or "",
                "sortOrder": category.get("sort_order"),
            }
            for category in (snapshot.get("categories") or [])
        ]
        items = []
        for category in snapshot.get("categories") or []:
            category_id = category.get("id")
            for product in category.get("products") or []:
                items.append(_contract_menu_item(product, category_id))
        for product in snapshot.get("uncategorized_products") or []:
            items.append(_contract_menu_item(product, None))
        return {
            "cafe": snapshot.get("cafe") or {},
            "publication": publication_meta,
            "settings": settings_payload,
            "categories": categories,
            "items": items,
        }

    payload = dict(snapshot)
    payload["settings"] = settings_payload
    payload["publication"] = publication_meta
    return payload


def table_qr_url(table: CafeTable) -> str:
    """The front end address that one table's QR code opens."""
    return f"{settings.FRONTEND_BASE_URL}/menu/{table.cafe.slug}?tableToken={table.qr_token}"


QR_CUSTOM_COLOR_MAX_LUMINANCE = 0.48
QR_MIN_CONTRAST_RATIO = 3.0


def hex_color_luminance(color: str) -> float:
    """Relative luminance of a #RRGGBB color (same threshold as the frontend)."""
    try:
        channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    except (TypeError, ValueError, IndexError):
        return 0.0


def qr_contrast_ratio(color_a: str, color_b: str) -> float:
    """WCAG contrast ratio between two #RRGGBB colors."""
    luminance_a = hex_color_luminance(color_a)
    luminance_b = hex_color_luminance(color_b)
    light, dark = max(luminance_a, luminance_b), min(luminance_a, luminance_b)
    return (light + 0.05) / (dark + 0.05)


def _digital_menu_qr_png(cafe: Cafe, data: str) -> bytes:
    menu_settings = DigitalMenuSettings.objects.filter(cafe=cafe).first()
    foreground = "#171717"
    background = "white"
    transparent = False
    if menu_settings is not None:
        if menu_settings.qr_color_mode == DigitalMenuSettings.QrColorMode.CUSTOM:
            foreground = menu_settings.qr_custom_color or foreground
        elif menu_settings.qr_color_mode == DigitalMenuSettings.QrColorMode.BRAND:
            foreground = cafe.brand_color or foreground
        background_mode = menu_settings.qr_background_mode
        if background_mode == DigitalMenuSettings.QrBackgroundMode.TRANSPARENT:
            transparent = True
        elif background_mode == DigitalMenuSettings.QrBackgroundMode.BLACK:
            background = "#171717"
        elif background_mode == DigitalMenuSettings.QrBackgroundMode.BRAND:
            background = cafe.brand_color or "white"
        elif background_mode == DigitalMenuSettings.QrBackgroundMode.CUSTOM:
            background = menu_settings.qr_custom_background or "white"
    if transparent:
        if hex_color_luminance(foreground) > QR_CUSTOM_COLOR_MAX_LUMINANCE:
            foreground = "#171717"
    else:
        # The chosen foreground stays as long as it has enough contrast with the background.
        if qr_contrast_ratio(foreground, background) < QR_MIN_CONTRAST_RATIO:
            foreground = "#ffffff" if qr_contrast_ratio("#ffffff", background) >= qr_contrast_ratio("#171717", background) else "#171717"
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    image = qr.make_image(fill_color=foreground, back_color="white" if transparent else background)
    if transparent:
        pil_image = image.get_image().convert("RGBA")
        pixels = [
            (red, green, blue, 0 if red > 245 and green > 245 and blue > 245 else alpha)
            for red, green, blue, alpha in pil_image.getdata()
        ]
        pil_image.putdata(pixels)
        image = pil_image
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def build_table_qr_png(table: CafeTable) -> bytes:
    """Build a table QR using the cafe's saved foreground/background settings."""
    return _digital_menu_qr_png(table.cafe, table_qr_url(table))


def build_menu_qr_png(cafe: Cafe) -> bytes:
    """Build the public cafe menu QR using the saved QR appearance settings."""
    public_url = f"{settings.FRONTEND_BASE_URL}/menu/{cafe.slug}"
    return _digital_menu_qr_png(cafe, public_url)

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
        addons = []
    else:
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
        addons = [allowed[addon_id] for addon_id in sorted(allowed)]
    _validate_companion_selection(product, addons)
    return addons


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
        _validate_companion_selection(product, addons)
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


def _snapshot_menu_settings(cafe: Cafe, snapshot: dict) -> dict:
    """Read the ordering settings that were public with the active snapshot."""
    snapshot_settings = snapshot.get("settings")
    if snapshot_settings is not None:
        return snapshot_settings
    # Legacy snapshots created before settings were frozen with the menu.
    settings_obj = DigitalMenuSettings.objects.filter(cafe=cafe).first()
    if settings_obj is None:
        return {
            "ordering_enabled": False,
            "qr_mode": DigitalMenuSettings.QrMode.SINGLE,
            "require_table_number": True,
        }
    from .serializers import PublicDigitalMenuSettingsSerializer

    return PublicDigitalMenuSettingsSerializer(settings_obj).data


def _snapshot_menu_products(snapshot: dict) -> dict:
    products = {}
    for category in snapshot.get("categories") or []:
        for product in category.get("products") or []:
            products[product.get("id")] = product
    for product in snapshot.get("uncategorized_products") or []:
        products[product.get("id")] = product
    return products


def _snapshot_order_line(cafe: Cafe, snapshot_product: dict, addon_ids):
    """Resolve one public order line against the published snapshot."""
    if snapshot_product.get("status") != CafeProduct.Status.PUBLISHED:
        raise ValidationError({"cafe_product": "این محصول فعلاً قابل سفارش نیست."})
    product = CafeProduct.objects.filter(
        pk=snapshot_product.get("id"), cafe=cafe
    ).first()
    if product is None:
        raise ValidationError({"cafe_product": "این محصول در منوی این کافه نیست."})
    snapshot_addons = {
        addon.get("id"): addon
        for addon in (snapshot_product.get("addons") or [])
    }
    requested_ids = set(addon_ids or [])
    if requested_ids - set(snapshot_addons):
        raise ValidationError(
            {"addon_ids": "افزودنی انتخاب‌شده برای این محصول مجاز نیست."}
        )
    for group in snapshot_product.get("companion_groups") or []:
        option_ids = {
            option.get("id") for option in (group.get("addons") or [])
        }
        if not option_ids:
            continue
        max_select = min(int(group.get("max_select") or 1), len(option_ids))
        min_select = min(int(group.get("min_select") or 0), len(option_ids))
        selected = len(requested_ids & option_ids)
        if selected > max_select:
            raise ValidationError(
                {
                    "addon_ids": (
                        f"از گروه «{group.get('name')}» حداکثر {max_select} گزینه "
                        "قابل انتخاب است."
                    )
                }
            )
        if selected < min_select:
            raise ValidationError(
                {
                    "addon_ids": (
                        f"از گروه «{group.get('name')}» حداقل {min_select} گزینه "
                        "باید انتخاب شود."
                    )
                }
            )
    addons = []
    for addon_id in sorted(requested_ids):
        addon = Addon.objects.filter(pk=addon_id, cafe=cafe).first()
        if addon is None:
            raise ValidationError(
                {"addon_ids": "افزودنی انتخاب‌شده برای این محصول مجاز نیست."}
            )
        addons.append((snapshot_addons[addon_id], addon))
    unit_price = Decimal(str(snapshot_product.get("price"))) + sum(
        (Decimal(str(snapshot_addon.get("price"))) for snapshot_addon, _ in addons),
        Decimal("0.00"),
    )
    return product, addons, unit_price


@transaction.atomic
def create_public_cafe_order(
    *,
    cafe: Cafe,
    items: list[dict],
    table_number: str = "",
    table_token=None,
    notes: str = "",
) -> CafeOrder:
    """Create an order from the published menu snapshot the guest actually saw."""
    cafe = Cafe.objects.select_for_update().get(pk=cafe.pk)
    if cafe.status != Cafe.Status.ACTIVE:
        raise ValidationError("این کافه فعال نیست.")

    active_publication = active_digital_menu_publication(cafe)
    if active_publication is None:
        raise ValidationError("منوی این کافه منتشر نشده است.")
    snapshot = active_publication.snapshot or {}
    menu_settings = _snapshot_menu_settings(cafe, snapshot)
    if not menu_settings.get("ordering_enabled"):
        raise ValidationError("سفارش‌گیری آنلاین این کافه فعال نیست.")

    table = None
    qr_mode = menu_settings.get("qr_mode") or DigitalMenuSettings.QrMode.SINGLE
    if qr_mode == DigitalMenuSettings.QrMode.PER_TABLE:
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
    elif menu_settings.get("require_table_number", True):
        raise ValidationError({"table_number": "شماره میز را وارد کنید."})

    if not items:
        raise ValidationError({"items": "سبد سفارش خالی است."})

    snapshot_products = _snapshot_menu_products(snapshot)
    order_lines = []
    subtotal = Decimal("0.00")
    for line in items:
        snapshot_product = snapshot_products.get(line["cafe_product"])
        if snapshot_product is None:
            raise ValidationError({"cafe_product": "این محصول در منوی این کافه نیست."})
        quantity = line["quantity"]
        _ensure_item_quantity(quantity)
        product, addons, unit_price = _snapshot_order_line(
            cafe, snapshot_product, line.get("addon_ids", [])
        )
        line_total = unit_price * quantity
        subtotal += line_total
        order_lines.append(
            (product, snapshot_product, addons, quantity, unit_price, line_total)
        )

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

    for (
        product,
        snapshot_product,
        addons,
        quantity,
        unit_price,
        line_total,
    ) in order_lines:
        order_item = CafeOrderItem.objects.create(
            order=order,
            cafe_product=product,
            product_title=snapshot_product.get("name"),
            unit_price=unit_price,
            quantity=quantity,
            total_price=line_total,
        )
        CafeOrderItemAddon.objects.bulk_create([
            CafeOrderItemAddon(
                order_item=order_item,
                addon=addon,
                addon_title=snapshot_addon.get("name"),
                price=Decimal(str(snapshot_addon.get("price"))),
            )
            for snapshot_addon, addon in addons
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
    CafeOrder.Status.SERVED: {
        CafeOrder.Status.CANCELLED,
    },
    CafeOrder.Status.CANCELLED: set(),
    CafeOrder.Status.REJECTED: set(),
}


MANUAL_INVENTORY_TRANSACTION_TYPES = {
    InventoryTransaction.TransactionType.PURCHASE,
    InventoryTransaction.TransactionType.WASTE,
    InventoryTransaction.TransactionType.ADJUSTMENT,
}


def deactivate_ingredient(ingredient: Ingredient) -> Ingredient:
    """Deactivate an ingredient instead of deleting it so ledger history stays intact."""
    if ingredient.is_active:
        ingredient.is_active = False
        ingredient.save(update_fields=["is_active", "updated_at"])
    return ingredient


@transaction.atomic
def get_cafe_operational_settings(cafe: Cafe) -> CafeOperationalSettings:
    settings_obj, _ = CafeOperationalSettings.objects.get_or_create(cafe=cafe)
    return settings_obj


def update_cafe_operational_settings(*, cafe: Cafe, data) -> CafeOperationalSettings:
    settings_obj = get_cafe_operational_settings(cafe)
    changed = []
    for field in ("timezone", "allow_negative_stock", "allow_discounts"):
        if field in data:
            setattr(settings_obj, field, data[field])
            changed.append(field)
    if changed:
        settings_obj.save(update_fields=[*changed, "updated_at"])
    return settings_obj


def build_cafe_settings_payload(cafe: Cafe) -> dict:
    settings_obj = get_cafe_operational_settings(cafe)
    methods = ensure_cafe_payment_methods(cafe)
    return {
        "brand_color": cafe.brand_color,
        "tax_rate": cafe.tax_rate,
        "timezone": settings_obj.timezone,
        "allow_negative_stock": settings_obj.allow_negative_stock,
        "allow_discounts": settings_obj.allow_discounts,
        "payment_methods": [
            {
                "code": method.code,
                "label": method.get_code_display(),
                "is_enabled": method.is_enabled,
            }
            for method in methods
        ],
        "enabled_payment_codes": [
            method.code for method in methods if method.is_enabled
        ],
    }


def update_cafe_settings(*, cafe: Cafe, data):
    cafe_fields = {}
    for field in ("brand_color", "tax_rate"):
        if field in data:
            setattr(cafe, field, data[field])
            if field == "brand_color" and not data[field]:
                setattr(cafe, field, "")
            cafe_fields[field] = data[field]
    if cafe_fields:
        cafe.save(update_fields=[*cafe_fields.keys(), "updated_at"])
    update_cafe_operational_settings(cafe=cafe, data=data)
    return build_cafe_settings_payload(cafe)


def ensure_cafe_payment_methods(cafe: Cafe):
    existing = {
        row.code: row for row in CafePaymentMethod.objects.filter(cafe=cafe)
    }
    created = []
    for code in CafeInvoice.PaymentMethod.values:
        if code not in existing:
            created.append(
                CafePaymentMethod(cafe=cafe, code=code, is_enabled=True)
            )
    if created:
        CafePaymentMethod.objects.bulk_create(created, ignore_conflicts=True)
        existing = {
            row.code: row for row in CafePaymentMethod.objects.filter(cafe=cafe)
        }
    return [existing[code] for code in CafeInvoice.PaymentMethod.values]


def set_cafe_payment_methods(*, cafe: Cafe, enabled_codes):
    valid_codes = set(CafeInvoice.PaymentMethod.values)
    enabled_set = set(enabled_codes or [])
    unknown = enabled_set - valid_codes
    if unknown:
        raise ValidationError(
            {"enabled_codes": "کد روش پرداخت معتبر نیست."}
        )
    if not enabled_set:
        raise ValidationError(
            {"enabled_codes": "حداقل یک روش پرداخت باید فعال باشد."}
        )
    ensure_cafe_payment_methods(cafe)
    CafePaymentMethod.objects.filter(cafe=cafe).exclude(
        code__in=enabled_set
    ).update(is_enabled=False)
    CafePaymentMethod.objects.filter(cafe=cafe, code__in=enabled_set).update(
        is_enabled=True
    )
    return ensure_cafe_payment_methods(cafe)


def is_payment_method_enabled(cafe: Cafe, code: str) -> bool:
    row = CafePaymentMethod.objects.filter(cafe_id=cafe.pk, code=code).first()
    return True if row is None else row.is_enabled


def _ensure_payment_method_enabled(cafe: Cafe, code: str) -> None:
    if code and not is_payment_method_enabled(cafe, code):
        label = dict(CafeInvoice.PaymentMethod.choices).get(code, code)
        raise ValidationError(
            {"payment_method": f"روش پرداخت «{label}» برای این کافه غیرفعال است."}
        )


def _allow_negative_stock(cafe: Cafe) -> bool:
    value = (
        CafeOperationalSettings.objects.filter(cafe_id=cafe.pk)
        .values_list("allow_negative_stock", flat=True)
        .first()
    )
    return True if value is None else value


def _ensure_discounts_allowed(cafe: Cafe, discount_type) -> None:
    if not discount_type or discount_type == CafeInvoice.DiscountType.NONE:
        return
    allow_discounts = (
        CafeOperationalSettings.objects.filter(cafe_id=cafe.pk)
        .values_list("allow_discounts", flat=True)
        .first()
    )
    if allow_discounts is False:
        raise ValidationError(
            {"discount_type": "سیاست کافه اجازه ثبت تخفیف را نمی‌دهد."}
        )


def _ensure_stock_sufficient(*, cafe: Cafe, required, locked_ingredients) -> None:
    if _allow_negative_stock(cafe):
        return
    for ingredient in locked_ingredients:
        qty = required.get(ingredient.pk, Decimal("0.000"))
        if qty > 0 and ingredient.current_stock - qty < 0:
            raise ValidationError(
                {
                    "inventory": f"موجودی «{ingredient.name}» کافی نیست و سیاست منع موجودی منفی فعال است."
                }
            )


@transaction.atomic
def record_inventory_transaction(
    *,
    cafe: Cafe,
    ingredient: Ingredient,
    transaction_type: str,
    quantity: Decimal,
    notes: str = "",
    user=None,
) -> InventoryTransaction:
    """Record a manual inventory movement under a row-level lock on the ingredient."""
    if transaction_type not in MANUAL_INVENTORY_TRANSACTION_TYPES:
        raise ValidationError(
            {"transaction_type": "این نوع گردش انبار فقط به‌صورت خودکار ثبت می‌شود."}
        )
    if ingredient.cafe_id != cafe.pk:
        raise ValidationError({"ingredient": "این ماده اولیه متعلق به این کافه نیست."})
    if not ingredient.is_active:
        raise ValidationError({"ingredient": "این ماده اولیه غیرفعال است."})

    if transaction_type == InventoryTransaction.TransactionType.PURCHASE:
        if quantity <= 0:
            raise ValidationError({"quantity": "مقدار ورود خرید باید بزرگ‌تر از صفر باشد."})
        delta = quantity
    elif transaction_type == InventoryTransaction.TransactionType.WASTE:
        if quantity <= 0:
            raise ValidationError({"quantity": "مقدار ضایعات باید بزرگ‌تر از صفر باشد."})
        delta = -quantity
    else:
        if quantity == 0:
            raise ValidationError({"quantity": "مقدار اصلاح موجودی نمی‌تواند صفر باشد."})
        delta = quantity

    locked = Ingredient.objects.select_for_update().get(pk=ingredient.pk)
    if (
        delta < 0
        and not _allow_negative_stock(cafe)
        and locked.current_stock + delta < 0
    ):
        raise ValidationError(
            {"quantity": f"موجودی «{locked.name}» کافی نیست و سیاست منع موجودی منفی فعال است."}
        )
    locked.current_stock += delta
    locked.save(update_fields=["current_stock", "updated_at"])

    return InventoryTransaction.objects.create(
        cafe=cafe,
        ingredient=locked,
        transaction_type=transaction_type,
        quantity_delta=delta,
        balance_after=locked.current_stock,
        notes=notes,
        created_by=user,
    )


def deactivate_supplier(supplier: Supplier) -> Supplier:
    """Deactivate a supplier instead of deleting it so receipts stay intact."""
    if supplier.is_active:
        supplier.is_active = False
        supplier.save(update_fields=["is_active", "updated_at"])
    return supplier


def _recalculate_ingredient_average_cost(ingredient: Ingredient) -> Decimal:
    """Weighted average of all active purchase receipt lines for one ingredient."""
    totals = PurchaseReceiptItem.objects.filter(
        ingredient=ingredient,
        receipt__cafe_id=ingredient.cafe_id,
        receipt__status=PurchaseReceipt.Status.ACTIVE,
    ).aggregate(
        total_amount=Sum("line_total"),
        total_quantity=Sum("quantity"),
    )
    total_quantity = totals["total_quantity"] or Decimal("0.000")
    if total_quantity <= 0:
        return Decimal("0.0000")
    total_amount = totals["total_amount"] or Decimal("0.00")
    return (total_amount / total_quantity).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


@transaction.atomic
def create_purchase_receipt(
    *,
    cafe: Cafe,
    lines,
    supplier_id=None,
    purchased_at=None,
    due_date=None,
    notes: str = "",
    user=None,
) -> PurchaseReceipt:
    """Record a manual purchase receipt, increase stock and refresh average cost."""
    purchased_at = purchased_at or timezone.localdate(timezone=_cafe_timezone(cafe))
    if due_date is not None and due_date < purchased_at:
        raise ValidationError(
            {"due_date": "تاریخ سررسید نمی‌تواند قبل از تاریخ خرید باشد."}
        )
    supplier = None
    if supplier_id is not None:
        supplier = Supplier.objects.filter(pk=supplier_id, cafe=cafe).first()
        if supplier is None:
            raise ValidationError(
                {"supplier_id": "این تأمین‌کننده متعلق به این کافه نیست."}
            )
        if not supplier.is_active:
            raise ValidationError({"supplier_id": "این تأمین‌کننده غیرفعال است."})

    if not lines:
        raise ValidationError({"lines": "حداقل یک ردیف برای رسید خرید لازم است."})

    parsed_lines = []
    seen_ids = set()
    for line in lines:
        ingredient = line.get("ingredient")
        if isinstance(ingredient, Ingredient):
            ingredient_id = ingredient.pk
        else:
            ingredient_id = int(ingredient)
        if ingredient_id in seen_ids:
            raise ValidationError(
                {"lines": "هر ماده اولیه فقط یک بار در رسید خرید قابل ثبت است."}
            )
        seen_ids.add(ingredient_id)
        quantity = Decimal(line["quantity"])
        line_total = _money(line["line_total"])
        rejected_quantity = Decimal(str(line.get("rejected_quantity", 0)))
        discrepancy_note = str(line.get("discrepancy_note") or "")[:240]
        if quantity <= 0:
            raise ValidationError({"quantity": "مقدار خرید باید بیشتر از صفر باشد."})
        if rejected_quantity < 0:
            raise ValidationError(
                {"rejected_quantity": "مقدار معیوب نمی‌تواند منفی باشد."}
            )
        if line_total < 0:
            raise ValidationError({"line_total": "مبلغ ردیف نمی‌تواند منفی باشد."})
        parsed_lines.append(
            (ingredient_id, quantity, line_total, rejected_quantity, discrepancy_note)
        )

    locked_ingredients = {
        ingredient.pk: ingredient
        for ingredient in Ingredient.objects.select_for_update()
        .filter(cafe=cafe, pk__in=sorted(seen_ids))
        .order_by("id")
    }
    if len(locked_ingredients) != len(seen_ids):
        raise ValidationError({"lines": "برخی مواد اولیه متعلق به این کافه نیستند."})
    for ingredient in locked_ingredients.values():
        if not ingredient.is_active:
            raise ValidationError({"lines": "ماده اولیه غیرفعال در رسید خرید مجاز نیست."})

    receipt = PurchaseReceipt.objects.create(
        cafe=cafe,
        supplier=supplier,
        receipt_number=f"TEMP-{uuid4().hex[:24]}",
        purchased_at=purchased_at,
        due_date=due_date,
        notes=notes or "",
        created_by=user,
    )

    total_amount = Decimal("0.00")
    quantities: dict[int, Decimal] = {}
    for ingredient_id, quantity, line_total, rejected_quantity, discrepancy_note in parsed_lines:
        ingredient = locked_ingredients[ingredient_id]
        unit_cost = (
            line_total / quantity
        ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        PurchaseReceiptItem.objects.create(
            receipt=receipt,
            ingredient=ingredient,
            ingredient_name=ingredient.name,
            unit=ingredient.unit,
            quantity=quantity,
            rejected_quantity=rejected_quantity,
            discrepancy_note=discrepancy_note,
            unit_cost=unit_cost,
            line_total=line_total,
        )
        quantities[ingredient_id] = quantity
        total_amount += line_total

    receipt.total_amount = _money(total_amount)
    receipt.receipt_number = f"PR-{receipt.pk:07d}"
    receipt.save(update_fields=["total_amount", "receipt_number", "updated_at"])

    old_average_costs = {
        ingredient_id: locked_ingredients[ingredient_id].average_cost
        for ingredient_id in quantities
    }

    transactions = []
    for ingredient_id in sorted(quantities):
        ingredient = locked_ingredients[ingredient_id]
        quantity = quantities[ingredient_id]
        ingredient.current_stock += quantity
        ingredient.average_cost = _recalculate_ingredient_average_cost(ingredient)
        ingredient.save(
            update_fields=["current_stock", "average_cost", "updated_at"]
        )
        transactions.append(
            InventoryTransaction(
                cafe=cafe,
                ingredient=ingredient,
                transaction_type=InventoryTransaction.TransactionType.PURCHASE,
                quantity_delta=quantity,
                balance_after=ingredient.current_stock,
                purchase_receipt=receipt,
                notes=f"رسید خرید {receipt.receipt_number}",
                created_by=user,
            )
        )
    InventoryTransaction.objects.bulk_create(transactions)
    generate_menu_price_proposals(
        receipt=receipt, old_average_costs=old_average_costs
    )
    return receipt


def _recipe_cost(recipe_items, old_average_costs=None) -> Decimal:
    total = Decimal("0.00")
    for recipe_item in recipe_items:
        ingredient = recipe_item.ingredient
        if old_average_costs is not None and ingredient.pk in old_average_costs:
            unit_cost = old_average_costs[ingredient.pk]
        else:
            unit_cost = ingredient.average_cost or Decimal("0.0000")
        total += _money(recipe_item.quantity * unit_cost)
    return _money(total)


def _suggested_menu_price(*, current_price, old_cost, new_cost) -> Decimal:
    if old_cost > 0 and current_price > old_cost:
        price_factor = old_cost / current_price
        suggested = new_cost / price_factor
    else:
        suggested = current_price + (new_cost - old_cost)
    if suggested < 0:
        suggested = Decimal("0")
    return _money(suggested)


def generate_menu_price_proposals(*, receipt: PurchaseReceipt, old_average_costs):
    """Create or refresh pending menu-price proposals after a receipt."""
    items = list(receipt.items.select_related("ingredient").order_by("id"))
    for item in items:
        ingredient = item.ingredient
        old_unit_cost = old_average_costs.get(ingredient.pk)
        if old_unit_cost is None or old_unit_cost <= 0:
            continue
        new_unit_cost = ingredient.average_cost
        if new_unit_cost == old_unit_cost:
            continue

        product_ids = list(
            ProductRecipeItem.objects.filter(
                ingredient=ingredient, cafe_product__cafe_id=receipt.cafe_id
            )
            .exclude(cafe_product__status=CafeProduct.Status.ARCHIVED)
            .values_list("cafe_product_id", flat=True)
            .distinct()
        )
        for product in CafeProduct.objects.filter(pk__in=product_ids).prefetch_related(
            "recipe_items__ingredient"
        ):
            recipe_items = list(product.recipe_items.all())
            old_recipe_cost = _recipe_cost(recipe_items, old_average_costs)
            new_recipe_cost = _recipe_cost(recipe_items)
            if new_recipe_cost == old_recipe_cost:
                continue
            suggested_price = _suggested_menu_price(
                current_price=product.price,
                old_cost=old_recipe_cost,
                new_cost=new_recipe_cost,
            )
            MenuPriceProposal.objects.update_or_create(
                cafe_id=receipt.cafe_id,
                target_type=MenuPriceProposal.TargetType.PRODUCT,
                cafe_product=product,
                addon=None,
                ingredient=ingredient,
                status=MenuPriceProposal.Status.PENDING,
                defaults={
                    "purchase_receipt": receipt,
                    "old_unit_cost": old_unit_cost,
                    "new_unit_cost": new_unit_cost,
                    "old_recipe_cost": old_recipe_cost,
                    "new_recipe_cost": new_recipe_cost,
                    "current_price": product.price,
                    "suggested_price": suggested_price,
                },
            )

        addon_ids = list(
            AddonRecipeItem.objects.filter(
                ingredient=ingredient,
                addon__cafe_id=receipt.cafe_id,
                addon__status=Addon.Status.ACTIVE,
            )
            .values_list("addon_id", flat=True)
            .distinct()
        )
        for addon in Addon.objects.filter(pk__in=addon_ids).prefetch_related(
            "recipe_items__ingredient"
        ):
            recipe_items = list(addon.recipe_items.all())
            old_recipe_cost = _recipe_cost(recipe_items, old_average_costs)
            new_recipe_cost = _recipe_cost(recipe_items)
            if new_recipe_cost == old_recipe_cost:
                continue
            suggested_price = _suggested_menu_price(
                current_price=addon.price,
                old_cost=old_recipe_cost,
                new_cost=new_recipe_cost,
            )
            MenuPriceProposal.objects.update_or_create(
                cafe_id=receipt.cafe_id,
                target_type=MenuPriceProposal.TargetType.ADDON,
                cafe_product=None,
                addon=addon,
                ingredient=ingredient,
                status=MenuPriceProposal.Status.PENDING,
                defaults={
                    "purchase_receipt": receipt,
                    "old_unit_cost": old_unit_cost,
                    "new_unit_cost": new_unit_cost,
                    "old_recipe_cost": old_recipe_cost,
                    "new_recipe_cost": new_recipe_cost,
                    "current_price": addon.price,
                    "suggested_price": suggested_price,
                },
            )


@transaction.atomic
def review_menu_price_proposal(*, proposal: MenuPriceProposal, user, new_status, note=""):
    proposal = MenuPriceProposal.objects.select_for_update().get(pk=proposal.pk)
    if proposal.status != MenuPriceProposal.Status.PENDING:
        raise ValidationError("این پیشنهاد قبلاً بررسی شده است.")
    if new_status not in {
        MenuPriceProposal.Status.REVIEWED,
        MenuPriceProposal.Status.DISMISSED,
    }:
        raise ValidationError(
            {"action": "وضعیت بررسی باید reviewed یا dismissed باشد."}
        )
    proposal.status = new_status
    proposal.note = note or ""
    proposal.reviewed_by = user
    proposal.reviewed_at = timezone.now()
    proposal.save(
        update_fields=["status", "note", "reviewed_by", "reviewed_at", "updated_at"]
    )
    return proposal


@transaction.atomic
def confirm_roastery_order_delivery(*, order, user):
    """Create the cafe's purchase receipt for a delivered roastery order once."""
    from apps.roasteries.models import RoasteryPurchaseOrder

    order = RoasteryPurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if order.purchase_receipt_id:
        return order
    if order.order_status != RoasteryPurchaseOrder.Status.DELIVERED:
        raise ValidationError(
            {"status": "فقط سفارش تحویل‌شده قابل ورود به انبار است."}
        )

    lines = list(
        order.items.select_related(
            "roastery_product_variant__catalog_item",
            "roastery_product_variant__roastery_product",
        ).order_by("id")
    )
    if not lines:
        raise ValidationError("این سفارش قلمی ندارد.")

    existing_ingredients = list(
        Ingredient.objects.select_for_update()
        .filter(cafe_id=order.cafe_id)
        .order_by("id")
    )
    by_catalog = {
        row.catalog_item_id: row
        for row in existing_ingredients
        if row.catalog_item_id is not None
    }
    by_name = {row.name.strip().lower(): row for row in existing_ingredients}

    def resolve_ingredient(line):
        """Find the matching cafe ingredient, or create/link it automatically."""
        variant = line.roastery_product_variant
        name = (
            line.product_name
            or variant.roastery_product.name
            or "ماده اولیه"
        ).strip()[:150]
        ingredient = (
            by_catalog.get(variant.catalog_item_id)
            if variant.catalog_item_id is not None
            else None
        )
        if ingredient is None:
            ingredient = by_name.get(name.lower())
        if ingredient is None:
            ingredient = Ingredient.objects.create(
                cafe_id=order.cafe_id,
                name=name,
                unit=variant.unit,
                catalog_item_id=variant.catalog_item_id,
            )
        else:
            changed = []
            if not ingredient.is_active:
                ingredient.is_active = True
                changed.append("is_active")
            if (
                ingredient.catalog_item_id is None
                and variant.catalog_item_id is not None
                and units_compatible(
                    variant.catalog_item.base_unit, ingredient.unit
                )
            ):
                ingredient.catalog_item_id = variant.catalog_item_id
                changed.append("catalog_item")
            if changed:
                ingredient.save(update_fields=[*changed, "updated_at"])
        if ingredient.catalog_item_id is not None:
            by_catalog[ingredient.catalog_item_id] = ingredient
        by_name[ingredient.name.strip().lower()] = ingredient
        return ingredient

    grouped = {}
    for line in lines:
        variant = line.roastery_product_variant
        ingredient = resolve_ingredient(line)
        try:
            quantity = convert_quantity(
                Decimal(line.quantity * variant.quantity),
                variant.unit,
                ingredient.unit,
            )
        except ValidationError:
            raise ValidationError(
                {
                    "unit": f"واحد بسته «{line.product_name}» با واحد ماده اولیه کافه هم‌بعد نیست."
                }
            )
        current = grouped.setdefault(
            ingredient.pk,
            {
                "ingredient": ingredient.pk,
                "quantity": Decimal("0"),
                "line_total": Decimal("0"),
            },
        )
        current["quantity"] += quantity
        current["line_total"] += line.total_price

    supplier, _ = Supplier.objects.get_or_create(
        cafe_id=order.cafe_id,
        name=order.roastery.name,
        defaults={
            "phone": order.roastery.landline_phone or order.roastery.mobile_phone or "",
            "is_active": True,
        },
    )
    receipt = create_purchase_receipt(
        cafe=order.cafe,
        supplier_id=supplier.pk,
        lines=list(grouped.values()),
        notes=f"ورود از سفارش بازار رستری {order.order_number}",
        user=user,
    )
    order.purchase_receipt = receipt
    order.received_at = timezone.now()
    order.received_by = user
    order.save(
        update_fields=["purchase_receipt", "received_at", "received_by", "updated_at"]
    )
    return order


@transaction.atomic
def void_purchase_receipt(
    *, receipt: PurchaseReceipt, user, reason: str = ""
) -> PurchaseReceipt:
    """Void a purchase receipt with reversing stock movements and average-cost refresh."""
    receipt = PurchaseReceipt.objects.select_for_update().get(pk=receipt.pk)
    if receipt.status == PurchaseReceipt.Status.VOIDED:
        raise ValidationError("این رسید خرید قبلاً ابطال شده است.")

    items = list(
        receipt.items.select_related("ingredient").order_by("ingredient_id")
    )
    ingredient_ids = sorted({item.ingredient_id for item in items})
    locked_ingredients = {
        ingredient.pk: ingredient
        for ingredient in Ingredient.objects.select_for_update()
        .filter(pk__in=ingredient_ids, cafe=receipt.cafe)
        .order_by("id")
    }

    receipt.status = PurchaseReceipt.Status.VOIDED
    receipt.voided_at = timezone.now()
    receipt.voided_by = user
    receipt.void_reason = reason or ""
    receipt.save(
        update_fields=[
            "status",
            "voided_at",
            "voided_by",
            "void_reason",
            "updated_at",
        ]
    )

    suffix = f" - {reason}" if reason else ""
    transactions = []
    for item in items:
        ingredient = locked_ingredients[item.ingredient_id]
        ingredient.current_stock -= item.quantity
        ingredient.average_cost = _recalculate_ingredient_average_cost(ingredient)
        ingredient.save(
            update_fields=["current_stock", "average_cost", "updated_at"]
        )
        transactions.append(
            InventoryTransaction(
                cafe=receipt.cafe,
                ingredient=ingredient,
                transaction_type=InventoryTransaction.TransactionType.PURCHASE_RETURN,
                quantity_delta=-item.quantity,
                balance_after=ingredient.current_stock,
                purchase_receipt=receipt,
                notes=f"بازگشت رسید خرید {receipt.receipt_number}{suffix}",
                created_by=user,
            )
        )
    InventoryTransaction.objects.bulk_create(transactions)
    return receipt


def bump_product_recipe_version(product: CafeProduct) -> None:
    """Increase a product recipe version after any recipe line change."""
    CafeProduct.objects.filter(pk=product.pk).update(
        recipe_version=F("recipe_version") + 1
    )


def bump_addon_recipe_version(addon: Addon) -> None:
    """Increase an addon recipe version after any recipe line change."""
    Addon.objects.filter(pk=addon.pk).update(
        recipe_version=F("recipe_version") + 1
    )


def _recipe_cost_lines(recipe_items):
    lines = []
    total = Decimal("0.00")
    for recipe_item in recipe_items:
        ingredient = recipe_item.ingredient
        unit_cost = ingredient.average_cost or Decimal("0.0000")
        line_cost = _money(recipe_item.quantity * unit_cost)
        total += line_cost
        catalog_item = ingredient.catalog_item if ingredient.catalog_item_id else None
        lines.append(
            {
                "ingredient_id": ingredient.pk,
                "ingredient_name": ingredient.name,
                "unit": ingredient.unit,
                "quantity": recipe_item.quantity,
                "unit_cost": unit_cost,
                "line_cost": line_cost,
                "catalog_item_id": ingredient.catalog_item_id,
                "catalog_item_name": catalog_item.name if catalog_item else None,
                "catalog_item_unit": catalog_item.base_unit if catalog_item else None,
            }
        )
    return _money(total), lines


def _suggested_price(total_cost: Decimal, margin_percent):
    if margin_percent is None:
        return None
    if margin_percent < 0 or margin_percent >= 100:
        raise ValidationError(
            {"margin": "درصد حاشیه سود باید بین ۰ و کمتر از ۱۰۰ باشد."}
        )
    factor = Decimal("1") - margin_percent / Decimal("100")
    return _money(total_cost / factor)


def build_product_cost_preview(product: CafeProduct, margin_percent=None):
    """Current recipe cost and suggested price for one menu product."""
    total_cost, lines = _recipe_cost_lines(
        product.recipe_items.select_related("ingredient__catalog_item").order_by("id")
    )
    return {
        "cafe_product_id": product.pk,
        "product_title": product.name,
        "price": product.price,
        "recipe_version": product.recipe_version,
        "total_cost": total_cost,
        "margin_percent": margin_percent,
        "suggested_price": _suggested_price(total_cost, margin_percent),
        "lines": lines,
    }


def build_addon_cost_preview(addon: Addon, margin_percent=None):
    """Current recipe cost and suggested price for one addon."""
    total_cost, lines = _recipe_cost_lines(
        addon.recipe_items.select_related("ingredient__catalog_item").order_by("id")
    )
    return {
        "addon_id": addon.pk,
        "addon_title": addon.name,
        "price": addon.price,
        "recipe_version": addon.recipe_version,
        "total_cost": total_cost,
        "margin_percent": margin_percent,
        "suggested_price": _suggested_price(total_cost, margin_percent),
        "lines": lines,
    }


def _invoice_item_recipe_totals(item: CafeInvoiceItem) -> dict[int, Decimal]:
    """Recipe ingredient quantities consumed by one invoice or order line."""
    totals: dict[int, Decimal] = {}
    for recipe_item in item.cafe_product.recipe_items.all():
        totals[recipe_item.ingredient_id] = (
            totals.get(recipe_item.ingredient_id, Decimal("0.000"))
            + recipe_item.quantity * item.quantity
        )
    for item_addon in item.addons.all():
        for addon_recipe in item_addon.addon.recipe_items.all():
            totals[addon_recipe.ingredient_id] = (
                totals.get(addon_recipe.ingredient_id, Decimal("0.000"))
                + addon_recipe.quantity * item.quantity
            )
    return totals


def _deduct_order_inventory(*, order: CafeOrder, user=None) -> None:
    """Deduct all product and addon recipe ingredients for an order once."""
    if order.inventory_deducted_at is not None:
        return

    invoice = CafeInvoice.objects.filter(order=order).first()
    invoice_items = []
    if invoice is not None:
        invoice_items = list(
            invoice.items.select_related("cafe_product").prefetch_related(
                "cafe_product__recipe_items",
                "addons__addon__recipe_items",
            )
        )

    totals: dict[int, Decimal] = {}
    locked_ingredients = []
    if invoice_items:
        # Collect ingredient ids from full recipe snapshots first, then lock them
        # so unit_cost is read from the locked ingredient (weighted average at
        # deduction time) and never changes later.
        ingredient_ids: set[int] = set()
        item_full_totals: dict = {}
        for item in invoice_items:
            full_totals = _invoice_item_recipe_totals(item)
            item_full_totals[item] = full_totals
            for ingredient_id, full_qty in (full_totals or {}).items():
                if full_qty > 0:
                    ingredient_ids.add(ingredient_id)
        if ingredient_ids:
            locked_ingredients = list(
                Ingredient.objects.select_for_update()
                .filter(pk__in=sorted(ingredient_ids), cafe=order.cafe)
                .order_by("id")
            )
        locked_map = {ing.pk: ing for ing in locked_ingredients}
        for item in invoice_items:
            full_totals = item_full_totals.get(item) or {}
            if not full_totals:
                continue
            remaining_qty = item.quantity - item.refunded_quantity
            for ingredient_id, full_qty in full_totals.items():
                if full_qty <= 0:
                    continue
                ingredient = locked_map.get(ingredient_id)
                unit_cost = (
                    ingredient.average_cost if ingredient is not None else Decimal("0.0000")
                )
                # Snapshot the full recipe of the line for later refunds; the
                # deduction itself only covers units not refunded before preparation.
                CafeInvoiceItemIngredient.objects.update_or_create(
                    invoice_item=item,
                    ingredient_id=ingredient_id,
                    defaults={"quantity": full_qty, "unit_cost": unit_cost},
                )
                if remaining_qty <= 0:
                    continue
                deducted_qty = (
                    full_qty * Decimal(remaining_qty) / Decimal(item.quantity)
                ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
                if deducted_qty <= 0:
                    continue
                totals[ingredient_id] = (
                    totals.get(ingredient_id, Decimal("0.000")) + deducted_qty
                )
    else:
        # Legacy orders without invoice lines still deduct from order items.
        items = list(
            order.items.select_related("cafe_product").prefetch_related(
                "cafe_product__recipe_items",
                "addons__addon__recipe_items",
            )
        )
        for item in items:
            for recipe_item in item.cafe_product.recipe_items.all():
                totals[recipe_item.ingredient_id] = (
                    totals.get(recipe_item.ingredient_id, Decimal("0.000"))
                    + recipe_item.quantity * item.quantity
                )
            for item_addon in item.addons.all():
                for addon_recipe in item_addon.addon.recipe_items.all():
                    totals[addon_recipe.ingredient_id] = (
                        totals.get(addon_recipe.ingredient_id, Decimal("0.000"))
                        + addon_recipe.quantity * item.quantity
                    )
        if totals:
            locked_ingredients = list(
                Ingredient.objects.select_for_update()
                .filter(pk__in=sorted(totals.keys()), cafe=order.cafe)
                .order_by("id")
            )

    if totals:
        if not locked_ingredients:
            locked_ingredients = list(
                Ingredient.objects.select_for_update()
                .filter(pk__in=sorted(totals.keys()), cafe=order.cafe)
                .order_by("id")
            )
        _ensure_stock_sufficient(
            cafe=order.cafe,
            required=totals,
            locked_ingredients=locked_ingredients,
        )
        transactions = []
        for ingredient in locked_ingredients:
            qty = totals.get(ingredient.pk, Decimal("0.000"))
            if qty == 0:
                continue
            ingredient.current_stock -= qty
            ingredient.save(update_fields=["current_stock", "updated_at"])
            transactions.append(
                InventoryTransaction(
                    cafe=order.cafe,
                    ingredient=ingredient,
                    transaction_type=InventoryTransaction.TransactionType.ORDER_DEDUCTION,
                    quantity_delta=-qty,
                    balance_after=ingredient.current_stock,
                    order=order,
                    invoice=invoice,
                    created_by=user,
                )
            )
        if transactions:
            InventoryTransaction.objects.bulk_create(transactions)

    deducted_at = timezone.now()
    order.inventory_deducted_at = deducted_at
    if invoice is not None and invoice.inventory_deducted_at is None:
        invoice.inventory_deducted_at = deducted_at
        invoice.save(update_fields=["inventory_deducted_at", "updated_at"])
    if invoice is not None and invoice.status == CafeInvoice.Status.PAID:
        from apps.finance.services import post_invoice_cogs

        post_invoice_cogs(invoice)


def _return_order_inventory(*, order: CafeOrder, user=None) -> None:
    """Return the remaining deducted ingredients for a cancelled order once."""
    if order.inventory_deducted_at is None or order.inventory_returned_at is not None:
        return

    deductions = list(
        order.inventory_transactions.filter(
            transaction_type=InventoryTransaction.TransactionType.ORDER_DEDUCTION
        ).order_by("ingredient_id", "id")
    )
    totals: dict[int, Decimal] = {}
    for tx in deductions:
        totals[tx.ingredient_id] = (
            totals.get(tx.ingredient_id, Decimal("0.000")) - tx.quantity_delta
        )

    # Parts already returned through invoice refunds must not be returned twice.
    refunded_rows = (
        InventoryTransaction.objects.filter(
            cafe=order.cafe,
            transaction_type=InventoryTransaction.TransactionType.REFUND_RETURN,
            invoice__order=order,
        )
        .values("ingredient_id")
        .annotate(total=Sum("quantity_delta"))
    )
    refunded_map = {
        row["ingredient_id"]: row["total"] or Decimal("0.000")
        for row in refunded_rows
    }
    for ingredient_id, refunded_qty in refunded_map.items():
        if ingredient_id in totals:
            totals[ingredient_id] = max(
                totals[ingredient_id] - refunded_qty, Decimal("0.000")
            )

    if totals:
        locked_ingredients = list(
            Ingredient.objects.select_for_update()
            .filter(pk__in=sorted(totals.keys()), cafe=order.cafe)
            .order_by("id")
        )
        transactions = []
        for ingredient in locked_ingredients:
            qty = totals[ingredient.pk]
            if qty == 0:
                continue
            ingredient.current_stock += qty
            ingredient.save(update_fields=["current_stock", "updated_at"])
            transactions.append(
                InventoryTransaction(
                    cafe=order.cafe,
                    ingredient=ingredient,
                    transaction_type=InventoryTransaction.TransactionType.ORDER_RETURN,
                    quantity_delta=qty,
                    balance_after=ingredient.current_stock,
                    order=order,
                    created_by=user,
                )
            )
        if transactions:
            InventoryTransaction.objects.bulk_create(transactions)

    order.inventory_returned_at = timezone.now()


@transaction.atomic
def advance_cafe_order_status(
    *, order: CafeOrder, new_status: str, user=None
) -> CafeOrder:
    """The cafe moves one order forward; skipping a step is refused."""
    order = CafeOrder.objects.select_for_update().get(pk=order.pk)
    if new_status not in CAFE_ORDER_STATUS_TRANSITIONS[order.status]:
        raise ValidationError("تغییر وضعیت از وضعیت فعلی سفارش مجاز نیست.")

    if new_status == CafeOrder.Status.PREPARING:
        invoice = (
            CafeInvoice.objects.select_for_update().filter(order=order).first()
        )
        if invoice is None:
            accept_cafe_order(order=order, user=user)
        else:
            _ensure_invoice_items_for_order(invoice, order)
        _deduct_order_inventory(order=order, user=user)
    elif new_status == CafeOrder.Status.CANCELLED:
        invoice = (
            CafeInvoice.objects.select_for_update().filter(order=order).first()
        )
        if order.status == CafeOrder.Status.SERVED and (
            order.payment_status == CafeOrder.PaymentStatus.PAID
            or (invoice is not None and invoice.status == CafeInvoice.Status.PAID)
        ):
            raise ValidationError(
                "سفارش سروشده پرداخت‌شده قابل ابطال نیست؛ از مرجوعی فاکتور استفاده کنید."
            )
        if invoice is not None and invoice.status != CafeInvoice.Status.CANCELLED:
            void_cafe_invoice(invoice=invoice, user=user, reason="لغو سفارش")
            order.refresh_from_db(
                fields=["inventory_deducted_at", "inventory_returned_at"]
            )
        order.payment_status = CafeOrder.PaymentStatus.UNPAID
        _return_order_inventory(order=order, user=user)

    order.status = new_status
    update_fields = [
        "status",
        "inventory_deducted_at",
        "inventory_returned_at",
        "updated_at",
    ]
    if order.shift_id is None and user is not None:
        open_shift = _user_open_shift(order.cafe, user, lock=False)
        if open_shift is not None:
            order.shift = open_shift
            update_fields.append("shift")
    order.save(update_fields=update_fields)
    return order


def _ensure_invoice_items_for_order(invoice: CafeInvoice, order: CafeOrder) -> None:
    """Snapshot order lines into invoice items once; later menu changes stay out."""
    if invoice.items.exists():
        return
    order_items = list(
        order.items.select_related("cafe_product").prefetch_related("addons__addon")
    )
    for order_item in order_items:
        invoice_item = CafeInvoiceItem.objects.create(
            invoice=invoice,
            order_item=order_item,
            cafe_product=order_item.cafe_product,
            product_title=order_item.product_title,
            unit_price=order_item.unit_price,
            quantity=order_item.quantity,
            recipe_version=order_item.cafe_product.recipe_version,
            total_price=order_item.total_price,
            notes=order_item.notes,
        )
        CafeInvoiceItemAddon.objects.bulk_create(
            [
                CafeInvoiceItemAddon(
                    invoice_item=invoice_item,
                    addon=item_addon.addon,
                    addon_title=item_addon.addon_title,
                    price=item_addon.price,
                    recipe_version=item_addon.addon.recipe_version,
                )
                for item_addon in order_item.addons.all()
            ]
        )
    if order_items:
        _recalculate_invoice_totals(invoice)


@transaction.atomic
def accept_cafe_order(*, order: CafeOrder, user=None) -> CafeInvoice:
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

    open_shift = _user_open_shift(order.cafe, user, lock=False)
    if order.shift_id is None and open_shift is not None:
        order.shift = open_shift
        order.save(update_fields=["shift", "updated_at"])

    invoice = CafeInvoice.objects.select_for_update().filter(order=order).first()
    if invoice is None:
        invoice = CafeInvoice.objects.create(
            cafe=order.cafe,
            order=order,
            shift=open_shift,
            invoice_number=f"TEMP-{uuid4().hex[:24]}",
            status=CafeInvoice.Status.PENDING_PAYMENT,
            subtotal=order.subtotal,
            total_price=order.total_price,
            created_by=user,
        )
        invoice.invoice_number = f"RIN-{invoice.pk:07d}"
        invoice.save(update_fields=["invoice_number", "updated_at"])
    elif invoice.shift_id is None and open_shift is not None:
        invoice.shift = open_shift
        invoice.save(update_fields=["shift", "updated_at"])
    _ensure_invoice_items_for_order(invoice, order)
    return invoice


@transaction.atomic
def set_cafe_order_payment(
    *, order: CafeOrder, paid: bool, user=None, payment_method: str = None
) -> CafeOrder:
    """Record cash/card payment; attach the invoice to the user's open shift if any."""
    order = CafeOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in {
        CafeOrder.Status.PENDING_APPROVAL,
        CafeOrder.Status.CANCELLED,
        CafeOrder.Status.REJECTED,
    }:
        raise ValidationError("این سفارش هنوز تأیید نشده یا قابل پرداخت نیست.")
    if payment_method and payment_method not in CafeInvoice.PaymentMethod.values:
        raise ValidationError({"payment_method": "روش پرداخت معتبر نیست."})
    resolved_payment_method = payment_method or CafeInvoice.PaymentMethod.CASH
    if paid:
        _ensure_payment_method_enabled(order.cafe, resolved_payment_method)
    invoice = CafeInvoice.objects.select_for_update().filter(order=order).first()
    if invoice is None:
        # Backfill invoices for orders created before the approval/invoice workflow.
        invoice = accept_cafe_order(order=order, user=user)
    if invoice.status == CafeInvoice.Status.CANCELLED:
        raise ValidationError("این فاکتور لغو شده و قابل تغییر نیست.")
    open_shift_candidate = (
        _user_open_shift(order.cafe, user, lock=False) if paid else None
    )
    locked_shifts = _lock_shifts(
        invoice.shift_id,
        open_shift_candidate.pk if open_shift_candidate is not None else None,
    )
    target_shift = None
    if open_shift_candidate is not None:
        locked_target = locked_shifts.get(open_shift_candidate.pk)
        if locked_target is not None and locked_target.status == CafeShift.Status.OPEN:
            target_shift = locked_target
    if invoice.shift_id:
        current_shift = locked_shifts.get(invoice.shift_id)
        if current_shift is None or current_shift.status != CafeShift.Status.OPEN:
            # Paid invoices in a closed shift are immutable. An unpaid invoice
            # left over from a closed shift may only be settled in a new open shift.
            if (
                not paid
                or invoice.status == CafeInvoice.Status.PAID
                or target_shift is None
            ):
                raise ValidationError(
                    "این فاکتور در شیفت بسته‌شده ثبت شده و قابل تغییر نیست."
                )
    if invoice.refunds.exists():
        raise ValidationError("برای فاکتور دارای مرجوعی، تغییر وضعیت پرداخت مجاز نیست.")
    _ensure_invoice_items_for_order(invoice, order)
    order.payment_status = (
        CafeOrder.PaymentStatus.PAID if paid else CafeOrder.PaymentStatus.UNPAID
    )
    order_update_fields = ["payment_status", "updated_at"]
    invoice.status = (
        CafeInvoice.Status.PAID if paid else CafeInvoice.Status.PENDING_PAYMENT
    )
    if paid:
        invoice.paid_at = timezone.now()
        invoice.payment_method = resolved_payment_method
        invoice.shift = target_shift
        if target_shift is not None and order.shift_id is None:
            order.shift = target_shift
            order_update_fields.append("shift")
    else:
        invoice.paid_at = None
    order.save(update_fields=order_update_fields)
    invoice.save(
        update_fields=["status", "payment_method", "paid_at", "shift", "updated_at"]
    )
    return order


def _money(value) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _recalculate_invoice_totals(invoice: CafeInvoice, *, save: bool = True) -> CafeInvoice:
    """Compute subtotal, discount and total on the server from invoice lines."""
    subtotal = sum(
        (item.total_price for item in invoice.items.all()), Decimal("0.00")
    )
    subtotal = _money(subtotal)
    discount_type = invoice.discount_type or CafeInvoice.DiscountType.NONE
    discount_value = invoice.discount_value or Decimal("0.00")
    if discount_value < 0:
        raise ValidationError({"discount_value": "مقدار تخفیف نمی‌تواند منفی باشد."})
    if discount_type == CafeInvoice.DiscountType.PERCENT:
        if discount_value > Decimal("100"):
            raise ValidationError({"discount_value": "درصد تخفیف باید بین ۰ تا ۱۰۰ باشد."})
        discount_total = _money(subtotal * discount_value / Decimal("100"))
    elif discount_type == CafeInvoice.DiscountType.AMOUNT:
        if discount_value > subtotal:
            raise ValidationError(
                {"discount_value": "مبلغ تخفیف نمی‌تواند از جمع ردیف‌ها بیشتر باشد."}
            )
        discount_total = _money(discount_value)
    else:
        discount_total = Decimal("0.00")
    after_discount = _money(subtotal - discount_total)
    tax_rate = getattr(invoice.cafe, "tax_rate", Decimal("0.00")) or Decimal("0.00")
    if tax_rate and tax_rate > 0 and after_discount > 0:
        # Prices are tax-inclusive: tax is the embedded share of the net amount.
        tax_total = _money(after_discount * tax_rate / (Decimal("100") + tax_rate))
    else:
        tax_total = Decimal("0.00")
    invoice.subtotal = subtotal
    invoice.discount_total = discount_total
    invoice.tax_total = tax_total
    invoice.total_price = after_discount
    if save:
        invoice.save(
            update_fields=[
                "subtotal",
                "discount_total",
                "tax_total",
                "total_price",
                "updated_at",
            ]
        )
    return invoice


def _lock_invoice(invoice: CafeInvoice) -> CafeInvoice:
    # Only lock the invoice row; nullable outer joins cannot be locked.
    return (
        CafeInvoice.objects.select_for_update(of=("self",))
        .select_related("cafe", "order", "shift")
        .get(pk=invoice.pk)
    )


def _lock_shifts(*shift_ids):
    """Lock all given shifts in ascending pk order to avoid lock-order cycles."""
    ids = sorted({pk for pk in shift_ids if pk})
    if not ids:
        return {}
    return {
        shift.pk: shift
        for shift in CafeShift.objects.select_for_update()
        .filter(pk__in=ids)
        .order_by("pk")
    }


def _ensure_invoice_editable(invoice: CafeInvoice) -> None:
    if invoice.status != CafeInvoice.Status.PENDING_PAYMENT:
        raise ValidationError("فقط فاکتور در انتظار پرداخت قابل ویرایش است.")
    if invoice.shift_id:
        shift = CafeShift.objects.select_for_update().get(pk=invoice.shift_id)
        if shift.status != CafeShift.Status.OPEN:
            raise ValidationError(
                "این فاکتور در شیفت بسته‌شده ثبت شده و قابل تغییر نیست."
            )


def _ensure_manual_invoice(invoice: CafeInvoice) -> None:
    if invoice.order_id is not None:
        raise ValidationError(
            "اقلام فاکتور سفارش مهمان از خود سفارش گرفته می‌شود و قابل ویرایش نیست."
        )


def _user_open_shift(cafe: Cafe, user, *, lock: bool = False):
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    queryset = CafeShift.objects.filter(
        cafe=cafe, cashier=user, status=CafeShift.Status.OPEN
    )
    if lock:
        queryset = queryset.select_for_update()
    return queryset.first()


@transaction.atomic
def create_manual_cafe_invoice(
    *,
    cafe: Cafe,
    user,
    notes: str = "",
    discount_type: str = CafeInvoice.DiscountType.NONE,
    discount_value: Decimal = Decimal("0.00"),
) -> CafeInvoice:
    if discount_type not in CafeInvoice.DiscountType.values:
        raise ValidationError({"discount_type": "نوع تخفیف معتبر نیست."})
    _ensure_discounts_allowed(cafe, discount_type)
    if discount_value < 0:
        raise ValidationError({"discount_value": "مقدار تخفیف نمی‌تواند منفی باشد."})
    if (
        discount_type == CafeInvoice.DiscountType.PERCENT
        and discount_value > Decimal("100")
    ):
        raise ValidationError(
            {"discount_value": "درصد تخفیف باید بین ۰ تا ۱۰۰ باشد."}
        )
    if discount_type == CafeInvoice.DiscountType.NONE and discount_value != 0:
        raise ValidationError(
            {"discount_value": "برای بدون تخفیف، مقدار تخفیف باید صفر باشد."}
        )
    open_shift = _user_open_shift(cafe, user, lock=False)
    invoice = CafeInvoice.objects.create(
        cafe=cafe,
        order=None,
        shift=open_shift,
        invoice_number=f"TEMP-{uuid4().hex[:24]}",
        status=CafeInvoice.Status.PENDING_PAYMENT,
        discount_type=discount_type,
        discount_value=discount_value,
        notes=notes,
        created_by=user,
    )
    invoice.invoice_number = f"RIN-{invoice.pk:07d}"
    invoice.save(update_fields=["invoice_number", "updated_at"])
    return invoice


@transaction.atomic
def update_cafe_invoice(
    *,
    invoice: CafeInvoice,
    user=None,
    notes=None,
    discount_type=None,
    discount_value=None,
) -> CafeInvoice:
    invoice = _lock_invoice(invoice)
    _ensure_invoice_editable(invoice)
    if invoice.order_id is not None and (
        discount_type is not None or discount_value is not None
    ):
        raise ValidationError("تخفیف فاکتور سفارش مهمان قابل ویرایش نیست.")
    if notes is not None:
        invoice.notes = notes
    if discount_type is not None:
        if discount_type not in CafeInvoice.DiscountType.values:
            raise ValidationError({"discount_type": "نوع تخفیف معتبر نیست."})
        if (
            discount_type == CafeInvoice.DiscountType.NONE
            and discount_value is None
        ):
            invoice.discount_value = Decimal("0.00")
        invoice.discount_type = discount_type
    if discount_value is not None:
        if discount_value < 0:
            raise ValidationError(
                {"discount_value": "مقدار تخفیف نمی‌تواند منفی باشد."}
            )
        invoice.discount_value = discount_value
    if (
        invoice.discount_type == CafeInvoice.DiscountType.NONE
        and invoice.discount_value != 0
    ):
        raise ValidationError(
            {"discount_value": "برای بدون تخفیف، مقدار تخفیف باید صفر باشد."}
        )
    _ensure_discounts_allowed(invoice.cafe, invoice.discount_type)
    _recalculate_invoice_totals(invoice, save=False)
    invoice.save(
        update_fields=[
            "notes",
            "discount_type",
            "discount_value",
            "subtotal",
            "discount_total",
            "tax_total",
            "total_price",
            "updated_at",
        ]
    )
    return invoice


@transaction.atomic
def add_cafe_invoice_item(
    *,
    invoice: CafeInvoice,
    product_id: int,
    quantity: int,
    addon_ids=(),
    notes: str = "",
) -> CafeInvoiceItem:
    invoice = _lock_invoice(invoice)
    _ensure_invoice_editable(invoice)
    _ensure_manual_invoice(invoice)
    _ensure_item_quantity(quantity)
    product = _menu_product(invoice.cafe, product_id)
    addons = _chosen_addons(product, addon_ids)
    unit_price = _money(_unit_price(product, addons))
    total_price = _money(unit_price * quantity)
    item = CafeInvoiceItem.objects.create(
        invoice=invoice,
        cafe_product=product,
        product_title=product.name,
        unit_price=unit_price,
        quantity=quantity,
        recipe_version=product.recipe_version,
        total_price=total_price,
        notes=notes,
    )
    CafeInvoiceItemAddon.objects.bulk_create(
        [
            CafeInvoiceItemAddon(
                invoice_item=item,
                addon=addon,
                addon_title=addon.name,
                price=addon.price,
                recipe_version=addon.recipe_version,
            )
            for addon in addons
        ]
    )
    _recalculate_invoice_totals(invoice)
    return item


@transaction.atomic
def update_cafe_invoice_item(
    *,
    invoice: CafeInvoice,
    item_id: int,
    quantity=None,
    notes=None,
) -> CafeInvoiceItem:
    invoice = _lock_invoice(invoice)
    _ensure_invoice_editable(invoice)
    _ensure_manual_invoice(invoice)
    item = invoice.items.filter(pk=item_id).first()
    if item is None:
        raise ValidationError("این ردیف در فاکتور پیدا نشد.")
    if quantity is not None:
        _ensure_item_quantity(quantity)
        item.quantity = quantity
        item.total_price = _money(item.unit_price * quantity)
    if notes is not None:
        item.notes = notes
    item.save(update_fields=["quantity", "total_price", "notes", "updated_at"])
    _recalculate_invoice_totals(invoice)
    return item


@transaction.atomic
def remove_cafe_invoice_item(*, invoice: CafeInvoice, item_id: int) -> None:
    invoice = _lock_invoice(invoice)
    _ensure_invoice_editable(invoice)
    _ensure_manual_invoice(invoice)
    deleted, _ = invoice.items.filter(pk=item_id).delete()
    if not deleted:
        raise ValidationError("این ردیف در فاکتور پیدا نشد.")
    _recalculate_invoice_totals(invoice)


def _deduct_invoice_inventory(*, invoice: CafeInvoice, user=None) -> None:
    """Deduct recipe ingredients for a manual invoice once and snapshot them."""
    if invoice.inventory_deducted_at is not None:
        return
    items = list(
        invoice.items.select_related("cafe_product").prefetch_related(
            "cafe_product__recipe_items",
            "addons__addon__recipe_items",
        )
    )
    # Collect ingredient ids first, then lock them so unit_cost is frozen from
    # the locked ingredient's weighted average.
    ingredient_ids: set[int] = set()
    item_totals_map: dict = {}
    for item in items:
        item_totals = _invoice_item_recipe_totals(item)
        item_totals_map[item] = item_totals
        for ingredient_id, qty in item_totals.items():
            if qty > 0:
                ingredient_ids.add(ingredient_id)
    locked_ingredients = []
    locked_map = {}
    if ingredient_ids:
        locked_ingredients = list(
            Ingredient.objects.select_for_update()
            .filter(pk__in=sorted(ingredient_ids), cafe=invoice.cafe)
            .order_by("id")
        )
        locked_map = {ing.pk: ing for ing in locked_ingredients}
    totals: dict[int, Decimal] = {}
    for item in items:
        item_totals = item_totals_map.get(item, {})
        for ingredient_id, qty in item_totals.items():
            if qty <= 0:
                continue
            ingredient = locked_map.get(ingredient_id)
            unit_cost = (
                ingredient.average_cost if ingredient is not None else Decimal("0.0000")
            )
            CafeInvoiceItemIngredient.objects.update_or_create(
                invoice_item=item,
                ingredient_id=ingredient_id,
                defaults={"quantity": qty, "unit_cost": unit_cost},
            )
            totals[ingredient_id] = (
                totals.get(ingredient_id, Decimal("0.000")) + qty
            )
    if totals:
        if not locked_ingredients:
            locked_ingredients = list(
                Ingredient.objects.select_for_update()
                .filter(pk__in=sorted(totals.keys()), cafe=invoice.cafe)
                .order_by("id")
            )
        _ensure_stock_sufficient(
            cafe=invoice.cafe,
            required=totals,
            locked_ingredients=locked_ingredients,
        )
        transactions = []
        for ingredient in locked_ingredients:
            qty = totals.get(ingredient.pk, Decimal("0.000"))
            if qty == 0:
                continue
            ingredient.current_stock -= qty
            ingredient.save(update_fields=["current_stock", "updated_at"])
            transactions.append(
                InventoryTransaction(
                    cafe=invoice.cafe,
                    ingredient=ingredient,
                    transaction_type=InventoryTransaction.TransactionType.INVOICE_DEDUCTION,
                    quantity_delta=-qty,
                    balance_after=ingredient.current_stock,
                    invoice=invoice,
                    notes=f"کسر فروش فاکتور {invoice.invoice_number}",
                    created_by=user,
                )
            )
        if transactions:
            InventoryTransaction.objects.bulk_create(transactions)
    invoice.inventory_deducted_at = timezone.now()
    invoice.save(update_fields=["inventory_deducted_at", "updated_at"])
    if invoice.status == CafeInvoice.Status.PAID:
        from apps.finance.services import post_invoice_cogs

        post_invoice_cogs(invoice)


@transaction.atomic
def checkout_cafe_invoice(
    *, invoice: CafeInvoice, user, payment_method=None
) -> CafeInvoice:
    """Atomically finalize a sale, record payment and deduct manual-invoice stock."""
    # Canonical lock order: order -> invoice -> shift.
    order = None
    if invoice.order_id:
        order = CafeOrder.objects.select_for_update().get(pk=invoice.order_id)
    invoice = _lock_invoice(invoice)
    if payment_method and payment_method not in CafeInvoice.PaymentMethod.values:
        raise ValidationError({"payment_method": "روش پرداخت معتبر نیست."})
    resolved_payment_method = payment_method or CafeInvoice.PaymentMethod.CASH
    _ensure_payment_method_enabled(invoice.cafe, resolved_payment_method)
    if invoice.status == CafeInvoice.Status.CANCELLED:
        raise ValidationError("فاکتور لغوشده قابل پرداخت نیست.")
    if invoice.status == CafeInvoice.Status.PAID:
        raise ValidationError("این فاکتور قبلاً پرداخت شده است.")

    if order is not None:
        if order.status in {
            CafeOrder.Status.PENDING_APPROVAL,
            CafeOrder.Status.CANCELLED,
            CafeOrder.Status.REJECTED,
        }:
            raise ValidationError("این سفارش قابل پرداخت نیست.")
        _ensure_invoice_items_for_order(invoice, order)
    elif not invoice.items.exists():
        raise ValidationError("فاکتور هیچ ردیفی ندارد.")

    open_shift_candidate = _user_open_shift(invoice.cafe, user, lock=False)
    locked_shifts = _lock_shifts(
        invoice.shift_id,
        open_shift_candidate.pk if open_shift_candidate is not None else None,
    )
    open_shift = None
    if open_shift_candidate is not None:
        target_shift = locked_shifts.get(open_shift_candidate.pk)
        if target_shift is not None and target_shift.status == CafeShift.Status.OPEN:
            open_shift = target_shift
    if invoice.shift_id:
        current_shift = locked_shifts.get(invoice.shift_id)
        if current_shift is None or current_shift.status != CafeShift.Status.OPEN:
            # An unpaid invoice left over from a closed shift can only be settled
            # in a new open shift, where it belongs to that new shift.
            if open_shift is None:
                raise ValidationError(
                    "این فاکتور در شیفت بسته‌شده ثبت شده و قابل تغییر نیست."
                )

    _recalculate_invoice_totals(invoice)
    if order is None:
        _deduct_invoice_inventory(invoice=invoice, user=user)

    invoice.status = CafeInvoice.Status.PAID
    invoice.payment_method = resolved_payment_method
    invoice.paid_at = timezone.now()
    invoice.shift = open_shift
    invoice.save(
        update_fields=[
            "status",
            "payment_method",
            "paid_at",
            "shift",
            "subtotal",
            "discount_total",
            "tax_total",
            "total_price",
            "inventory_deducted_at",
            "updated_at",
        ]
    )
    if order is not None:
        order.payment_status = CafeOrder.PaymentStatus.PAID
        order.save(update_fields=["payment_status", "updated_at"])
    return invoice


def _refund_returned_for_item_ingredient(item_id: int, ingredient_id: int) -> Decimal:
    total = InventoryTransaction.objects.filter(
        invoice_item_id=item_id,
        ingredient_id=ingredient_id,
        transaction_type=InventoryTransaction.TransactionType.REFUND_RETURN,
    ).aggregate(total=Sum("quantity_delta"))["total"]
    return total or Decimal("0.000")


def _return_refund_inventory(*, invoice: CafeInvoice, refund: CafeInvoiceRefund, parsed, user) -> None:
    if invoice.inventory_deducted_at is None:
        # Nothing was deducted yet (for example, a refund before preparation).
        return
    operations = []
    for item, qty, _amount in parsed:
        remaining_before = item.quantity - item.refunded_quantity
        pre_refund_qty = (
            CafeInvoiceRefundItem.objects.filter(
                invoice_item=item,
                refund__invoice=invoice,
                refund__created_at__lt=invoice.inventory_deducted_at,
            ).aggregate(total=Sum("quantity"))["total"]
            or 0
        )
        deducted_quantity = item.quantity - pre_refund_qty
        snapshots = list(
            CafeInvoiceItemIngredient.objects.filter(invoice_item=item).select_related(
                "ingredient"
            )
        )
        for snapshot in snapshots:
            if qty >= remaining_before:
                already = _refund_returned_for_item_ingredient(item.pk, snapshot.ingredient_id)
                returnable = (
                    snapshot.quantity * Decimal(deducted_quantity) / Decimal(item.quantity)
                ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
                return_qty = max(returnable - already, Decimal("0.000"))
            else:
                return_qty = (
                    snapshot.quantity * Decimal(qty) / Decimal(item.quantity)
                ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            if return_qty > 0:
                operations.append((item, snapshot.ingredient_id, return_qty))
    if not operations:
        return
    ingredient_ids = sorted({op[1] for op in operations})
    locked = {
        ingredient.pk: ingredient
        for ingredient in Ingredient.objects.select_for_update()
        .filter(pk__in=ingredient_ids, cafe=invoice.cafe)
        .order_by("id")
    }
    for item, ingredient_id, return_qty in operations:
        ingredient = locked.get(ingredient_id)
        if ingredient is None:
            continue
        ingredient.current_stock += return_qty
        ingredient.save(update_fields=["current_stock", "updated_at"])
        InventoryTransaction.objects.create(
            cafe=invoice.cafe,
            ingredient=ingredient,
            transaction_type=InventoryTransaction.TransactionType.REFUND_RETURN,
            quantity_delta=return_qty,
            balance_after=ingredient.current_stock,
            order=invoice.order,
            invoice=invoice,
            invoice_item=item,
            refund=refund,
            notes=f"بازگشت مرجوعی فاکتور {invoice.invoice_number}",
            created_by=user,
        )


def _return_invoice_inventory_remaining(*, invoice: CafeInvoice, user) -> None:
    if invoice.inventory_deducted_at is None or invoice.inventory_returned_at is not None:
        return
    deductions = (
        InventoryTransaction.objects.filter(
            invoice=invoice,
            transaction_type=InventoryTransaction.TransactionType.INVOICE_DEDUCTION,
        )
        .values("ingredient_id")
        .annotate(total=Sum("quantity_delta"))
    )
    returns = (
        InventoryTransaction.objects.filter(
            invoice=invoice,
            transaction_type=InventoryTransaction.TransactionType.REFUND_RETURN,
        )
        .values("ingredient_id")
        .annotate(total=Sum("quantity_delta"))
    )
    returned_map = {
        row["ingredient_id"]: row["total"] or Decimal("0.000") for row in returns
    }
    totals = {}
    for row in deductions:
        deducted = -(row["total"] or Decimal("0.000"))
        remaining = deducted - returned_map.get(row["ingredient_id"], Decimal("0.000"))
        if remaining > 0:
            totals[row["ingredient_id"]] = remaining
    if totals:
        locked_ingredients = list(
            Ingredient.objects.select_for_update()
            .filter(pk__in=sorted(totals.keys()), cafe=invoice.cafe)
            .order_by("id")
        )
        for ingredient in locked_ingredients:
            qty = totals[ingredient.pk]
            ingredient.current_stock += qty
            ingredient.save(update_fields=["current_stock", "updated_at"])
            InventoryTransaction.objects.create(
                cafe=invoice.cafe,
                ingredient=ingredient,
                transaction_type=InventoryTransaction.TransactionType.REFUND_RETURN,
                quantity_delta=qty,
                balance_after=ingredient.current_stock,
                order=invoice.order,
                invoice=invoice,
                notes=f"بازگشت ابطال فاکتور {invoice.invoice_number}",
                created_by=user,
            )
    invoice.inventory_returned_at = timezone.now()
    invoice.save(update_fields=["inventory_returned_at", "updated_at"])


@transaction.atomic
def void_cafe_invoice(*, invoice: CafeInvoice, user, reason: str = "") -> CafeInvoice:
    # Canonical lock order: order -> invoice -> shift.
    order = None
    if invoice.order_id:
        order = CafeOrder.objects.select_for_update().get(pk=invoice.order_id)
    invoice = _lock_invoice(invoice)
    if invoice.status == CafeInvoice.Status.CANCELLED:
        raise ValidationError("این فاکتور قبلاً ابطال شده است.")
    if invoice.shift_id:
        shift = _lock_shifts(invoice.shift_id).get(invoice.shift_id)
        if shift is None or shift.status != CafeShift.Status.OPEN:
            # Paid invoices in a closed shift are immutable; an unpaid invoice
            # never contributed to that shift's totals and may still be voided.
            if invoice.status == CafeInvoice.Status.PAID:
                raise ValidationError(
                    "این فاکتور در شیفت بسته‌شده ثبت شده و قابل ابطال نیست."
                )
    if invoice.refunds.exists():
        raise ValidationError("فاکتور دارای مرجوعی قابل ابطال نیست.")

    if order is not None:
        if order.status == CafeOrder.Status.SERVED and (
            order.payment_status == CafeOrder.PaymentStatus.PAID
            or invoice.status == CafeInvoice.Status.PAID
        ):
            raise ValidationError(
                "سفارش سروشده پرداخت‌شده قابل ابطال نیست؛ از مرجوعی فاکتور استفاده کنید."
            )
        if order.status == CafeOrder.Status.REJECTED:
            raise ValidationError("این سفارش قبلاً رد شده است.")

    was_paid = invoice.status == CafeInvoice.Status.PAID
    invoice.status = CafeInvoice.Status.CANCELLED
    invoice.cancelled_at = timezone.now()
    invoice.cancelled_by = user
    invoice.cancel_reason = reason.strip()
    invoice.paid_at = None
    invoice.save(
        update_fields=[
            "status",
            "cancelled_at",
            "cancelled_by",
            "cancel_reason",
            "paid_at",
            "updated_at",
        ]
    )

    if order is not None:
        if order.status != CafeOrder.Status.CANCELLED:
            order.status = CafeOrder.Status.CANCELLED
        order.payment_status = CafeOrder.PaymentStatus.UNPAID
        order.save(update_fields=["status", "payment_status", "updated_at"])
        _return_order_inventory(order=order, user=user)
        order.save(update_fields=["inventory_returned_at", "updated_at"])
        if order.inventory_deducted_at is not None and invoice.inventory_returned_at is None:
            invoice.inventory_returned_at = timezone.now()
            invoice.save(update_fields=["inventory_returned_at", "updated_at"])
    elif was_paid:
        _return_invoice_inventory_remaining(invoice=invoice, user=user)
    if was_paid:
        from apps.finance.services import post_void_cogs

        post_void_cogs(invoice=invoice, user=user, reason=reason)
    return invoice


@transaction.atomic
def refund_cafe_invoice(
    *, invoice: CafeInvoice, user, items, reason: str = "", payment_method=None
) -> CafeInvoiceRefund:
    invoice = _lock_invoice(invoice)
    if invoice.status != CafeInvoice.Status.PAID:
        raise ValidationError("فقط فاکتور پرداخت‌شده قابل مرجوعی است.")
    if invoice.shift_id is not None:
        shift = CafeShift.objects.select_for_update().get(pk=invoice.shift_id)
        if shift.status != CafeShift.Status.OPEN:
            raise ValidationError(
                "مرجوعی فقط برای فاکتور متصل به شیفت باز مجاز است."
            )
    if payment_method and payment_method not in CafeInvoice.PaymentMethod.values:
        raise ValidationError({"payment_method": "روش پرداخت معتبر نیست."})
    if not items:
        raise ValidationError({"items": "حداقل یک ردیف برای مرجوعی انتخاب کنید."})

    invoice_items = {
        item.pk: item
        for item in invoice.items.select_related("cafe_product").prefetch_related(
            "addons__addon"
        )
    }
    parsed = []
    seen = set()
    for row in items:
        item_id = row.get("invoice_item_id") or row.get("invoice_item")
        quantity = row.get("quantity")
        if item_id is None or quantity is None:
            raise ValidationError({"items": "ردیف مرجوعی باید شناسه ردیف و تعداد داشته باشد."})
        try:
            item_id = int(item_id)
            quantity = int(quantity)
        except (TypeError, ValueError):
            raise ValidationError({"items": "شناسه ردیف و تعداد مرجوعی باید عدد صحیح باشند."})
        if item_id in seen:
            raise ValidationError({"items": "یک ردیف را نمی‌توان دو بار در یک مرجوعی آورد."})
        item = invoice_items.get(item_id)
        if item is None:
            raise ValidationError({"items": "ردیف انتخاب‌شده متعلق به این فاکتور نیست."})
        if quantity < 1:
            raise ValidationError({"items": "تعداد مرجوعی باید حداقل ۱ باشد."})
        remaining = item.quantity - item.refunded_quantity
        if quantity > remaining:
            raise ValidationError(
                {"items": f"تعداد مرجوعی «{item.product_title}» بیشتر از تعداد باقی‌مانده است."}
            )
        parsed.append((item, quantity))
        seen.add(item_id)

    existing_total = (
        invoice.refunds.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )
    remaining_paid = max(invoice.total_price - existing_total, Decimal("0.00"))
    net_ratio = (
        invoice.total_price / invoice.subtotal
        if invoice.subtotal > 0
        else Decimal("1")
    )
    line_rows = []
    total = Decimal("0.00")
    refunded_map = {item.pk: quantity for item, quantity in parsed}
    for item, quantity in parsed:
        raw = item.total_price * Decimal(quantity) / Decimal(item.quantity)
        amount = _money(raw * net_ratio)
        line_rows.append([item, quantity, amount])
        total += amount
    all_full = all(
        item.refunded_quantity + refunded_map.get(item.pk, 0) >= item.quantity
        for item in invoice_items.values()
    )
    if all_full and invoice_items:
        total = remaining_paid
    elif total > remaining_paid:
        total = remaining_paid
    if line_rows:
        diff = total - sum(row[2] for row in line_rows)
        if diff != 0:
            row = line_rows[-1]
            row[2] = max(row[2] + diff, Decimal("0.00"))

    refund = CafeInvoiceRefund.objects.create(
        invoice=invoice,
        shift=invoice.shift,
        payment_method=payment_method or invoice.payment_method,
        amount=_money(total),
        reason=reason.strip(),
        created_by=user,
    )
    for item, quantity, amount in line_rows:
        CafeInvoiceRefundItem.objects.create(
            refund=refund,
            invoice_item=item,
            quantity=quantity,
            amount=_money(amount),
        )
    _return_refund_inventory(
        invoice=invoice,
        refund=refund,
        parsed=[(item, quantity, amount) for item, quantity, amount in line_rows],
        user=user,
    )
    for item, quantity, _amount in line_rows:
        item.refunded_quantity += quantity
        item.save(update_fields=["refunded_quantity", "updated_at"])
    from apps.finance.services import post_refund_cogs

    post_refund_cogs(refund)
    return refund


def run_idempotent(*, cafe: Cafe, key, action: str, user, callback):
    """Run callback once per optional Idempotency-Key and replay its response."""
    if key is None:
        return (*callback(), False)
    key = str(key).strip()
    if not key:
        return (*callback(), False)
    if len(key) > 128:
        raise ValidationError({"Idempotency-Key": "طول کلید یکتایی حداکثر ۱۲۸ نویسه است."})
    with transaction.atomic():
        # Claim the key before running the callback. The unique constraint makes
        # concurrent requests with the same key wait, so only one callback runs.
        try:
            with transaction.atomic():
                record = CafeIdempotencyRecord.objects.create(
                    cafe=cafe,
                    key=key,
                    action=action,
                    user=user if getattr(user, "is_authenticated", False) else None,
                )
        except IntegrityError:
            record = (
                CafeIdempotencyRecord.objects.select_for_update()
                .filter(cafe=cafe, key=key)
                .first()
            )
            if record is None:
                raise
            if record.action != action:
                raise ValidationError(
                    {"Idempotency-Key": "این کلید یکتایی قبلاً برای عملیات دیگری استفاده شده است."}
                )
            return record.response_data, record.response_status, True
        payload, response_status = callback()
        record.response_status = response_status
        record.response_data = payload
        record.user = user if getattr(user, "is_authenticated", False) else None
        record.save(
            update_fields=["response_status", "response_data", "user", "updated_at"]
        )
        return payload, response_status, False


def _refund_breakdown(shift) -> dict:
    rows = (
        CafeInvoiceRefund.objects.filter(shift=shift)
        .values("payment_method")
        .annotate(total=Sum("amount"), count=Count("id"))
    )
    breakdown = {}
    for row in rows:
        method = row["payment_method"] or CafeInvoice.PaymentMethod.CASH
        breakdown[method] = {"total": row["total"] or Decimal("0.00"), "count": row["count"]}
    return breakdown


def shift_payment_summary(shift: CafeShift) -> dict:
    """Return net per-method totals and count of paid invoices linked to a shift."""
    rows = (
        CafeInvoice.objects.filter(shift=shift, status=CafeInvoice.Status.PAID)
        .values("payment_method")
        .annotate(total=Sum("total_price"), count=Count("id"))
    )
    breakdown = {
        method: {"total": Decimal("0.00"), "count": 0}
        for method in CafeInvoice.PaymentMethod.values
    }
    for row in rows:
        method = row["payment_method"] or CafeInvoice.PaymentMethod.CASH
        if method not in breakdown:
            breakdown[method] = {"total": Decimal("0.00"), "count": 0}
        breakdown[method]["total"] = row["total"] or Decimal("0.00")
        breakdown[method]["count"] = row["count"]
    for method, refund_row in _refund_breakdown(shift).items():
        if method not in breakdown:
            breakdown[method] = {"total": Decimal("0.00"), "count": 0}
        breakdown[method]["total"] = (
            breakdown[method]["total"] - refund_row["total"]
        )
    total_sales = sum((entry["total"] for entry in breakdown.values()), Decimal("0.00"))
    invoice_count = sum(entry["count"] for entry in breakdown.values())
    return {
        "payment_breakdown": breakdown,
        "total_sales": total_sales,
        "invoice_count": invoice_count,
        "refund_total": sum(
            (entry["total"] for entry in _refund_breakdown(shift).values()),
            Decimal("0.00"),
        ),
    }


@transaction.atomic
def open_cafe_shift(
    *, cafe: Cafe, user, opening_cash: Decimal, register_label: str = ""
) -> CafeShift:
    if opening_cash < 0:
        raise ValidationError({"opening_cash": "موجودی اولیهٔ نقدی نمی‌تواند منفی باشد."})
    # Serialize shift openings per cafe so the existence check and create are
    # atomic against a concurrent open request for the same cashier.
    Cafe.objects.select_for_update().get(pk=cafe.pk)
    if CafeShift.objects.filter(
        cafe=cafe, cashier=user, status=CafeShift.Status.OPEN
    ).exists():
        raise ValidationError("شما هم‌اکنون یک شیفت باز دارید.")
    return CafeShift.objects.create(
        cafe=cafe,
        cashier=user,
        opening_cash=opening_cash,
        register_label=register_label.strip(),
        started_at=timezone.now(),
    )


def _ensure_shift_closer_allowed(*, shift: CafeShift, user, membership) -> None:
    if membership.role == CafeEmployee.Role.MANAGER:
        return
    if shift.cashier_id == user.pk and membership.role == CafeEmployee.Role.CASHIER:
        return
    raise ValidationError("فقط صندوق‌دار همان شیفت یا مدیر کافه مجاز به این عملیات است.")


@transaction.atomic
def close_cafe_shift(
    *,
    shift: CafeShift,
    user,
    membership,
    counted_cash: Decimal,
    card_batch_total=None,
    card_reference: str = "",
    transfer_total=None,
    notes: str = "",
    declaration: str = "",
) -> CafeShift:
    shift = CafeShift.objects.select_for_update().get(pk=shift.pk)
    if shift.status != CafeShift.Status.OPEN:
        raise ValidationError("این شیفت قبلاً بسته یا نهایی شده است.")
    _ensure_shift_closer_allowed(shift=shift, user=user, membership=membership)
    if counted_cash < 0:
        raise ValidationError({"counted_cash": "مبلغ شمارش‌شده نمی‌تواند منفی باشد."})
    summary = shift_payment_summary(shift)
    cash_total = summary["payment_breakdown"][CafeInvoice.PaymentMethod.CASH]["total"]
    expected_cash = shift.opening_cash + cash_total
    shift.status = CafeShift.Status.CLOSED
    shift.closed_at = timezone.now()
    shift.closed_by = user
    shift.expected_cash = expected_cash
    shift.counted_cash = counted_cash
    shift.cash_variance = counted_cash - expected_cash
    shift.card_batch_total = card_batch_total
    shift.card_reference = card_reference.strip()
    shift.transfer_total = transfer_total
    shift.notes = notes
    shift.declaration = declaration
    shift.save(
        update_fields=[
            "status",
            "closed_at",
            "closed_by",
            "expected_cash",
            "counted_cash",
            "cash_variance",
            "card_batch_total",
            "card_reference",
            "transfer_total",
            "notes",
            "declaration",
            "updated_at",
        ]
    )
    return shift


@transaction.atomic
def finalize_cafe_shift(*, shift: CafeShift, user, membership) -> CafeShift:
    if membership.role != CafeEmployee.Role.MANAGER:
        raise ValidationError("تأیید نهایی شیفت فقط توسط مدیر کافه مجاز است.")
    shift = CafeShift.objects.select_for_update().get(pk=shift.pk)
    if shift.status != CafeShift.Status.CLOSED:
        raise ValidationError("فقط شیفت بسته‌شده قابل تأیید نهایی است.")
    shift.status = CafeShift.Status.FINALIZED
    shift.finalized_at = timezone.now()
    shift.finalized_by = user
    shift.save(update_fields=["status", "finalized_at", "finalized_by", "updated_at"])
    return shift


def deactivate_expense_category(category: ExpenseCategory) -> ExpenseCategory:
    if category.is_active:
        category.is_active = False
        category.save(update_fields=["is_active", "updated_at"])
    return category


@transaction.atomic
def void_expense(*, expense: Expense, user) -> Expense:
    expense = Expense.objects.select_for_update().get(pk=expense.pk)
    if expense.status == Expense.Status.VOIDED:
        raise ValidationError("این هزینه قبلاً ابطال شده است.")
    expense.status = Expense.Status.VOIDED
    expense.voided_at = timezone.now()
    expense.voided_by = user
    expense.save(update_fields=["status", "voided_at", "voided_by", "updated_at"])
    return expense


def _cafe_timezone(cafe):
    """Operational timezone of a cafe, falling back to the project default.

    The resolved timezone is cached on the cafe instance so one request that
    builds several reports touches the settings table only once.
    """
    if cafe is None:
        return timezone.get_current_timezone()
    cached = getattr(cafe, "_cafe_timezone_cache", None)
    if cached is not None:
        return cached
    name = (
        CafeOperationalSettings.objects.filter(cafe=cafe)
        .values_list("timezone", flat=True)
        .first()
    )
    resolved = timezone.get_current_timezone()
    if name:
        try:
            resolved = ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    try:
        cafe._cafe_timezone_cache = resolved
    except Exception:  # pragma: no cover - read-only café-like objects
        pass
    return resolved


def parse_date_range(query_params, *, default_days: int = 30, cafe=None):
    """Parse half-open [from, to) date range from query parameters."""
    today = timezone.localdate(timezone=_cafe_timezone(cafe)) if cafe is not None else timezone.localdate()
    raw_from = query_params.get("from")
    raw_to = query_params.get("to")
    errors = {}
    from_date = None
    to_date = None
    if raw_from:
        try:
            from_date = datetime.strptime(raw_from, "%Y-%m-%d").date()
        except ValueError:
            errors["from"] = "تاریخ شروع باید به شکل سال-ماه-روز باشد."
    if raw_to:
        try:
            to_date = datetime.strptime(raw_to, "%Y-%m-%d").date()
        except ValueError:
            errors["to"] = "تاریخ پایان باید به شکل سال-ماه-روز باشد."
    if errors:
        raise ValidationError(errors)
    if from_date is None and to_date is None:
        to_date = today + timedelta(days=1)
        from_date = to_date - timedelta(days=default_days)
    elif from_date is None:
        from_date = to_date - timedelta(days=default_days)
    elif to_date is None:
        to_date = from_date + timedelta(days=default_days)
    if from_date >= to_date:
        raise ValidationError({"to": "تاریخ پایان باید بعد از تاریخ شروع باشد."})
    return from_date, to_date


def _range_datetimes(from_date, to_date, cafe=None):
    tz = _cafe_timezone(cafe) if cafe is not None else timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(from_date, time.min), tz)
    end = timezone.make_aware(datetime.combine(to_date, time.min), tz)
    return start, end


def _paid_invoices_queryset(cafe, from_date, to_date):
    start, end = _range_datetimes(from_date, to_date, cafe)
    return CafeInvoice.objects.filter(
        cafe=cafe,
        status=CafeInvoice.Status.PAID,
        paid_at__gte=start,
        paid_at__lt=end,
    )


def _refund_breakdown_for_range(cafe, start, end):
    rows = (
        CafeInvoiceRefund.objects.filter(
            invoice__cafe=cafe,
            created_at__gte=start,
            created_at__lt=end,
        )
        .values("payment_method")
        .annotate(total=Sum("amount"), count=Count("id"))
    )
    breakdown = {}
    for row in rows:
        method = row["payment_method"] or CafeInvoice.PaymentMethod.CASH
        breakdown[method] = {
            "total": row["total"] or Decimal("0.00"),
            "count": row["count"],
        }
    return breakdown


def _payment_breakdown_from_invoices(invoices, refunds=None):
    breakdown = {
        method: {"total": Decimal("0.00"), "count": 0}
        for method in CafeInvoice.PaymentMethod.values
    }
    rows = (
        invoices.values("payment_method")
        .annotate(total=Sum("total_price"), count=Count("id"))
    )
    for row in rows:
        method = row["payment_method"] or CafeInvoice.PaymentMethod.CASH
        if method not in breakdown:
            breakdown[method] = {"total": Decimal("0.00"), "count": 0}
        breakdown[method]["total"] = row["total"] or Decimal("0.00")
        breakdown[method]["count"] = row["count"]
    for method, refund_row in (refunds or {}).items():
        if method not in breakdown:
            breakdown[method] = {"total": Decimal("0.00"), "count": 0}
        breakdown[method]["total"] = (
            breakdown[method]["total"] - refund_row["total"]
        )
    total = sum((entry["total"] for entry in breakdown.values()), Decimal("0.00"))
    count = sum(entry["count"] for entry in breakdown.values())
    return breakdown, total, count


def _active_expenses_queryset(cafe, from_date, to_date):
    return Expense.objects.filter(
        cafe=cafe,
        status=Expense.Status.ACTIVE,
        spent_at__gte=from_date,
        spent_at__lt=to_date,
    )


def build_dashboard_data(cafe, from_date, to_date):
    start, end = _range_datetimes(from_date, to_date, cafe)
    invoices = _paid_invoices_queryset(cafe, from_date, to_date)
    refunds = _refund_breakdown_for_range(cafe, start, end)
    breakdown, sales_total, paid_count = _payment_breakdown_from_invoices(invoices, refunds)
    pending_count = CafeInvoice.objects.filter(
        cafe=cafe, status=CafeInvoice.Status.PENDING_PAYMENT
    ).count()
    expenses_total = _active_expenses_queryset(
        cafe, from_date, to_date
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    average_ticket = (
        (sales_total / paid_count).quantize(Decimal("0.01")) if paid_count else Decimal("0.00")
    )
    low_stock = Ingredient.objects.filter(
        cafe=cafe, is_active=True, current_stock__lte=F("low_stock_threshold")
    )
    latest_invoices = (
        CafeInvoice.objects.filter(cafe=cafe)
        .select_related("order", "created_by", "cancelled_by", "shift")
        .prefetch_related("items__addons", "refunds__items")
        .order_by("-created_at", "-id")[:5]
    )
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "sales_total": sales_total,
        "paid_invoice_count": paid_count,
        "pending_invoice_count": pending_count,
        "expense_total": expenses_total,
        "net_balance": sales_total - expenses_total,
        "average_ticket": average_ticket,
        "payment_breakdown": breakdown,
        "top_products": _product_sales_rows(cafe, from_date, to_date, "quantity")[:5],
        "latest_invoices": latest_invoices,
        "low_stock_ingredients": low_stock,
    }


def _bucket_key(paid_at, group_by: str, tz=None):
    local = paid_at.astimezone(tz) if tz is not None else timezone.localtime(paid_at)
    if group_by == "week":
        start_of_week = local.date() - timedelta(days=local.weekday())
        return start_of_week.isoformat()
    if group_by == "month":
        return local.strftime("%Y-%m")
    return local.date().isoformat()


def build_sales_report(cafe, from_date, to_date, group_by: str):
    if group_by not in {"day", "week", "month"}:
        raise ValidationError({"groupBy": "مقدار گروه‌بندی باید day، week یا month باشد."})
    start, end = _range_datetimes(from_date, to_date, cafe)
    tz = _cafe_timezone(cafe)
    invoices = _paid_invoices_queryset(cafe, from_date, to_date)
    refunds = _refund_breakdown_for_range(cafe, start, end)
    breakdown, sales_total, paid_count = _payment_breakdown_from_invoices(invoices, refunds)
    buckets = {}
    rows = list(invoices.values("id", "invoice_number", "total_price", "paid_at", "payment_method"))
    for row in rows:
        key = _bucket_key(row["paid_at"], group_by, tz)
        bucket = buckets.setdefault(key, {"period": key, "revenue": Decimal("0.00"), "invoice_count": 0})
        bucket["revenue"] += row["total_price"]
        bucket["invoice_count"] += 1
    refund_rows = list(
        CafeInvoiceRefund.objects.filter(
            invoice__cafe=cafe,
            created_at__gte=start,
            created_at__lt=end,
        ).values("amount", "created_at")
    )
    for row in refund_rows:
        key = _bucket_key(row["created_at"], group_by, tz)
        bucket = buckets.setdefault(key, {"period": key, "revenue": Decimal("0.00"), "invoice_count": 0})
        bucket["revenue"] -= row["amount"]
    expenses_total = _active_expenses_queryset(
        cafe, from_date, to_date
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "group_by": group_by,
        "revenue": sales_total,
        "expense_total": expenses_total,
        "net_profit": sales_total - expenses_total,
        "invoice_count": paid_count,
        "payment_breakdown": breakdown,
        "buckets": [buckets[key] for key in sorted(buckets)],
        "invoices": rows,
    }


def _product_sales_rows(cafe, from_date, to_date, sort_by: str):
    start, end = _range_datetimes(from_date, to_date, cafe)
    row_map = {}

    def add_row(key, quantity, revenue):
        target = row_map.setdefault(
            key,
            {
                "cafe_product_id": key[0],
                "product_title": key[1],
                "quantity": 0,
                "revenue": Decimal("0.00"),
            },
        )
        target["quantity"] += quantity
        target["revenue"] += revenue

    def allocate_revenue(rows, subtotal, total):
        ratio = total / subtotal if subtotal > 0 else Decimal("1")
        allocated = [_money(row["total_price"] * ratio) for row in rows]
        diff = _money(total - sum(allocated, Decimal("0.00")))
        if allocated and diff != 0:
            allocated[-1] += diff
        return allocated

    items = list(
        CafeInvoiceItem.objects.filter(
            invoice__cafe=cafe,
            invoice__status=CafeInvoice.Status.PAID,
            invoice__paid_at__gte=start,
            invoice__paid_at__lt=end,
        ).values(
            "id",
            "invoice_id",
            "invoice__subtotal",
            "invoice__total_price",
            "cafe_product_id",
            "product_title",
            "quantity",
            "total_price",
        )
    )
    by_invoice = {}
    for row in items:
        by_invoice.setdefault(row["invoice_id"], []).append(row)
    for invoice_rows in by_invoice.values():
        allocated = allocate_revenue(
            invoice_rows,
            invoice_rows[0]["invoice__subtotal"] or Decimal("0.00"),
            invoice_rows[0]["invoice__total_price"] or Decimal("0.00"),
        )
        for row, net in zip(invoice_rows, allocated):
            add_row(
                (row["cafe_product_id"], row["product_title"]),
                row["quantity"],
                net,
            )

    # Legacy invoices created before invoice-item snapshots: read order lines.
    legacy_invoices = list(
        _paid_invoices_queryset(cafe, from_date, to_date)
        .filter(items__isnull=True)
        .values("id", "subtotal", "total_price")
    )
    if legacy_invoices:
        legacy_map = {invoice["id"]: invoice for invoice in legacy_invoices}
        legacy_rows = CafeOrderItem.objects.filter(
            order__invoice__in=list(legacy_map)
        ).values(
            "order__invoice",
            "cafe_product_id",
            "product_title",
            "quantity",
            "total_price",
        )
        legacy_groups = {}
        for row in legacy_rows:
            legacy_groups.setdefault(row["order__invoice"], []).append(row)
        for invoice_id, rows in legacy_groups.items():
            invoice = legacy_map[invoice_id]
            allocated = allocate_revenue(
                rows,
                invoice["subtotal"] or Decimal("0.00"),
                invoice["total_price"] or Decimal("0.00"),
            )
            for row, net in zip(rows, allocated):
                add_row(
                    (row["cafe_product_id"], row["product_title"]),
                    row["quantity"] or 0,
                    net,
                )

    refund_rows = (
        CafeInvoiceRefundItem.objects.filter(
            refund__invoice__cafe=cafe,
            refund__created_at__gte=start,
            refund__created_at__lt=end,
        )
        .values("invoice_item__cafe_product_id", "invoice_item__product_title")
        .annotate(quantity=Sum("quantity"), amount=Sum("amount"))
    )
    for row in refund_rows:
        key = (row["invoice_item__cafe_product_id"], row["invoice_item__product_title"])
        target = row_map.setdefault(
            key,
            {
                "cafe_product_id": key[0],
                "product_title": key[1],
                "quantity": 0,
                "revenue": Decimal("0.00"),
            },
        )
        target["quantity"] -= row["quantity"] or 0
        target["revenue"] -= row["amount"] or Decimal("0.00")
    # Keep net-negative rows (for example, a refund in this period of an older
    # sale) so the product totals stay equal to the net sales report revenue.
    result = [
        row
        for row in row_map.values()
        if row["quantity"] != 0 or row["revenue"] != 0
    ]
    if sort_by == "quantity":
        result.sort(key=lambda row: (-row["quantity"], row["product_title"]))
    else:
        result.sort(key=lambda row: (-row["revenue"], row["product_title"]))
    return result


def build_product_sales_report(cafe, from_date, to_date, sort_by: str):
    if sort_by not in {"quantity", "revenue"}:
        raise ValidationError({"sort": "مقدار مرتب‌سازی باید quantity یا revenue باشد."})
    rows = _product_sales_rows(cafe, from_date, to_date, sort_by)
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "sort": sort_by,
        "products": rows,
    }


def _item_total_cost(item: CafeInvoiceItem) -> Decimal:
    """COGS of one invoice line from its frozen ingredient snapshots."""
    total = Decimal("0.00")
    for snapshot in item.ingredient_snapshots.all():
        total += (snapshot.quantity or Decimal("0")) * (snapshot.unit_cost or Decimal("0"))
    return _money(total)


def _product_cost_map(cafe, from_date, to_date) -> dict:
    """Map (cafe_product_id, product_title) -> COGS for the date range."""
    start, end = _range_datetimes(from_date, to_date, cafe)
    invoices = _paid_invoices_queryset(cafe, from_date, to_date)
    cost_map: dict = {}
    item_cost_by_id: dict[int, Decimal] = {}
    items = list(
        CafeInvoiceItem.objects.filter(invoice__in=invoices).prefetch_related(
            "ingredient_snapshots"
        )
    )
    for item in items:
        item_cost = _item_total_cost(item)
        item_cost_by_id[item.id] = item_cost
        key = (item.cafe_product_id, item.product_title)
        cost_map[key] = cost_map.get(key, Decimal("0.00")) + item_cost

    # Subtract refunded cost (refunds created in this range), proportional to
    # refunded quantity, so COGS stays aligned with net sales revenue.
    refund_items = list(
        CafeInvoiceRefundItem.objects.filter(
            refund__invoice__cafe=cafe,
            refund__created_at__gte=start,
            refund__created_at__lt=end,
        ).select_related("invoice_item").prefetch_related(
            "invoice_item__ingredient_snapshots"
        )
    )
    for ri in refund_items:
        item = ri.invoice_item
        item_cost = item_cost_by_id.get(item.id)
        if item_cost is None:
            item_cost = _item_total_cost(item)
            item_cost_by_id[item.id] = item_cost
        if item.quantity and item.quantity > 0:
            refunded_cost = _money(
                item_cost * Decimal(ri.quantity) / Decimal(item.quantity)
            )
        else:
            refunded_cost = Decimal("0.00")
        key = (item.cafe_product_id, item.product_title)
        cost_map[key] = cost_map.get(key, Decimal("0.00")) - refunded_cost
    return cost_map


def build_profitability_report(cafe, from_date, to_date, sort_by: str = "revenue"):
    if sort_by not in {"revenue", "gross_profit"}:
        raise ValidationError(
            {"sort": "مقدار مرتب‌سازی باید revenue یا gross_profit باشد."}
        )
    start, end = _range_datetimes(from_date, to_date, cafe)
    invoices = _paid_invoices_queryset(cafe, from_date, to_date)
    refunds_qs = CafeInvoiceRefund.objects.filter(
        invoice__cafe=cafe,
        created_at__gte=start,
        created_at__lt=end,
    )
    # Revenue / discount / tax totals aligned with the sales report.
    revenue_total = Decimal("0.00")
    discount_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    for inv in invoices:
        revenue_total += inv.total_price or Decimal("0.00")
        discount_total += inv.discount_total or Decimal("0.00")
        tax_total += inv.tax_total or Decimal("0.00")
    refund_total = refunds_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    revenue_net = _money(revenue_total - refund_total)

    cost_map = _product_cost_map(cafe, from_date, to_date)
    sales_rows = _product_sales_rows(cafe, from_date, to_date, "revenue")

    products = []
    for row in sales_rows:
        key = (row["cafe_product_id"], row["product_title"])
        cost = _money(cost_map.get(key, Decimal("0.00")))
        revenue = _money(row["revenue"])
        gross_profit = _money(revenue - cost)
        if revenue != 0:
            margin = (gross_profit / revenue * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            margin = Decimal("0.00")
        products.append(
            {
                "cafe_product_id": row["cafe_product_id"],
                "product_title": row["product_title"],
                "quantity": row["quantity"],
                "revenue": revenue,
                "cost": cost,
                "gross_profit": gross_profit,
                "gross_margin_percent": margin,
            }
        )

    # Include products that have COGS but no sales row (net-negative refunds handled
    # already inside _product_sales_rows; cost-only rows are not expected).

    cogs_total = _money(sum((p["cost"] for p in products), Decimal("0.00")))
    gross_profit_total = _money(revenue_net - cogs_total)
    if revenue_net != 0:
        gross_margin_percent = (gross_profit_total / revenue_net * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        gross_margin_percent = Decimal("0.00")

    if sort_by == "gross_profit":
        products.sort(key=lambda p: (-p["gross_profit"], p["product_title"]))
    else:
        products.sort(key=lambda p: (-p["revenue"], p["product_title"]))

    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "sort": sort_by,
        "revenue": revenue_net,
        "discount_total": _money(discount_total),
        "refund_total": _money(refund_total),
        "tax_total": _money(tax_total),
        "cogs_total": cogs_total,
        "gross_profit": gross_profit_total,
        "gross_margin_percent": gross_margin_percent,
        "invoice_count": invoices.count(),
        "products": products,
    }


def build_payment_report(cafe, from_date, to_date):
    start, end = _range_datetimes(from_date, to_date, cafe)
    invoices = _paid_invoices_queryset(cafe, from_date, to_date)
    refunds = _refund_breakdown_for_range(cafe, start, end)
    breakdown, total, count = _payment_breakdown_from_invoices(invoices, refunds)
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "total": total,
        "invoice_count": count,
        "payment_breakdown": breakdown,
    }


def build_expense_report(cafe, from_date, to_date, category_id=None):
    expenses = _active_expenses_queryset(cafe, from_date, to_date)
    if category_id is not None:
        if not ExpenseCategory.objects.filter(pk=category_id, cafe=cafe).exists():
            raise ValidationError({"categoryId": "دسته هزینه انتخاب‌شده معتبر نیست."})
        expenses = expenses.filter(category_id=category_id)
    rows = (
        expenses.values("category_id", "category__name")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    categories = [
        {
            "category_id": row["category_id"],
            "category_name": row["category__name"] or "بدون دسته",
            "total": row["total"] or Decimal("0.00"),
            "count": row["count"],
        }
        for row in rows
    ]
    total = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "total": total,
        "categories": categories,
    }


def build_inventory_report(cafe, from_date, to_date):
    start, end = _range_datetimes(from_date, to_date, cafe)
    ingredients = list(
        Ingredient.objects.filter(cafe=cafe).order_by("name")
    )
    tx_rows = (
        InventoryTransaction.objects.filter(
            cafe=cafe, created_at__gte=start, created_at__lt=end
        )
        .values("ingredient_id")
        .annotate(total_in=Sum("quantity_delta", filter=Q(quantity_delta__gt=0)),
                  total_out=Sum("quantity_delta", filter=Q(quantity_delta__lt=0)))
    )
    tx_map = {row["ingredient_id"]: row for row in tx_rows}
    items = []
    for ingredient in ingredients:
        row = tx_map.get(ingredient.pk, {})
        total_in = row.get("total_in") or Decimal("0.000")
        total_out = row.get("total_out") or Decimal("0.000")
        items.append(
            {
                "ingredient_id": ingredient.pk,
                "name": ingredient.name,
                "unit": ingredient.unit,
                "current_stock": ingredient.current_stock,
                "low_stock_threshold": ingredient.low_stock_threshold,
                "average_cost": ingredient.average_cost,
                "is_low_stock": ingredient.is_low_stock,
                "is_active": ingredient.is_active,
                "total_in": total_in,
                "total_out": abs(total_out),
                "net_change": total_in + total_out,
            }
        )
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "items": items,
        "low_stock_count": sum(1 for item in items if item["is_low_stock"] and item["is_active"]),
    }


def build_shifts_report(cafe, from_date, to_date, cashier_id=None):
    start, end = _range_datetimes(from_date, to_date, cafe)
    shifts = CafeShift.objects.filter(
        cafe=cafe, started_at__gte=start, started_at__lt=end
    ).select_related("cashier")
    if cashier_id is not None:
        if not CafeEmployee.objects.filter(
            cafe=cafe, user_id=cashier_id
        ).exists():
            raise ValidationError({"cashierId": "صندوق‌دار انتخاب‌شده عضو این کافه نیست."})
        shifts = shifts.filter(cashier_id=cashier_id)
    rows = []
    totals = {
        "total_sales": Decimal("0.00"),
        "invoice_count": 0,
        "cash_variance": Decimal("0.00"),
    }
    for shift in shifts.order_by("-started_at", "-id"):
        summary = shift_payment_summary(shift)
        totals["total_sales"] += summary["total_sales"]
        totals["invoice_count"] += summary["invoice_count"]
        if shift.cash_variance is not None:
            totals["cash_variance"] += shift.cash_variance
        rows.append(
            {
                "id": shift.pk,
                "cashier_id": shift.cashier_id,
                "cashier_name": shift.cashier.get_username(),
                "status": shift.status,
                "register_label": shift.register_label,
                "opening_cash": shift.opening_cash,
                "started_at": shift.started_at,
                "closed_at": shift.closed_at,
                "expected_cash": shift.expected_cash,
                "counted_cash": shift.counted_cash,
                "cash_variance": shift.cash_variance,
                "total_sales": summary["total_sales"],
                "invoice_count": summary["invoice_count"],
                "payment_breakdown": summary["payment_breakdown"],
            }
        )
    return {
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "totals": totals,
        "shifts": rows,
    }


RECIPE_IMPORT_MAX_BYTES = 2 * 1024 * 1024
RECIPE_IMPORT_MAX_ROWS = 2000


@transaction.atomic
def import_product_recipes(*, cafe, excel_file):
    """Import/update recipe lines from an XLSX file atomically (all or nothing)."""
    from openpyxl import load_workbook

    if excel_file is None or not str(excel_file.name).lower().endswith(".xlsx"):
        raise ValidationError({"file": "فقط فایل اکسل با پسوند xlsx پشتیبانی می‌شود."})
    size = getattr(excel_file, "size", None)
    if size is not None and size > RECIPE_IMPORT_MAX_BYTES:
        raise ValidationError(
            {
                "file": (
                    "حجم فایل بیش از حد مجاز است (حداکثر "
                    f"{RECIPE_IMPORT_MAX_BYTES // (1024 * 1024)} مگابایت)."
                )
            }
        )
    try:
        workbook = load_workbook(excel_file, read_only=True, data_only=True)
    except Exception:
        raise ValidationError({"file": "فایل اکسل معتبر نیست یا خوانده نشد."})
    try:
        row_iterator = workbook.active.iter_rows(values_only=True)
        try:
            header_row = next(row_iterator)
        except StopIteration:
            header_row = None
        rows = [] if header_row is None else [header_row]
        if rows:
            for row in row_iterator:
                if len(rows) - 1 >= RECIPE_IMPORT_MAX_ROWS:
                    raise ValidationError(
                        {
                            "file": (
                                f"حداکثر {RECIPE_IMPORT_MAX_ROWS} ردیف داده در هر فایل مجاز است."
                            )
                        }
                    )
                rows.append(row)
    finally:
        workbook.close()
    if not rows:
        raise ValidationError({"file": "فایل اکسل خالی است."})

    header_aliases = {
        "product": {"نام محصول", "product", "product_name"},
        "ingredient": {
            "نام ماده اولیه",
            "ingredient",
            "ingredient_name",
        },
        "quantity": {"مقدار مصرف", "quantity"},
    }
    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    lower_header = [cell.lower() for cell in header]
    columns = {}
    for key, aliases in header_aliases.items():
        for index, label in enumerate(header):
            if label in aliases or lower_header[index] in {
                alias.lower() for alias in aliases
            }:
                columns[key] = index
                break
        if key not in columns:
            raise ValidationError(
                {
                    "file": (
                        "ستون‌های الزامی فایل: «نام محصول»، «نام ماده اولیه» و «مقدار مصرف»."
                    )
                }
            )

    products_by_name = {}
    for product in CafeProduct.objects.filter(cafe=cafe):
        products_by_name.setdefault(product.name.strip(), []).append(product)
    ingredients_by_name = {
        ingredient.name.strip(): ingredient
        for ingredient in Ingredient.objects.filter(cafe=cafe)
    }

    errors = []
    parsed = []
    seen = set()
    for row_number, row in enumerate(rows[1:], start=2):
        values = list(row) + [None] * (len(header) - len(row))
        product_name = (
            str(values[columns["product"]]).strip()
            if values[columns["product"]] is not None
            else ""
        )
        ingredient_name = (
            str(values[columns["ingredient"]]).strip()
            if values[columns["ingredient"]] is not None
            else ""
        )
        raw_quantity = values[columns["quantity"]]
        if not product_name and not ingredient_name and raw_quantity in (None, ""):
            continue
        row_errors = []
        if not product_name:
            row_errors.append("نام محصول خالی است.")
        if not ingredient_name:
            row_errors.append("نام ماده اولیه خالی است.")
        product = None
        ingredient = None
        if product_name:
            matches = products_by_name.get(product_name, [])
            if not matches:
                row_errors.append(f"محصول «{product_name}» در این کافه پیدا نشد.")
            elif len(matches) > 1:
                row_errors.append(f"نام محصول «{product_name}» تکراری است.")
            elif matches[0].status == CafeProduct.Status.ARCHIVED:
                row_errors.append(f"محصول «{product_name}» بایگانی شده است.")
            else:
                product = matches[0]
        if ingredient_name:
            ingredient = ingredients_by_name.get(ingredient_name)
            if ingredient is None:
                row_errors.append(
                    f"ماده اولیه «{ingredient_name}» در این کافه پیدا نشد."
                )
            elif not ingredient.is_active:
                row_errors.append(
                    f"ماده اولیه «{ingredient_name}» غیرفعال است."
                )
        quantity = None
        if raw_quantity in (None, ""):
            row_errors.append("مقدار مصرف خالی است.")
        elif isinstance(raw_quantity, bool):
            row_errors.append("مقدار مصرف باید عدد باشد.")
        else:
            # Excel stores numbers as binary floats; trim float noise before
            # applying the three-decimal rule (e.g. 0.30000000000000004 -> 0.3).
            if isinstance(raw_quantity, float):
                raw_quantity = round(raw_quantity, 9)
            try:
                quantity = Decimal(str(raw_quantity).strip())
            except Exception:
                row_errors.append("مقدار مصرف باید عدد باشد.")
            else:
                if quantity <= 0:
                    row_errors.append("مقدار مصرف باید بزرگ‌تر از صفر باشد.")
                elif quantity > Decimal("999999999.999"):
                    row_errors.append("مقدار مصرف بیش از حد بزرگ است.")
                elif quantity != quantity.quantize(Decimal("0.001")):
                    row_errors.append("مقدار مصرف حداکثر سه رقم اعشار دارد.")
        if product is not None and ingredient is not None:
            key = (product.pk, ingredient.pk)
            if key in seen:
                row_errors.append("این ترکیب محصول و ماده اولیه در فایل تکراری است.")
            seen.add(key)
        if row_errors:
            errors.append({"row": row_number, "message": " ".join(row_errors)})
        else:
            parsed.append((product, ingredient, quantity))

    if errors:
        raise ValidationError(
            {
                "message": "ورود فایل انجام نشد؛ خطاهای زیر را اصلاح کنید.",
                "errors": [
                    f"ردیف {item['row']}: {item['message']}" for item in errors
                ],
            }
        )
    if not parsed:
        raise ValidationError({"file": "فایل هیچ ردیفی برای ورود ندارد."})

    created = 0
    updated = 0
    unchanged = 0
    touched_products = set()
    for product, ingredient, quantity in parsed:
        existing = ProductRecipeItem.objects.filter(
            cafe_product=product, ingredient=ingredient
        ).first()
        if existing is None:
            ProductRecipeItem.objects.create(
                cafe_product=product, ingredient=ingredient, quantity=quantity
            )
            created += 1
            touched_products.add(product.pk)
        elif existing.quantity != quantity:
            existing.quantity = quantity
            existing.save(update_fields=["quantity", "updated_at"])
            updated += 1
            touched_products.add(product.pk)
        else:
            unchanged += 1
    for product_id in sorted(touched_products):
        CafeProduct.objects.filter(pk=product_id).update(
            recipe_version=F("recipe_version") + 1
        )
    return {
        "rows": len(parsed),
        "created": created,
        "updated": updated,
        "unchanged": unchanged,
        "products": len(touched_products),
    }


RECIPE_IMPORT_HEADER_ALIASES = {
    "product": {"نام محصول", "product", "product_name"},
    "ingredient": {"نام ماده اولیه", "ingredient", "ingredient_name", "ماده اولیه"},
    "quantity": {"مقدار مصرف", "quantity"},
}
RECIPE_IMPORT_OPTIONAL_HEADER_ALIASES = {
    "yield_quantity": {
        "خروجی",
        "بازده",
        "خروجی دسته",
        "بازده دسته",
        "yield",
        "yield_quantity",
        "recipe_yield",
    },
    "yield_unit": {"واحد خروجی", "yield_unit"},
}


def _recipe_import_number(raw, label):
    """Parse one numeric cell; returns (value, error_message)."""
    if isinstance(raw, bool):
        return None, f"{label} باید عدد باشد."
    if isinstance(raw, float):
        # Excel stores numbers as binary floats; trim float noise first.
        raw = round(raw, 9)
    try:
        value = Decimal(str(raw).strip())
    except Exception:
        return None, f"{label} باید عدد باشد."
    if not value.is_finite():
        return None, f"{label} باید عدد باشد."
    if value <= 0:
        return None, f"{label} باید بزرگ‌تر از صفر باشد."
    if value > Decimal("999999999.999"):
        return None, f"{label} بیش از حد بزرگ است."
    if value != value.quantize(Decimal("0.001")):
        return None, f"{label} حداکثر سه رقم اعشار دارد."
    return value, None


def _read_recipe_workbook_rows(excel_file):
    """Read the active sheet into plain dictionaries with row numbers."""
    from openpyxl import load_workbook

    if excel_file is None or not str(excel_file.name).lower().endswith(".xlsx"):
        raise ValidationError({"file": "فقط فایل اکسل با پسوند xlsx پشتیبانی می‌شود."})
    size = getattr(excel_file, "size", None)
    if size is not None and size > RECIPE_IMPORT_MAX_BYTES:
        raise ValidationError(
            {
                "file": (
                    "حجم فایل بیش از حد مجاز است (حداکثر "
                    f"{RECIPE_IMPORT_MAX_BYTES // (1024 * 1024)} مگابایت)."
                )
            }
        )
    try:
        workbook = load_workbook(excel_file, read_only=True, data_only=True)
    except Exception:
        raise ValidationError({"file": "فایل اکسل معتبر نیست یا خوانده نشد."})
    try:
        worksheet = workbook.active
        sheet_name = worksheet.title or ""
        row_iterator = worksheet.iter_rows(values_only=True)
        try:
            header_row = next(row_iterator)
        except StopIteration:
            header_row = None
        rows = [] if header_row is None else [header_row]
        if rows:
            for row in row_iterator:
                if len(rows) - 1 >= RECIPE_IMPORT_MAX_ROWS:
                    raise ValidationError(
                        {
                            "file": (
                                f"حداکثر {RECIPE_IMPORT_MAX_ROWS} ردیف داده در هر فایل مجاز است."
                            )
                        }
                    )
                rows.append(row)
    finally:
        workbook.close()
    if not rows:
        raise ValidationError({"file": "فایل اکسل خالی است."})

    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    lower_header = [cell.lower() for cell in header]
    columns = {}
    for key, aliases in RECIPE_IMPORT_HEADER_ALIASES.items():
        lowered = {alias.lower() for alias in aliases}
        for index, label in enumerate(header):
            if label in aliases or lower_header[index] in lowered:
                columns[key] = index
                break
        if key not in columns:
            raise ValidationError(
                {
                    "file": (
                        "ستون‌های الزامی فایل: «نام محصول»، «نام ماده اولیه» و «مقدار مصرف»."
                    )
                }
            )
    for key, aliases in RECIPE_IMPORT_OPTIONAL_HEADER_ALIASES.items():
        lowered = {alias.lower() for alias in aliases}
        for index, label in enumerate(header):
            if label in aliases or lower_header[index] in lowered:
                columns[key] = index
                break

    def cell_value(values, key):
        if key not in columns:
            return None
        return values[columns[key]]

    extracted = []
    for row_number, row in enumerate(rows[1:], start=2):
        values = list(row) + [None] * (len(header) - len(row))
        product_name = cell_value(values, "product")
        ingredient_name = cell_value(values, "ingredient")
        raw_quantity = cell_value(values, "quantity")
        raw_yield = cell_value(values, "yield_quantity")
        yield_unit = cell_value(values, "yield_unit")
        if (
            product_name in (None, "")
            and ingredient_name in (None, "")
            and raw_quantity in (None, "")
            and raw_yield in (None, "")
            and yield_unit in (None, "")
        ):
            continue
        input_errors = []
        quantity = None
        if raw_quantity in (None, ""):
            input_errors.append("مقدار مصرف خالی است.")
        else:
            quantity, error = _recipe_import_number(raw_quantity, "مقدار مصرف")
            if error:
                input_errors.append(error)
        yield_quantity = None
        if raw_yield not in (None, ""):
            yield_quantity, error = _recipe_import_number(raw_yield, "مقدار خروجی")
            if error:
                input_errors.append(error)
        extracted.append(
            {
                "row_number": row_number,
                "product_name": (
                    str(product_name).strip() if product_name is not None else ""
                )[:180],
                "ingredient_name": (
                    str(ingredient_name).strip() if ingredient_name is not None else ""
                )[:180],
                "quantity": quantity,
                "yield_quantity": yield_quantity,
                "yield_unit": (
                    str(yield_unit).strip() if yield_unit is not None else ""
                )[:40],
                "input_errors": input_errors,
            }
        )
    return sheet_name, extracted


def _evaluate_recipe_import_job(job):
    """Resolve names and mark each row valid, duplicate, ignored or needs_review."""
    rows = list(job.rows.order_by("row_number", "id"))
    products_by_name = {}
    for product in CafeProduct.objects.filter(cafe=job.cafe):
        products_by_name.setdefault(product.name.strip(), []).append(product)
    ingredients_by_name = {
        ingredient.name.strip(): ingredient
        for ingredient in Ingredient.objects.filter(cafe=job.cafe)
    }
    seen = {}
    for row in rows:
        if row.is_ignored:
            row.status = RecipeImportRow.Status.IGNORED
            row.errors = []
            row.product = None
            row.ingredient = None
            row.save(update_fields=["status", "errors", "product", "ingredient", "updated_at"])
            continue
        errors = list(row.input_errors or [])
        product = None
        ingredient = None
        product_name = (row.product_name or "").strip()
        ingredient_name = (row.ingredient_name or "").strip()
        if not product_name:
            errors.append("نام محصول خالی است.")
        else:
            matches = products_by_name.get(product_name, [])
            if not matches:
                errors.append(f"محصول «{product_name}» در این کافه پیدا نشد.")
            elif len(matches) > 1:
                errors.append(f"نام محصول «{product_name}» تکراری است.")
            elif matches[0].status == CafeProduct.Status.ARCHIVED:
                errors.append(f"محصول «{product_name}» بایگانی شده است.")
            else:
                product = matches[0]
        if not ingredient_name:
            errors.append("نام ماده اولیه خالی است.")
        else:
            ingredient = ingredients_by_name.get(ingredient_name)
            if ingredient is None:
                errors.append(f"ماده اولیه «{ingredient_name}» در این کافه پیدا نشد.")
            elif not ingredient.is_active:
                errors.append(f"ماده اولیه «{ingredient_name}» غیرفعال است.")
        if errors:
            row.status = RecipeImportRow.Status.NEEDS_REVIEW
            row.errors = errors
            row.product = None
            row.ingredient = None
        else:
            key = (product.pk, ingredient.pk)
            if key in seen:
                previous_quantity, _previous_row = seen[key]
                if previous_quantity == row.quantity:
                    row.status = RecipeImportRow.Status.DUPLICATE
                    row.errors = []
                else:
                    row.status = RecipeImportRow.Status.NEEDS_REVIEW
                    row.errors = [
                        "این ترکیب محصول و ماده اولیه با مقدار متفاوت در فایل تکرار شده است."
                    ]
            else:
                seen[key] = (row.quantity, row)
                row.status = RecipeImportRow.Status.VALID
                row.errors = []
            row.product = product
            row.ingredient = ingredient
        row.save(
            update_fields=[
                "status",
                "errors",
                "product",
                "ingredient",
                "updated_at",
            ]
        )

    total = len(rows)
    valid = sum(1 for row in rows if row.status == RecipeImportRow.Status.VALID)
    review = sum(
        1 for row in rows if row.status == RecipeImportRow.Status.NEEDS_REVIEW
    )
    skipped = total - valid - review
    job.total_rows = total
    job.valid_rows = valid
    job.review_rows = review
    job.skipped_rows = skipped
    job.status = (
        RecipeImportJob.Status.NEEDS_REVIEW
        if review > 0
        else RecipeImportJob.Status.VALIDATED
    )
    if job.status == RecipeImportJob.Status.VALIDATED and job.validated_at is None:
        job.validated_at = timezone.now()
    job.save(
        update_fields=[
            "total_rows",
            "valid_rows",
            "review_rows",
            "skipped_rows",
            "status",
            "validated_at",
            "updated_at",
        ]
    )
    return job


@transaction.atomic
def create_recipe_import_job(*, cafe, user, excel_file):
    """Stage an uploaded workbook as a job whose rows can be reviewed first."""
    sheet_name, extracted = _read_recipe_workbook_rows(excel_file)
    if not extracted:
        raise ValidationError({"file": "فایل هیچ ردیفی برای ورود ندارد."})
    filename = str(getattr(excel_file, "name", "") or "recipe-workbook.xlsx")
    job = RecipeImportJob.objects.create(
        cafe=cafe,
        created_by=user if getattr(user, "is_authenticated", False) else None,
        original_filename=filename[:255],
        sheet_name=sheet_name[:120],
    )
    RecipeImportRow.objects.bulk_create(
        [RecipeImportRow(job=job, **row) for row in extracted]
    )
    return _evaluate_recipe_import_job(job)


def validate_recipe_import_job(*, job):
    """Re-check every row against the current products and ingredients."""
    if job.status == RecipeImportJob.Status.COMMITTED:
        raise ValidationError({"detail": "این کار ورود قبلاً ثبت شده است."})
    return _evaluate_recipe_import_job(job)


@transaction.atomic
def update_recipe_import_row(*, job, row, data):
    """Edit one staged row and re-evaluate the job so counters stay accurate."""
    job = RecipeImportJob.objects.select_for_update().get(pk=job.pk)
    if job.status == RecipeImportJob.Status.COMMITTED:
        raise ValidationError({"detail": "این کار ورود قبلاً ثبت شده و قابل ویرایش نیست."})
    if "is_ignored" in data:
        row.is_ignored = bool(data["is_ignored"])
    for field in ("product_name", "ingredient_name"):
        if field in data:
            setattr(row, field, (data[field] or "").strip()[:180])
    if "yield_unit" in data:
        row.yield_unit = (data["yield_unit"] or "").strip()[:40]
    input_errors = list(row.input_errors or [])
    if "quantity" in data:
        value = data["quantity"]
        if value is None:
            row.quantity = None
            input_errors = [e for e in input_errors if "مقدار مصرف" not in e]
            input_errors.append("مقدار مصرف خالی است.")
        else:
            value, error = _recipe_import_number(value, "مقدار مصرف")
            row.quantity = value
            input_errors = [e for e in input_errors if "مقدار مصرف" not in e]
            if error:
                input_errors.append(error)
    if "yield_quantity" in data:
        value = data["yield_quantity"]
        input_errors = [e for e in input_errors if "مقدار خروجی" not in e]
        if value is None:
            row.yield_quantity = None
        else:
            value, error = _recipe_import_number(value, "مقدار خروجی")
            row.yield_quantity = value
            if error:
                input_errors.append(error)
    row.input_errors = input_errors
    row.save()
    _evaluate_recipe_import_job(job)
    row.refresh_from_db()
    return row


@transaction.atomic
def commit_recipe_import_job(*, job, user=None):
    """Apply valid rows to product recipes; unresolved rows block the commit."""
    job = RecipeImportJob.objects.select_for_update().get(pk=job.pk)
    if job.status == RecipeImportJob.Status.COMMITTED:
        raise ValidationError({"detail": "این کار ورود قبلاً ثبت شده است."})
    _evaluate_recipe_import_job(job)
    job.refresh_from_db()
    if job.review_rows:
        pending = list(
            job.rows.filter(status=RecipeImportRow.Status.NEEDS_REVIEW)
            .order_by("row_number", "id")
            .values("row_number", "errors")
        )
        summary = "؛ ".join(
            "ردیف {}: {}".format(
                item["row_number"],
                item["errors"][0] if item["errors"] else "نیازمند بازبینی",
            )
            for item in pending
        )
        raise ValidationError(
            {
                "message": (
                    "ابتدا ردیف‌های نیازمند بازبینی را اصلاح یا نادیده بگیرید. "
                    f"({summary})"
                )
            }
        )
    valid_rows = list(
        job.rows.filter(status=RecipeImportRow.Status.VALID)
        .select_related("product", "ingredient")
        .order_by("row_number", "id")
    )
    if not valid_rows:
        raise ValidationError({"message": "هیچ ردیف معتبری برای ثبت وجود ندارد."})
    created = 0
    updated = 0
    unchanged = 0
    touched_products = set()
    for row in valid_rows:
        existing = ProductRecipeItem.objects.filter(
            cafe_product=row.product, ingredient=row.ingredient
        ).first()
        if existing is None:
            ProductRecipeItem.objects.create(
                cafe_product=row.product,
                ingredient=row.ingredient,
                quantity=row.quantity,
            )
            created += 1
            touched_products.add(row.product_id)
        elif existing.quantity != row.quantity:
            existing.quantity = row.quantity
            existing.save(update_fields=["quantity", "updated_at"])
            updated += 1
            touched_products.add(row.product_id)
        else:
            unchanged += 1
    for product_id in sorted(touched_products):
        CafeProduct.objects.filter(pk=product_id).update(
            recipe_version=F("recipe_version") + 1
        )
    job.status = RecipeImportJob.Status.COMMITTED
    job.committed_at = timezone.now()
    job.result = {
        "rows": len(valid_rows),
        "created": created,
        "updated": updated,
        "unchanged": unchanged,
        "products": len(touched_products),
        "duplicate_rows": job.rows.filter(
            status=RecipeImportRow.Status.DUPLICATE
        ).count(),
        "ignored_rows": job.rows.filter(status=RecipeImportRow.Status.IGNORED).count(),
    }
    job.save(
        update_fields=["status", "committed_at", "result", "updated_at"]
    )
    return job


def build_recipe_library(cafe, query_params=None):
    """Cafe recipe library: every non-archived product with its recipe lines."""
    query_params = query_params or {}
    products = (
        CafeProduct.objects.filter(cafe=cafe)
        .exclude(status=CafeProduct.Status.ARCHIVED)
        .select_related("category")
        .prefetch_related("recipe_items__ingredient")
        .order_by("category__sort_order", "category_id", "name", "id")
    )
    search = (query_params.get("search") or query_params.get("q") or "").strip()
    if search:
        products = products.filter(name__icontains=search)
    incomplete = str(query_params.get("incomplete") or "").strip().lower()
    rows = []
    for product in products:
        items = list(product.recipe_items.all())
        is_complete = bool(items)
        if incomplete in {"true", "1"} and is_complete:
            continue
        if incomplete in {"false", "0"} and not is_complete:
            continue
        ingredients = []
        total_cost = Decimal("0.00")
        for item in items:
            ingredient = item.ingredient
            unit_cost = ingredient.average_cost or Decimal("0.0000")
            line_cost = _money(item.quantity * unit_cost)
            total_cost += line_cost
            ingredients.append(
                {
                    "id": item.pk,
                    "ingredient_id": ingredient.pk,
                    "ingredient_name": ingredient.name,
                    "unit": ingredient.unit,
                    "unit_display": ingredient.get_unit_display(),
                    "quantity": item.quantity,
                    "unit_cost": unit_cost,
                    "line_cost": line_cost,
                }
            )
        rows.append(
            {
                "product_id": product.pk,
                "product_name": product.name,
                "product_status": product.status,
                "category_id": product.category_id,
                "category_name": product.category.name if product.category else "",
                "recipe_version": product.recipe_version,
                "is_complete": is_complete,
                "ingredients": ingredients,
                "total_cost": _money(total_cost),
            }
        )
    return {"count": len(rows), "products": rows}


@transaction.atomic
def bulk_update_cafe_products(*, cafe, payload):
    """Apply status/category/price changes to a selection of cafe products."""
    ids = list(dict.fromkeys(payload["product_ids"]))
    products = list(
        CafeProduct.objects.select_for_update()
        .filter(cafe=cafe, pk__in=ids)
        .order_by("id")
    )
    if len(products) != len(ids):
        raise ValidationError(
            {"product_ids": "برخی محصولات انتخاب‌شده در این کافه پیدا نشدند."}
        )
    archived = [
        product.name
        for product in products
        if product.status == CafeProduct.Status.ARCHIVED
    ]
    if archived:
        raise ValidationError(
            {
                "product_ids": (
                    "محصولات بایگانی‌شده در تغییر گروهی قابل ویرایش نیستند؛ "
                    "ابتدا آن‌ها را از بایگانی خارج کنید: "
                    + "، ".join(archived)
                )
            }
        )

    new_status = payload.get("status")
    category_changed = "category" in payload
    new_category = None
    if category_changed and payload["category"] is not None:
        new_category = ProductCategory.objects.filter(
            pk=payload["category"], cafe=cafe
        ).first()
        if new_category is None:
            raise ValidationError(
                {"category": "دسته‌بندی انتخاب‌شده متعلق به این کافه نیست."}
            )

    price_type = payload.get("price_change_type")
    price_value = payload.get("price_change_value")
    new_prices = {}
    if price_type is not None:
        if price_value is None or price_value == 0:
            raise ValidationError(
                {"price_change_value": "مقدار تغییر قیمت نمی‌تواند صفر یا خالی باشد."}
            )
        if price_type == "percent" and price_value <= Decimal("-100"):
            raise ValidationError(
                {"price_change_value": "درصد کاهش قیمت نمی‌تواند ۱۰۰ یا بیشتر باشد."}
            )
        for product in products:
            if price_type == "percent":
                new_price = _money(
                    product.price * (Decimal("1") + price_value / Decimal("100"))
                )
            else:
                new_price = _money(product.price + price_value)
            if new_price < 0:
                raise ValidationError(
                    {
                        "price_change_value": (
                            f"قیمت محصول «{product.name}» منفی می‌شود."
                        )
                    }
                )
            if new_price > Decimal("999999999999.99"):
                raise ValidationError(
                    {
                        "price_change_value": (
                            f"قیمت محصول «{product.name}» از حد مجاز بیشتر می‌شود."
                        )
                    }
                )
            new_prices[product.pk] = new_price

    for product in products:
        update_fields = []
        if new_status is not None:
            product.status = new_status
            update_fields.append("status")
        if category_changed:
            product.category = new_category
            update_fields.append("category")
        if product.pk in new_prices:
            product.price = new_prices[product.pk]
            update_fields.append("price")
        if update_fields:
            update_fields.append("updated_at")
            product.save(update_fields=update_fields)
    return {
        "updated_count": len(products),
        "product_ids": [product.pk for product in products],
    }
