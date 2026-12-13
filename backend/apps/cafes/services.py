from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from .models import Cafe, CafeEmployee, CafePartnershipRequest, CafeTable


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
        is_active=True,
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
