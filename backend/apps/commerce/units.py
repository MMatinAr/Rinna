from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError


UNIT_LABELS = {
    "gram": "گرم",
    "kilogram": "کیلوگرم",
    "milliliter": "میلی‌لیتر",
    "liter": "لیتر",
    "piece": "عدد",
}
UNIT_CHOICES = [(code, label) for code, label in UNIT_LABELS.items()]
UNIT_DIMENSIONS = {
    "gram": ("mass", Decimal("1")),
    "kilogram": ("mass", Decimal("1000")),
    "milliliter": ("volume", Decimal("1")),
    "liter": ("volume", Decimal("1000")),
    "piece": ("count", Decimal("1")),
}


def units_compatible(first_unit, second_unit):
    """Return True when two units can be converted without a density."""
    first = UNIT_DIMENSIONS.get(first_unit)
    second = UNIT_DIMENSIONS.get(second_unit)
    return first is not None and second is not None and first[0] == second[0]


def convert_quantity(quantity, from_unit, to_unit):
    """Convert a quantity between same-dimension units, rounded to 3 decimals."""
    if from_unit not in UNIT_DIMENSIONS or to_unit not in UNIT_DIMENSIONS:
        raise ValidationError({"unit": "واحد انتخاب‌شده معتبر نیست."})
    if from_unit == to_unit:
        return Decimal(str(quantity)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    from_dimension, from_factor = UNIT_DIMENSIONS[from_unit]
    to_dimension, to_factor = UNIT_DIMENSIONS[to_unit]
    if from_dimension != to_dimension:
        raise ValidationError({"unit": "تبدیل واحد جرم به حجم یا برعکس بدون چگالی مجاز نیست."})
    return (
        Decimal(str(quantity)) * from_factor / to_factor
    ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
