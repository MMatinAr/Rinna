from django.conf import settings
import time

from django.contrib.auth import get_user_model, login
from django.http import Http404
from rest_framework import permissions, status, viewsets
from rest_framework.views import APIView
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.roasteries.api_errors import run_service

from .models import Customer
from .serializers import (
    ChangePasswordSerializer,
    CustomerProfileSerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileUpdateSerializer,
    RegisterResendSerializer,
    RegisterSerializer,
    RegisterVerifySerializer,
    UserSerializer,
)
from .services import (
    REGISTRATION_OTP_TTL,
    mask_phone,
    resend_registration_challenge_code,
    start_registration_challenge,
    verify_registration_challenge,
)

User = get_user_model()


def _issuance_timestamp_us(user) -> int:
    """Microsecond issuance time strictly after the last revocation, if any."""
    issued_us = time.time_ns() // 1000
    revoked_at = getattr(user, "tokens_revoked_at", None)
    if revoked_at is not None:
        revoked_us = int(revoked_at.timestamp() * 1_000_000)
        if issued_us <= revoked_us:
            issued_us = revoked_us + 1
    return issued_us


def build_token_payload(user) -> dict:
    """Access + refresh tokens paired with the profile, so the client needs one call."""
    refresh = RefreshToken.for_user(user)
    # Copied into the access token by RefreshToken.access_token so a later
    # revocation can cut off stateless access tokens immediately.
    refresh["iat_us"] = _issuance_timestamp_us(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }


def _registration_challenge_payload(challenge, *, detail: str) -> dict:
    return {
        "challenge_id": str(challenge.challenge_id),
        "phone": challenge.phone,
        "masked_destination": mask_phone(challenge.phone),
        "expires_in": int(REGISTRATION_OTP_TTL.total_seconds()),
        "next_step": "otp",
        "detail": detail,
    }


class UserViewSet(viewsets.ModelViewSet):
    """Accounts API: registration, token login and the current profile.

    CRUD on the collection is reserved for staff. Every other route is an
    action on this viewset so the whole app shares one set of permissions and
    URL names.
    """

    queryset = User.objects.all().order_by("id")
    serializer_class = UserSerializer
    lookup_field = "pk"

    STAFF_ONLY_ACTIONS = {"list", "retrieve", "partial_update", "destroy"}
    PUBLIC_ACTIONS = {
        "create",
        "login",
        "logout",
        "refresh",
        "session_login",
        "register_verify",
        "register_resend",
    }
    THROTTLE_SCOPES = {
        "create": "auth-register",
        "login": "auth-login",
        "session_login": "auth-login",
        "register_verify": "auth-register-verify",
        "register_resend": "auth-register-resend",
    }

    def get_throttles(self):
        """Only credential entry points are rate limited; reads are not."""
        scope = self.THROTTLE_SCOPES.get(self.action)
        if scope is None:
            return []
        self.throttle_scope = scope
        return [ScopedRateThrottle()]

    def perform_authentication(self, request):
        if self.action == "logout":
            # Logout authenticates by the refresh token in the body; an expired
            # access token in the Authorization header must not block it.
            return
        super().perform_authentication(request)

    def get_permissions(self):
        if self.action in self.PUBLIC_ACTIONS:
            return [permissions.AllowAny()]
        if self.action in self.STAFF_ONLY_ACTIONS:
            return [permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "create":
            return RegisterSerializer
        if self.action == "register_verify":
            return RegisterVerifySerializer
        if self.action == "register_resend":
            return RegisterResendSerializer
        if self.action == "login":
            return LoginSerializer
        if self.action == "refresh":
            return TokenRefreshSerializer
        if self.action == "logout":
            return LogoutSerializer
        if self.action == "change_password":
            return ChangePasswordSerializer
        if self.action == "partial_update":
            return ProfileUpdateSerializer
        return UserSerializer

    def create(self, request, *args, **kwargs):
        """POST /auth/ (and /auth/register/) — start a phone-verified sign-up."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        challenge = run_service(
            start_registration_challenge,
            username=data["username"],
            email=data.get("email", ""),
            phone=data["phone"],
            password=data["password"],
        )
        return Response(
            _registration_challenge_payload(
                challenge,
                detail="کد تأیید به شماره موبایل شما ارسال شد.",
            ),
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="register/verify",
        url_name="register-verify",
    )
    def register_verify(self, request):
        """POST /auth/register/verify/ — check the SMS code and create the user."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = run_service(
            verify_registration_challenge,
            challenge_id=serializer.validated_data["challenge_id"],
            code=serializer.validated_data["code"],
        )
        payload = build_token_payload(user)
        payload["detail"] = "شماره موبایل تأیید شد و ثبت‌نام کامل است."
        return Response(payload, status=status.HTTP_200_OK)

    @action(
        detail=False,
        methods=["post"],
        url_path="register/resend",
        url_name="register-resend",
    )
    def register_resend(self, request):
        """POST /auth/register/resend/ — queue a fresh code for the challenge."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge = run_service(
            resend_registration_challenge_code,
            challenge_id=serializer.validated_data["challenge_id"],
        )
        return Response(
            _registration_challenge_payload(
                challenge,
                detail="کد تأیید جدید به شماره موبایل شما ارسال شد.",
            ),
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="login", url_name="login")
    def login(self, request):
        """POST /auth/login/ — username or phone plus password."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(build_token_payload(serializer.validated_data["user"]))

    @action(detail=False, methods=["post"], url_path="refresh", url_name="refresh")
    def refresh(self, request):
        """POST /auth/refresh/ — rotate the refresh token and mint an access token."""
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as error:
            # Blacklisted or expired refresh tokens are an auth failure, not a 500.
            raise InvalidToken(error.args[0])
        return Response(serializer.validated_data)

    @action(detail=False, methods=["post"], url_path="logout", url_name="logout")
    def logout(self, request):
        """POST /auth/logout/ — blacklists the supplied refresh token."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "از حساب خود خارج شدید."}, status=status.HTTP_200_OK)

    @action(
        detail=False,
        methods=["get", "patch"],
        url_path="me",
        url_name="me",
    )
    def me(self, request):
        """GET /auth/me/ for the profile, PATCH to edit it."""
        if request.method == "PATCH":
            serializer = ProfileUpdateSerializer(
                request.user,
                data=request.data,
                partial=True,
                context=self.get_serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
        return Response(UserSerializer(request.user).data)

    @action(
        detail=False,
        methods=["post"],
        url_path="change-password",
    )
    def change_password(self, request):
        """POST /auth/change-password/ — the current password is required."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "گذرواژه با موفقیت تغییر کرد."}, status=status.HTTP_200_OK
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="session-login",
    )
    def session_login(self, request):
        """POST /auth/session-login/ — development-only plain Django session.

        Temporary helper for manual testing: it sets a session cookie the DRF
        browsable API can reuse. Guarded by settings.DEV_SESSION_AUTH.
        """
        if not settings.DEV_SESSION_AUTH:
            raise Http404

        serializer = LoginSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)
        return Response(
            {
                "detail": "نشست توسعه ساخته شد.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class CustomerProfileView(APIView):
    """GET/PATCH /customer/profile/ — the signed-in user's buyer profile."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile = Customer.objects.filter(user=request.user).first()
        if profile is None:
            # Reading must not create a buyer profile (staff/employees who only
            # open the page stay without one); PATCH creates it explicitly.
            profile = Customer(user=request.user)
        return Response(CustomerProfileSerializer(profile).data)

    def patch(self, request):
        profile, _ = Customer.objects.get_or_create(user=request.user)
        serializer = CustomerProfileSerializer(
            profile, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
