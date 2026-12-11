from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Roastery, RoasteryEmployee, RoasteryProduct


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
