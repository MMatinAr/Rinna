import re

from rest_framework import serializers

from .models import Lead

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"

IRAN_MOBILE_RE = re.compile(r"^(?:\+98|0098|98|0)?(9\d{9})$")


def normalize_digits(value: str) -> str:
    for index, digit in enumerate(PERSIAN_DIGITS):
        value = value.replace(digit, str(index))
    for index, digit in enumerate(ARABIC_DIGITS):
        value = value.replace(digit, str(index))
    return value


def normalize_iran_mobile(value: str) -> str:
    digits = re.sub(r"[\s()\-]", "", normalize_digits(value))
    match = IRAN_MOBILE_RE.fullmatch(digits)
    if not match:
        raise serializers.ValidationError("شماره موبایل معتبر نیست.")
    return f"0{match.group(1)}"


class LeadCreateSerializer(serializers.ModelSerializer):
    name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20)
    role = serializers.ChoiceField(choices=Lead.Role.choices)

    class Meta:
        model = Lead
        fields = ["name", "phone", "role"]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("نام را کامل وارد کنید.")
        return value

    def validate_phone(self, value: str) -> str:
        return normalize_iran_mobile(value)
