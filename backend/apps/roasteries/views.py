from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .api_errors import run_service
from .exports import export_response, parse_export_format
from .models import (
    Roastery,
    RoasteryEmployee,
    RoasteryInventoryMovement,
    RoasteryProduct,
    RoasteryProductReview,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryShippingMethod,
)
from .serializers import (
    RoasteryEmployeeCreateSerializer,
    RoasteryEmployeeSerializer,
    RoasteryInventoryMovementSerializer,
    RoasteryManagedReviewSerializer,
    RoasteryOrderPaymentStatusSerializer,
    RoasteryOrderStatusSerializer,
    RoasteryProductSerializer,
    RoasteryProductVariantSerializer,
    RoasteryPurchaseOrderSerializer,
    RoasteryReviewReplySerializer,
    RoasterySerializer,
    RoasteryShippingMethodSerializer,
    RoasteryStockAdjustSerializer,
)
from .services import (
    advance_order_status,
    adjust_roastery_variant_stock,
    archive_product,
    build_roastery_inventory_report,
    build_roastery_outstanding_report,
    build_roastery_sales_report,
    moderate_review,
    parse_roastery_report_range,
    record_roastery_opening_stock,
    record_roastery_variant_stock_edit,
    reply_to_review,
    update_order_payment_status,
)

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

    WORKSPACE_HEADER = "X-Roastery-Slug"
    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        memberships = RoasteryEmployee.objects.select_related("roastery").filter(
            user=request.user, is_active=True
        )
        workspace_slug = (request.headers.get(self.WORKSPACE_HEADER) or "").strip()
        if workspace_slug:
            membership = memberships.filter(roastery__slug=workspace_slug).first()
            if membership is None:
                raise PermissionDenied("شما عضو رستری انتخاب‌شده نیستید.")
        else:
            candidates = list(memberships[:2])
            if not candidates:
                raise PermissionDenied("شما عضو هیچ رستری فعالی نیستید.")
            if len(candidates) > 1:
                raise ValidationError(
                    "چند رستری فعال دارید؛ برای انتخاب رستری هدر X-Roastery-Slug را مشخص کنید."
                )
            membership = candidates[0]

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
        methods=["get", "patch"],
        url_path="me",
        url_name="me",
    )
    def me(self, request):
        """GET /roastery/me/ for the profile, PATCH to edit it."""
        roastery = self.membership.roastery
        if request.method == "PATCH":
            serializer = self.get_serializer(roastery, data=request.data, partial=True)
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
        with transaction.atomic():
            variant = serializer.save(roastery_product=self.product)
            record_roastery_opening_stock(variant=variant, user=self.request.user)

    def perform_update(self, serializer):
        with transaction.atomic():
            # Lock the row so the ledger delta always matches the stock that
            # was actually read before this edit.
            locked = RoasteryProductVariant.objects.select_for_update().get(
                pk=serializer.instance.pk
            )
            previous_stock = locked.stock_quantity
            variant = serializer.save()
            record_roastery_variant_stock_edit(
                variant=variant,
                previous_stock=previous_stock,
                user=self.request.user,
            )

    @action(detail=True, methods=["get"], url_path="stock-movements")
    def stock_movements(self, request, product_pk=None, pk=None):
        variant = self.get_object()
        movements = (
            variant.movements.select_related(
                "variant__roastery_product", "created_by"
            ).order_by("-created_at", "-id")
        )
        return Response(
            RoasteryInventoryMovementSerializer(movements, many=True).data
        )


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
        if self.action == "set_payment_status":
            return RoasteryOrderPaymentStatusSerializer
        return RoasteryPurchaseOrderSerializer

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            advance_order_status,
            order=self.get_object(),
            new_status=serializer.validated_data["status"],
            user=request.user,
        )
        return Response(RoasteryPurchaseOrderSerializer(order).data)

    @action(detail=True, methods=["post"], url_path="payment")
    def set_payment_status(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            update_order_payment_status,
            order=self.get_object(),
            payment_status=serializer.validated_data["payment_status"],
        )
        return Response(RoasteryPurchaseOrderSerializer(order).data)


class RoasteryReviewViewSet(RoasteryAccessMixin, viewsets.ReadOnlyModelViewSet):
    """Reviews of the roastery's products, with moderation and replies."""

    serializer_class = RoasteryManagedReviewSerializer

    def get_queryset(self):
        queryset = RoasteryProductReview.objects.filter(
            roastery_product__roastery=self.membership.roastery
        ).select_related("user", "roastery_product")
        status_value = self.request.query_params.get("status")
        if status_value:
            if status_value not in RoasteryProductReview.Status.values:
                raise ValidationError({"status": "وضعیت نظر معتبر نیست."})
            queryset = queryset.filter(status=status_value)
        return queryset

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        review = run_service(
            moderate_review,
            review=self.get_object(),
            status=RoasteryProductReview.Status.APPROVED,
        )
        return Response(RoasteryManagedReviewSerializer(review).data)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        review = run_service(
            moderate_review,
            review=self.get_object(),
            status=RoasteryProductReview.Status.REJECTED,
        )
        return Response(RoasteryManagedReviewSerializer(review).data)

    @action(detail=True, methods=["post"], url_path="reply")
    def reply(self, request, pk=None):
        serializer = RoasteryReviewReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = run_service(
            reply_to_review,
            review=self.get_object(),
            reply=serializer.validated_data["reply"],
        )
        return Response(RoasteryManagedReviewSerializer(review).data)


def _inventory_filters(request):
    """Parse the inventory report filters shared by the inventory views."""
    low_stock_raw = request.query_params.get("low_stock")
    low_stock = None
    if low_stock_raw is not None:
        if low_stock_raw.lower() == "true":
            low_stock = True
        elif low_stock_raw.lower() == "false":
            low_stock = False
        else:
            raise ValidationError(
                {"low_stock": "مقدار فیلتر کمبود موجودی معتبر نیست."}
            )
    raw_threshold = request.query_params.get("threshold")
    threshold = None
    if raw_threshold not in (None, ""):
        try:
            threshold = int(raw_threshold)
        except (TypeError, ValueError):
            raise ValidationError(
                {"threshold": "حد موجودی کم باید عدد صحیح نامنفی باشد."}
            )
        if threshold < 0:
            raise ValidationError(
                {"threshold": "حد موجودی کم باید عدد صحیح نامنفی باشد."}
            )
    return low_stock, threshold


INVENTORY_EXPORT_HEADERS = [
    "شناسه بسته",
    "نام محصول",
    "کد محصول",
    "بسته",
    "موجودی",
    "کمبود موجودی",
    "قیمت",
    "ارزش موجودی",
]


def _inventory_export_rows(report):
    return [
        [
            row["variant_id"],
            row["product_name"],
            row["product_code"],
            row["package_size"],
            row["stock_quantity"],
            "بله" if row["is_low_stock"] else "خیر",
            row["price"],
            row["stock_value"],
        ]
        for row in report["variants"]
    ]


class RoasteryInventoryViewSet(RoasteryAccessMixin, viewsets.ViewSet):
    """Roastery stock: balances report, adjustments and the movement ledger."""

    def list(self, request):
        low_stock, threshold = _inventory_filters(request)
        options = {
            "roastery": self.membership.roastery,
            "low_stock": low_stock,
            "search": request.query_params.get("search", ""),
        }
        if threshold is not None:
            options["low_stock_threshold"] = threshold
        report = run_service(build_roastery_inventory_report, **options)
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename="roastery-inventory",
                headers=INVENTORY_EXPORT_HEADERS,
                rows=_inventory_export_rows(report),
            )
        return Response(report)

    def adjust(self, request, pk=None):
        variant = get_object_or_404(
            RoasteryProductVariant.objects.select_related("roastery_product"),
            pk=pk,
            roastery_product__roastery=self.membership.roastery,
        )
        serializer = RoasteryStockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = run_service(
            adjust_roastery_variant_stock,
            variant=variant,
            delta=serializer.validated_data["delta"],
            note=serializer.validated_data.get("note", ""),
            user=request.user,
        )
        return Response(RoasteryProductVariantSerializer(updated).data)

    def movements(self, request):
        queryset = (
            RoasteryInventoryMovement.objects.filter(
                roastery=self.membership.roastery
            )
            .select_related("variant__roastery_product", "created_by")
            .order_by("-created_at", "-id")
        )
        variant_id = request.query_params.get("variant")
        if variant_id:
            if not variant_id.isdigit():
                raise ValidationError({"variant": "شناسه بسته معتبر نیست."})
            queryset = queryset.filter(variant_id=int(variant_id))
        movement_type = request.query_params.get("type")
        if movement_type:
            if movement_type not in RoasteryInventoryMovement.Type.values:
                raise ValidationError({"type": "نوع گردش موجودی معتبر نیست."})
            queryset = queryset.filter(movement_type=movement_type)
        return Response(RoasteryInventoryMovementSerializer(queryset, many=True).data)


class RoasteryReportViewSet(RoasteryAccessMixin, viewsets.ViewSet):
    """Sales, inventory and outstanding receivables reports with CSV/XLSX export."""

    def sales(self, request):
        from_date, to_date = run_service(
            parse_roastery_report_range, query_params=request.query_params
        )
        report = build_roastery_sales_report(
            roastery=self.membership.roastery,
            from_date=from_date,
            to_date=to_date,
        )
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename=f"roastery-sales-{report['from']}-{report['to']}",
                headers=[
                    "نام محصول",
                    "بسته",
                    "تعداد سفارش",
                    "تعداد فروش",
                    "درآمد",
                ],
                rows=[
                    [
                        row["product_name"],
                        row["package_size"],
                        row["order_count"],
                        row["quantity"],
                        row["revenue"],
                    ]
                    for row in report["products"]
                ],
            )
        return Response(report)

    def inventory(self, request):
        low_stock, threshold = _inventory_filters(request)
        options = {
            "roastery": self.membership.roastery,
            "low_stock": low_stock,
            "search": request.query_params.get("search", ""),
        }
        if threshold is not None:
            options["low_stock_threshold"] = threshold
        report = run_service(build_roastery_inventory_report, **options)
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename="roastery-inventory-report",
                headers=INVENTORY_EXPORT_HEADERS,
                rows=_inventory_export_rows(report),
            )
        return Response(report)

    def outstanding(self, request):
        report = build_roastery_outstanding_report(roastery=self.membership.roastery)
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename="roastery-outstanding",
                headers=["نوع خریدار", "نام خریدار", "تعداد سفارش", "مبلغ بدهی"],
                rows=[
                    [
                        "کافه" if row["buyer_type"] == "cafe" else "مشتری",
                        row["buyer_name"],
                        row["order_count"],
                        row["outstanding"],
                    ]
                    for row in report["buyers"]
                ],
            )
        return Response(report)
