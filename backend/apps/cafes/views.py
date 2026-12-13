from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.roasteries.api_errors import run_service

from .models import CafeEmployee, CafeTable
from .serializers import (
    CafeEmployeeCreateSerializer,
    CafeEmployeeSerializer,
    CafePartnershipRequestCreateSerializer,
    CafeSerializer,
    CafeTableSerializer,
)
from .services import deactivate_table, ensure_not_last_manager


class CafeAccessMixin:
    """Resolves the cafe from the URL slug and the caller's membership in it."""

    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        membership = (
            CafeEmployee.objects.select_related("cafe")
            .filter(
                user=request.user,
                is_active=True,
                cafe__slug=self.kwargs["cafe_slug"],
            )
            .first()
        )
        if membership is None:
            raise PermissionDenied("شما عضو این کافه نیستید.")
        if not membership.cafe.is_active:
            raise PermissionDenied("این کافه غیرفعال است.")

        is_write = request.method not in permissions.SAFE_METHODS
        if is_write and membership.role != CafeEmployee.Role.MANAGER:
            raise PermissionDenied("فقط مدیر کافه مجاز به این عملیات است.")

        self.membership = membership

    def get_serializer_context(self):
        # The browsable API builds a serializer while rendering error responses,
        # which happens before initial() has resolved the membership.
        context = super().get_serializer_context()
        if self.membership is not None:
            context["cafe"] = self.membership.cafe
        return context


class CafeViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = CafeSerializer

    @action(
        detail=False,
        methods=["get", "patch"],
        url_path="me",
        url_name="me",
    )
    def me(self, request, *args, **kwargs):
        """GET /cafe/<slug>/me/ for the profile, PATCH to edit it."""
        cafe = self.membership.cafe
        if request.method == "PATCH":
            serializer = self.get_serializer(cafe, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(cafe).data)


class CafeEmployeeViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    def get_queryset(self):
        return (
            CafeEmployee.objects.filter(cafe=self.membership.cafe)
            .select_related("user")
            .order_by("id")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CafeEmployeeCreateSerializer
        return CafeEmployeeSerializer

    def perform_update(self, serializer):
        run_service(ensure_not_last_manager, membership=serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        run_service(ensure_not_last_manager, membership=instance)
        instance.delete()


class CafeTableViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = CafeTableSerializer

    def get_queryset(self):
        return CafeTable.objects.filter(cafe=self.membership.cafe).order_by(
            "table_number", "id"
        )

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        # Carts and orders keep pointing at the table, so the row stays.
        run_service(deactivate_table, table=instance)


class PublicCafePartnershipRequestViewSet(viewsets.ModelViewSet):
    """Anonymous submission of a cafe partnership request; only create is routed."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = CafePartnershipRequestCreateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-partnership-requests"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        partnership_request = serializer.save()
        return Response(
            {
                "request_id": partnership_request.id,
                "status": partnership_request.status,
            },
            status=status.HTTP_201_CREATED,
        )
