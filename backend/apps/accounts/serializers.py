import re

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Customer
from .services import blacklist_user_sessions

User = get_user_model()

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
IRAN_MOBILE_RE = re.compile(r"^(?:\+98|0098|98|0)?(9\d{9})$")


def normalize_email(value: str) -> str:
    return (value or "").strip().lower()


def normalize_iran_mobile(value: str) -> str:
    digits = value
    for index, digit in enumerate(PERSIAN_DIGITS):
        digits = digits.replace(digit, str(index))
    for index, digit in enumerate(ARABIC_DIGITS):
        digits = digits.replace(digit, str(index))
    digits = re.sub(r"[\s()\-]", "", digits)
    match = IRAN_MOBILE_RE.fullmatch(digits)
    if not match:
        raise serializers.ValidationError("شماره موبایل معتبر نیست.")
    return f"0{match.group(1)}"


def normalize_digits(value: str) -> str:
    digits = value or ""
    for index, digit in enumerate(PERSIAN_DIGITS):
        digits = digits.replace(digit, str(index))
    for index, digit in enumerate(ARABIC_DIGITS):
        digits = digits.replace(digit, str(index))
    return digits


class UserSerializer(serializers.ModelSerializer):
    """Read-only profile payload returned after login and on /auth/me/."""

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
        ]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    """
    Accepts a username or a phone number in the same field.

    Cafe owners are used to signing in with their mobile number, while the
    Django admin relies on usernames, so both resolve to the same account.
    """

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        identifier = attrs["username"].strip()
        password = attrs["password"]

        account = User.objects.filter(username__iexact=identifier).first()
        if account is None:
            try:
                phone = normalize_iran_mobile(identifier)
            except serializers.ValidationError:
                phone = None
            if phone:
                account = User.objects.filter(phone=phone).first()

        user = authenticate(
            request=self.context.get("request"),
            username=account.username if account else identifier,
            password=password,
        )

        # authenticate() returns None for inactive users as well, so a single
        # generic message avoids leaking which half of the credentials failed.
        if user is None:
            raise serializers.ValidationError(
                {"detail": "نام کاربری یا گذرواژه نادرست است."}
            )

        attrs["user"] = user
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            self.token = RefreshToken(value)
        except Exception:
            raise serializers.ValidationError("نشست نامعتبر است.")
        return value

    def save(self, **kwargs):
        # Blacklisting stops the refresh token from minting new access tokens.
        self.token.blacklist()


class ProfileUpdateSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        required=False,
        allow_blank=True,
        max_length=254,
        error_messages={
            "invalid": "قالب رایانامه معتبر نیست.",
            "max_length": "رایانامه نمی‌تواند بیشتر از ۲۵۴ نویسه باشد.",
        },
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    def validate(self, attrs):
        # The mobile number is a sign-in identifier; changing it needs OTP
        # verification, so profile edits may not touch it at all.
        if "phone" in self.initial_data:
            raise serializers.ValidationError(
                {"phone": "تغییر شماره موبایل از این مسیر مجاز نیست."}
            )
        return attrs

    def validate_email(self, value):
        value = normalize_email(value)
        if not value:
            return ""
        queryset = User.objects.filter(email__iexact=value)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("این رایانامه قبلا ثبت شده است.")
        return value


class CustomerProfileSerializer(serializers.ModelSerializer):
    """The buyer profile: delivery address, coordinates and birth date."""

    class Meta:
        model = Customer
        fields = [
            "id",
            "description",
            "province",
            "city",
            "postal_code",
            "default_address",
            "birth_date",
            "latitude",
            "longitude",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        latitude = attrs.get(
            "latitude", getattr(self.instance, "latitude", None)
        )
        longitude = attrs.get(
            "longitude", getattr(self.instance, "longitude", None)
        )
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                {
                    "latitude": "عرض و طول جغرافیایی باید با هم ثبت شوند.",
                    "longitude": "عرض و طول جغرافیایی باید با هم ثبت شوند.",
                }
            )
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, write_only=True)
    new_password = serializers.CharField(max_length=128, write_only=True)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("گذرواژه فعلی نادرست است.")
        return value

    def validate_new_password(self, value):
        user = self.context["request"].user
        validate_password(value, user)
        if user.check_password(value):
            raise serializers.ValidationError("گذرواژه جدید با گذرواژه فعلی یکسان است.")
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        # Changing the password must kill every earlier session, access tokens
        # included, so a stolen token cannot outlive the change.
        blacklist_user_sessions(user)
        return user


class RegisterSerializer(serializers.ModelSerializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(
        max_length=254,
        required=False,
        allow_blank=True,
        error_messages={
            "invalid": "قالب رایانامه معتبر نیست.",
            "max_length": "رایانامه نمی‌تواند بیشتر از ۲۵۴ نویسه باشد.",
        },
    )
    phone = serializers.CharField(max_length=32)
    password = serializers.CharField(max_length=128, write_only=True)
    password_confirm = serializers.CharField(
        max_length=128, write_only=True, required=False, allow_blank=True
    )

    class Meta:
        model = User
        fields = ["username", "email", "phone", "password", "password_confirm"]

    def validate_username(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("نام کاربری را وارد کنید.")
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("این نام کاربری قبلا ثبت شده است.")
        return value

    def validate_email(self, value):
        value = normalize_email(value)
        if not value:
            return ""
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("این رایانامه قبلا ثبت شده است.")
        return value

    def validate_phone(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("شماره موبایل را وارد کنید.")
        value = normalize_iran_mobile(value)
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError("این شماره تماس قبلا ثبت شده است.")
        return value

    def validate(self, attrs):
        password_confirm = attrs.pop("password_confirm", None)
        if password_confirm not in (None, "") and password_confirm != attrs["password"]:
            raise serializers.ValidationError(
                {"password_confirm": "تکرار گذرواژه یکسان نیست."}
            )
        validate_password(attrs["password"])
        return attrs


class RegisterVerifySerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField(
        error_messages={
            "invalid": "شناسه درخواست ثبت‌نام معتبر نیست.",
            "required": "شناسه درخواست ثبت‌نام لازم است.",
        }
    )
    code = serializers.CharField(max_length=10, write_only=True)

    def validate_code(self, value):
        code = re.sub(r"\s", "", normalize_digits(value))
        if not re.fullmatch(r"\d{4}", code):
            raise serializers.ValidationError("کد تأیید باید چهار رقم باشد.")
        return code


class RegisterResendSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField(
        error_messages={
            "invalid": "شناسه درخواست ثبت‌نام معتبر نیست.",
            "required": "شناسه درخواست ثبت‌نام لازم است.",
        }
    )
