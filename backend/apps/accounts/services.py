"""Phone-verified registration challenges.

A guest submits the registration form, receives a one-time code by SMS (stored
in the notifications outbox until a real provider is wired) and only gets a
user account and tokens after entering that code.
"""

import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.notifications.models import SmsMessage
from apps.notifications.services import queue_sms

from .models import RegistrationChallenge

REGISTRATION_OTP_TTL = timedelta(minutes=5)
REGISTRATION_OTP_MAX_ATTEMPTS = 5
REGISTRATION_OTP_RESEND_COOLDOWN = timedelta(seconds=30)
REGISTRATION_OTP_MAX_RESEND_COOLDOWN = timedelta(minutes=30)


def registration_resend_cooldown(resend_count: int) -> timedelta:
    """Step the resend wait up per request: 30s, 60s, 120s, 240s, ..."""
    cooldown = REGISTRATION_OTP_RESEND_COOLDOWN * (2 ** min(resend_count, 10))
    return min(cooldown, REGISTRATION_OTP_MAX_RESEND_COOLDOWN)


def mask_phone(phone: str) -> str:
    digits = phone or ""
    if len(digits) <= 6:
        return "***"
    return f"{digits[:4]}***{digits[-2:]}"


def blacklist_user_sessions(user) -> int:
    """Invalidate every outstanding token of one user, access tokens included."""
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    revoked = 0
    now = timezone.now()
    # Access tokens are stateless; the custom JWT authentication compares the
    # token's high-resolution issuance time with this marker so they die at once.
    user.tokens_revoked_at = now
    user.save(update_fields=["tokens_revoked_at"])
    for token in OutstandingToken.objects.filter(user=user, expires_at__gt=now):
        _blacklisted, created = BlacklistedToken.objects.get_or_create(token=token)
        if created:
            revoked += 1
    return revoked


def _generate_code() -> str:
    return f"{secrets.randbelow(10**4):04d}"


def _queue_registration_sms(challenge: RegistrationChallenge, code: str) -> None:
    queue_sms(
        phone=challenge.phone,
        body=(
            f"رینا: کد تأیید ثبت‌نام شما {code} است. "
            "این کد تا ۵ دقیقه معتبر است."
        ),
        purpose=SmsMessage.Purpose.REGISTRATION_OTP,
        metadata={"challenge_id": str(challenge.challenge_id)},
    )


def _ensure_registration_fields_available(
    *, username: str, email: str, phone: str
) -> None:
    User = get_user_model()
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError({"username": "این نام کاربری قبلا ثبت شده است."})
    if email and User.objects.filter(email__iexact=email).exists():
        raise ValidationError({"email": "این رایانامه قبلا ثبت شده است."})
    if User.objects.filter(phone=phone).exists():
        raise ValidationError({"phone": "این شماره تماس قبلا ثبت شده است."})


def _cancel_other_pending_challenges(
    *, username: str, phone: str, exclude_pk=None, now
) -> None:
    queryset = RegistrationChallenge.objects.filter(
        status=RegistrationChallenge.Status.PENDING
    ).filter(Q(phone=phone) | Q(username__iexact=username))
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)
    queryset.update(
        status=RegistrationChallenge.Status.CANCELLED, updated_at=now
    )


@transaction.atomic
def start_registration_challenge(
    *, username: str, email: str, phone: str, password: str
) -> RegistrationChallenge:
    """Validate availability, create a pending challenge and queue the SMS code."""
    now = timezone.now()
    _ensure_registration_fields_available(
        username=username, email=email, phone=phone
    )
    _cancel_other_pending_challenges(username=username, phone=phone, now=now)

    code = _generate_code()
    challenge = RegistrationChallenge.objects.create(
        username=username,
        email=email,
        phone=phone,
        password_hash=make_password(password),
        code_hash=make_password(code),
        expires_at=now + REGISTRATION_OTP_TTL,
        last_sent_at=now,
    )
    _queue_registration_sms(challenge, code)
    return challenge


@transaction.atomic
def resend_registration_challenge_code(*, challenge_id) -> RegistrationChallenge:
    now = timezone.now()
    challenge = (
        RegistrationChallenge.objects.select_for_update()
        .filter(challenge_id=challenge_id)
        .first()
    )
    if challenge is None:
        raise ValidationError(
            {"challenge_id": "درخواست ثبت‌نام پیدا نشد یا منقضی شده است."}
        )
    if challenge.status != RegistrationChallenge.Status.PENDING:
        raise ValidationError(
            {"challenge_id": "این درخواست ثبت‌نام دیگر فعال نیست؛ لطفاً دوباره ثبت‌نام کنید."}
        )
    cooldown = registration_resend_cooldown(challenge.resend_count)
    elapsed = now - challenge.last_sent_at
    if elapsed < cooldown:
        remaining = int((cooldown - elapsed).total_seconds()) + 1
        raise ValidationError(
            {"detail": f"لطفاً {remaining} ثانیه دیگر برای دریافت کد جدید صبر کنید."}
        )
    _ensure_registration_fields_available(
        username=challenge.username,
        email=challenge.email,
        phone=challenge.phone,
    )

    code = _generate_code()
    challenge.code_hash = make_password(code)
    challenge.attempts = 0
    challenge.resend_count += 1
    challenge.expires_at = now + REGISTRATION_OTP_TTL
    challenge.last_sent_at = now
    challenge.save(
        update_fields=[
            "code_hash",
            "attempts",
            "resend_count",
            "expires_at",
            "last_sent_at",
            "updated_at",
        ]
    )
    _queue_registration_sms(challenge, code)
    return challenge


def verify_registration_challenge(*, challenge_id, code: str):
    """Check the code and only then create the user with role ``user``.

    Failed attempts are recorded and committed before the validation error is
    raised so that the attempt counter is not rolled back with the exception.
    """
    User = get_user_model()
    now = timezone.now()
    error = None
    user = None

    with transaction.atomic():
        challenge = (
            RegistrationChallenge.objects.select_for_update()
            .filter(challenge_id=challenge_id)
            .first()
        )
        if challenge is None:
            raise ValidationError(
                {"challenge_id": "درخواست ثبت‌نام پیدا نشد یا منقضی شده است."}
            )
        if challenge.status != RegistrationChallenge.Status.PENDING:
            raise ValidationError(
                {"challenge_id": "این درخواست ثبت‌نام قبلاً استفاده یا باطل شده است."}
            )
        if challenge.expires_at <= now:
            raise ValidationError(
                {"code": "کد تأیید منقضی شده است؛ لطفاً کد جدید دریافت کنید."}
            )

        if challenge.attempts >= REGISTRATION_OTP_MAX_ATTEMPTS:
            challenge.status = RegistrationChallenge.Status.CANCELLED
            challenge.save(update_fields=["status", "updated_at"])
            error = {
                "code": "تعداد تلاش‌های مجاز به پایان رسیده است؛ لطفاً دوباره ثبت‌نام کنید."
            }
        elif not check_password(code, challenge.code_hash):
            challenge.attempts += 1
            update_fields = ["attempts", "updated_at"]
            if challenge.attempts >= REGISTRATION_OTP_MAX_ATTEMPTS:
                challenge.status = RegistrationChallenge.Status.CANCELLED
                update_fields.append("status")
                error = {
                    "code": "کد تأیید نادرست است و تعداد تلاش‌های مجاز به پایان رسید؛ لطفاً دوباره ثبت‌نام کنید."
                }
            else:
                error = {"code": "کد تأیید نادرست است."}
            challenge.save(update_fields=update_fields)
        else:
            try:
                _ensure_registration_fields_available(
                    username=challenge.username,
                    email=challenge.email,
                    phone=challenge.phone,
                )
            except ValidationError as conflict:
                challenge.status = RegistrationChallenge.Status.CANCELLED
                challenge.save(update_fields=["status", "updated_at"])
                details = (
                    conflict.message_dict
                    if hasattr(conflict, "error_dict")
                    else conflict.messages
                )
                error = details
            else:
                try:
                    with transaction.atomic():
                        user = User.objects.create(
                            username=challenge.username,
                            email=challenge.email,
                            phone=challenge.phone,
                            password=challenge.password_hash,
                            role=User.Role.USER,
                        )
                except IntegrityError:
                    challenge.status = RegistrationChallenge.Status.CANCELLED
                    challenge.save(update_fields=["status", "updated_at"])
                    error = "این نام کاربری، رایانامه یا شماره تماس قبلاً ثبت شده است."
                else:
                    challenge.status = RegistrationChallenge.Status.VERIFIED
                    challenge.verified_at = now
                    challenge.save(
                        update_fields=["status", "verified_at", "updated_at"]
                    )
                    _cancel_other_pending_challenges(
                        username=challenge.username,
                        phone=challenge.phone,
                        exclude_pk=challenge.pk,
                        now=now,
                    )

    if error is not None:
        raise ValidationError(error)
    return user
