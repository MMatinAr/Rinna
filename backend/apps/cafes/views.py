from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.roasteries.api_errors import run_service

from .models import (
    Addon,
    Cafe,
    CafeEmployee,
    CafeProduct,
    CafeProductAddon,
    CafeTable,
    ProductCategory,
)
from .serializers import (
    AddonSerializer,
    CafeEmployeeCreateSerializer,
    CafeEmployeeSerializer,
    CafePartnershipRequestCreateSerializer,
    CafeProductAddonSerializer,
    CafeProductSerializer,
    CafeSerializer,
    CafeTableSerializer,
    ProductCategorySerializer,
    PublicCafeMenuSerializer,
    PublicTableSerializer,
)
from .services import (
    archive_product,
    build_table_qr_png,
    deactivate_addon,
    deactivate_table,
    ensure_category_has_no_products,
    ensure_not_last_manager,
    public_menu,
    rotate_table_qr_token,
    table_by_qr_token,
    table_qr_url,
)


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
        if membership.cafe.status != Cafe.Status.ACTIVE:
            raise PermissionDenied("این کافه فعال نیست.")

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


    @action(detail=True, methods=["get"], url_path="qr")
    def qr(self, request, *args, **kwargs):
        """GET /cafe/<slug>/tables/<id>/qr/ returns the table's QR image."""
        table = self.get_object()
        response = HttpResponse(build_table_qr_png(table), content_type="image/png")
        response["Content-Disposition"] = (
            f'inline; filename="cafe-table-{table.table_number}-qr.png"'
        )
        return response

    @action(detail=True, methods=["post"], url_path="qr-rotate")
    def qr_rotate(self, request, *args, **kwargs):
        """POST /cafe/<slug>/tables/<id>/qr-rotate/ replaces the QR token."""
        table = run_service(rotate_table_qr_token, table=self.get_object())
        return Response(
            {"qr_token": str(table.qr_token), "qr_url": table_qr_url(table)}
        )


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


class ProductCategoryViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = ProductCategorySerializer

    def get_queryset(self):
        return ProductCategory.objects.filter(cafe=self.membership.cafe)

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        run_service(ensure_category_has_no_products, category=instance)
        instance.delete()


class CafeProductViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = CafeProductSerializer

    def get_queryset(self):
        return (
            CafeProduct.objects.filter(cafe=self.membership.cafe)
            .select_related("category")
            .prefetch_related("addon_links__addon")
        )

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        archive_product(instance)


class AddonViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = AddonSerializer

    def get_queryset(self):
        return Addon.objects.filter(cafe=self.membership.cafe)

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        deactivate_addon(instance)


class CafeProductAddonViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """The addons a product offers; the detail route is keyed by the addon id."""

    serializer_class = CafeProductAddonSerializer
    product = None
    lookup_field = "addon_id"
    lookup_url_kwarg = "addon_pk"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.product = get_object_or_404(
            CafeProduct, pk=self.kwargs["product_pk"], cafe=self.membership.cafe
        )

    def get_queryset(self):
        return CafeProductAddon.objects.filter(
            cafe_product=self.product
        ).select_related("addon")

    def get_serializer_context(self):
        # The browsable API builds a serializer while rendering error responses,
        # which happens before initial() has resolved the product.
        context = super().get_serializer_context()
        if self.product is not None:
            context["cafe_product"] = self.product
        return context

    def perform_create(self, serializer):
        serializer.save(cafe_product=self.product)


class PublicCafeMenuViewSet(viewsets.ReadOnlyModelViewSet):
    """The menu a customer sees; the manager workspace lives in the viewsets above."""

    permission_classes = [permissions.AllowAny]
    serializer_class = PublicCafeMenuSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "cafe_slug"

    def get_queryset(self):
        return Cafe.objects.filter(status=Cafe.Status.ACTIVE)

    def retrieve(self, request, *args, **kwargs):
        return Response(PublicCafeMenuSerializer(public_menu(self.get_object())).data)


class PublicCafeTableMenuView(viewsets.ReadOnlyModelViewSet):
    """The menu a guest gets after scanning the QR code of a table."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = PublicCafeMenuSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-qr"

    def get_queryset(self):
        # The table comes from the token in the URL, never from a list.
        return CafeTable.objects.none()

    def retrieve(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        payload = PublicCafeMenuSerializer(public_menu(table.cafe)).data
        payload["table"] = PublicTableSerializer(table).data
        return Response(payload)
