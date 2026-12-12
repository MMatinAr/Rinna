from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .api_errors import run_service
from .models import (
    Roastery,
    RoasteryEmployee,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryShippingMethod,
)
from .serializers import (
    RoasteryEmployeeCreateSerializer,
    RoasteryEmployeeSerializer,
    RoasteryOrderStatusSerializer,
    RoasteryProductSerializer,
    RoasteryProductVariantSerializer,
    RoasteryPurchaseOrderSerializer,
    RoasterySerializer,
    RoasteryShippingMethodSerializer,
)
from .services import advance_order_status, archive_product

BLOCKED_MESSAGES = {
    Roastery.Status.REJECTED: (
        "درخواست همکاری رستری شما رد شده است و امکان استفاده از سامانه وجود ندارد."
    ),
    Roastery.Status.SUSPENDED: (
        "حساب رستری شما تعلیق شده است و امکان استفاده از سامانه وجود ندارد."
    ),
}


class RoasteryAccessMixin:
    """Resolves the caller's roastery from their membership, never from input."""

    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        membership = (
            RoasteryEmployee.objects.select_related("roastery")
            .filter(user=request.user, is_active=True)
            .first()
        )
        if membership is None:
            raise PermissionDenied("شما عضو هیچ رستری فعالی نیستید.")

        blocked_message = BLOCKED_MESSAGES.get(membership.roastery.status)
        if blocked_message:
            raise PermissionDenied(blocked_message)

        is_write = request.method not in permissions.SAFE_METHODS
        if is_write and membership.role != RoasteryEmployee.Role.ADMIN:
            raise PermissionDenied("فقط مدیر رستری مجاز به این عملیات است.")

        self.membership = membership

    def get_serializer_context(self):
        # The browsable API builds a serializer while rendering error responses,
        # which happens before initial() has resolved the membership.
        context = super().get_serializer_context()
        if self.membership is not None:
            context["roastery"] = self.membership.roastery
        return context


class RoasteryViewSet(RoasteryAccessMixin, viewsets.ModelViewSet):
    serializer_class = RoasterySerializer

    @action(
        detail=False,
        methods=["get", "put", "patch"],
        url_path="me",
        url_name="me",
    )
    def me(self, request):
        """GET /roastery/me/ for the profile, PUT/PATCH to edit it."""
        roastery = self.membership.roastery
        if request.method in {"PUT", "PATCH"}:
            serializer = self.get_serializer(
                roastery, data=request.data, partial=request.method == "PATCH"
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(roastery).data)


class RoasteryEmployeeViewSet(RoasteryAccessMixin, viewsets.ModelViewSet):
    def get_queryset(self):
        return RoasteryEmployee.objects.filter(
            roastery=self.membership.roastery
        ).select_related("user")

    def get_serializer_class(self):
        if self.action == "create":
            return RoasteryEmployeeCreateSerializer
        return RoasteryEmployeeSerializer

    def perform_update(self, serializer):
        self._reject_owner_change(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._reject_owner_change(instance)
        instance.delete()

    @staticmethod
    def _reject_owner_change(membership):
        if membership.user_id == membership.roastery.owner_id:
            raise ValidationError({"detail": "عضویت مالک رستری قابل تغییر نیست."})


class RoasteryProductViewSet(RoasteryAccessMixin, viewsets.ModelViewSet):
    serializer_class = RoasteryProductSerializer

    def get_queryset(self):
        queryset = RoasteryProduct.objects.filter(
            roastery=self.membership.roastery
        ).prefetch_related("variants")
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(product_code__icontains=search)
            )
        for field in ("publication_status", "roast_level", "origin_type"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        return queryset

    def perform_create(self, serializer):
        serializer.save(roastery=self.membership.roastery)

    def perform_destroy(self, instance):
        archive_product(instance)


class RoasteryProductVariantViewSet(RoasteryAccessMixin, viewsets.ModelViewSet):
    serializer_class = RoasteryProductVariantSerializer
    product = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.product = get_object_or_404(
            RoasteryProduct,
            pk=self.kwargs["product_pk"],
            roastery=self.membership.roastery,
        )

    def get_queryset(self):
        return RoasteryProductVariant.objects.filter(roastery_product=self.product)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.product is not None:
            context["roastery_product"] = self.product
        return context

    def perform_create(self, serializer):
        serializer.save(roastery_product=self.product)


class RoasteryShippingMethodViewSet(RoasteryAccessMixin, viewsets.ModelViewSet):
    serializer_class = RoasteryShippingMethodSerializer

    def get_queryset(self):
        return RoasteryShippingMethod.objects.filter(roastery=self.membership.roastery)

    def perform_create(self, serializer):
        serializer.save(roastery=self.membership.roastery)


class RoasteryOrderViewSet(RoasteryAccessMixin, viewsets.ModelViewSet):
    """Incoming orders; only the roastery manager may change their status."""

    serializer_class = RoasteryPurchaseOrderSerializer

    def get_queryset(self):
        queryset = (
            RoasteryPurchaseOrder.objects.filter(roastery=self.membership.roastery)
            .select_related("roastery")
            .prefetch_related("items")
        )
        status_value = self.request.query_params.get("status")
        if status_value:
            queryset = queryset.filter(order_status=status_value)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(recipient_name__icontains=search)
                | Q(recipient_phone__icontains=search)
            )
        return queryset

    def get_serializer_class(self):
        if self.action == "set_status":
            return RoasteryOrderStatusSerializer
        return RoasteryPurchaseOrderSerializer

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            advance_order_status,
            order=self.get_object(),
            new_status=serializer.validated_data["status"],
        )
        return Response(RoasteryPurchaseOrderSerializer(order).data)
