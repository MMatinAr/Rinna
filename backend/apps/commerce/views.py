from decimal import InvalidOperation
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from apps.cafes.models import Cafe, CafeEmployee
from apps.roasteries.api_errors import run_service
from apps.roasteries.exports import export_response, parse_export_format
from .models import CatalogItem, Distributor, DistributorEmployee, DistributorInventoryMovement, DistributorInvoice, DistributorOrder, DistributorPayment, DistributorProduct, DistributorReturn
from .serializers import (
    CatalogItemSerializer,
    DistributorInvoiceIssueSerializer,
    DistributorInvoiceSerializer,
    DistributorOrderCreateSerializer,
    DistributorOrderSerializer,
    DistributorPaymentCreateSerializer,
    DistributorPaymentSerializer,
    DistributorProductSerializer,
    DistributorReturnReviewSerializer,
    DistributorReturnSerializer,
    DistributorSerializer,
)
from .services import (
    DISTRIBUTOR_PAYMENT_TERM_DAYS,
    adjust_distributor_stock,
    build_distributor_inventory_report,
    build_distributor_outstanding_report,
    build_distributor_sales_report,
    create_distributor_order,
    issue_distributor_invoice,
    parse_distributor_report_range,
    receive_distributor_order,
    record_distributor_payment,
    review_distributor_return,
    transition_distributor_order,
    update_distributor_product_price,
)

PAYMENT_WRITE_ROLES = {
    DistributorEmployee.Role.OWNER,
    DistributorEmployee.Role.SALES,
}


class DistributorAccessMixin:
    WORKSPACE_HEADER = "X-Distributor-Slug"
    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        memberships = DistributorEmployee.objects.select_related("distributor").filter(
            user=request.user, is_active=True
        )
        workspace_slug = (request.headers.get(self.WORKSPACE_HEADER) or "").strip()
        if workspace_slug:
            membership = memberships.filter(distributor__slug=workspace_slug).first()
            if membership is None:
                raise PermissionDenied("شما عضو شرکت پخش انتخاب‌شده نیستید.")
        else:
            candidates = list(memberships[:2])
            if not candidates:
                raise PermissionDenied("شما عضو یک شرکت پخش فعال نیستید.")
            if len(candidates) > 1:
                raise ValidationError(
                    "چند شرکت پخش فعال دارید؛ برای انتخاب شرکت هدر X-Distributor-Slug را مشخص کنید."
                )
            membership = candidates[0]
        self.membership = membership
        if self.membership is None or self.membership.distributor.status != Distributor.Status.ACTIVE:
            raise PermissionDenied("شما عضو یک شرکت پخش فعال نیستید.")

    def get_distributor(self):
        return self.membership.distributor


class CatalogItemViewSet(viewsets.ModelViewSet):
    """Shared catalog items; platform staff manage them, others read active ones."""

    serializer_class = CatalogItemSerializer

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAdminUser()]

    def get_queryset(self):
        if self.request.user.is_staff:
            queryset = CatalogItem.objects.all()
            is_active = self.request.query_params.get("is_active")
            if is_active in {"true", "false"}:
                queryset = queryset.filter(is_active=is_active == "true")
        else:
            queryset = CatalogItem.objects.filter(is_active=True)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(Q(name__icontains=search) | Q(sku__icontains=search) | Q(barcode__icontains=search))
        kind = self.request.query_params.get("kind")
        if kind:
            queryset = queryset.filter(kind=kind)
        return queryset

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


class DistributorProfileView(DistributorAccessMixin, viewsets.ViewSet):
    def list(self, request):
        return Response(DistributorSerializer(self.get_distributor()).data)

    def partial_update(self, request, pk=None):
        distributor = self.get_distributor()
        if self.membership.role != DistributorEmployee.Role.OWNER:
            raise PermissionDenied("فقط مالک شرکت پخش می‌تواند تنظیمات را تغییر دهد.")
        serializer = DistributorSerializer(distributor, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class DistributorProductViewSet(DistributorAccessMixin, viewsets.ModelViewSet):
    serializer_class = DistributorProductSerializer

    def get_queryset(self):
        queryset = DistributorProduct.objects.filter(distributor=self.get_distributor()).select_related("catalog_item")
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(Q(catalog_item__name__icontains=search) | Q(sku__icontains=search))
        return queryset

    def perform_create(self, serializer):
        if self.membership.role not in {DistributorEmployee.Role.OWNER, DistributorEmployee.Role.WAREHOUSE}:
            raise PermissionDenied("مجوز مدیریت کاتالوگ و موجودی را ندارید.")
        product = serializer.save(distributor=self.get_distributor())
        if product.stock_quantity:
            DistributorInventoryMovement.objects.create(
                product=product, movement_type=DistributorInventoryMovement.Type.OPENING,
                stock_delta=product.stock_quantity, stock_after=product.stock_quantity,
                reserved_after=product.reserved_quantity, note="موجودی اولیه هنگام ثبت کالا",
                created_by=self.request.user,
            )

    def perform_update(self, serializer):
        if self.membership.role not in {DistributorEmployee.Role.OWNER, DistributorEmployee.Role.WAREHOUSE}:
            raise PermissionDenied("مجوز مدیریت کاتالوگ و موجودی را ندارید.")
        instance = serializer.instance
        if "stock_quantity" in serializer.validated_data and serializer.validated_data["stock_quantity"] != instance.stock_quantity:
            raise ValidationError({"stock_quantity": "برای اصلاح موجودی از عملیات مستقل «اصلاح موجودی» استفاده کنید."})
        next_price = serializer.validated_data.get("price", instance.price)
        if next_price != instance.price:
            run_service(update_distributor_product_price, product=instance, new_price=next_price, user=self.request.user, note="تغییر قیمت از پنل شرکت پخش")
        serializer.save()

    def perform_destroy(self, instance):
        if self.membership.role != DistributorEmployee.Role.OWNER:
            raise PermissionDenied("فقط مالک شرکت پخش می‌تواند کالا را غیرفعال کند.")
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])

    @action(detail=True, methods=["post"], url_path="adjust-stock")
    def adjust_stock(self, request, pk=None):
        if self.membership.role not in {DistributorEmployee.Role.OWNER, DistributorEmployee.Role.WAREHOUSE}:
            raise PermissionDenied("مجوز اصلاح موجودی را ندارید.")
        product = self.get_object()
        try:
            delta = request.data.get("delta")
            note = str(request.data.get("note", "")).strip()
            if not note:
                return Response({"note": "علت اصلاح موجودی الزامی است."}, status=status.HTTP_400_BAD_REQUEST)
            updated = run_service(adjust_distributor_stock, product=product, delta=delta, user=request.user, note=note)
        except (TypeError, ValueError, InvalidOperation):
            return Response({"delta": "مقدار اصلاح معتبر نیست."}, status=status.HTTP_400_BAD_REQUEST)
        from .serializers import DistributorProductSerializer
        return Response(DistributorProductSerializer(updated).data)

    @action(detail=True, methods=["get"], url_path="price-history")
    def price_history(self, request, pk=None):
        product = self.get_object()
        from .serializers import DistributorPriceHistorySerializer
        rows = product.price_history.select_related("changed_by").all()
        return Response(DistributorPriceHistorySerializer(rows, many=True).data)

    @action(detail=True, methods=["get"], url_path="stock-movements")
    def stock_movements(self, request, pk=None):
        product = self.get_object()
        rows = product.movements.select_related("created_by").all()
        return Response([{
            "id": row.id, "type": row.movement_type, "stock_delta": row.stock_delta,
            "reserved_delta": row.reserved_delta, "stock_after": row.stock_after,
            "reserved_after": row.reserved_after, "reference": row.reference,
            "note": row.note, "created_by": row.created_by.get_full_name() or row.created_by.username,
            "created_at": row.created_at,
        } for row in rows])


class DistributorOrderViewSet(DistributorAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = DistributorOrderSerializer

    def get_queryset(self):
        queryset = DistributorOrder.objects.filter(distributor=self.get_distributor()).select_related("cafe").prefetch_related("items")
        status_value = self.request.query_params.get("status")
        if status_value:
            queryset = queryset.filter(status=status_value)
        return queryset

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        if self.membership.role not in {DistributorEmployee.Role.OWNER, DistributorEmployee.Role.SALES, DistributorEmployee.Role.WAREHOUSE, DistributorEmployee.Role.DELIVERY}:
            raise PermissionDenied("مجوز تغییر وضعیت سفارش را ندارید.")
        order = self.get_object()
        new_status = request.data.get("status")
        updated = run_service(transition_distributor_order, order=order, new_status=new_status, user=request.user)
        return Response(DistributorOrderSerializer(updated).data)

    def _invoice_queryset(self):
        return DistributorInvoice.objects.filter(
            distributor=self.get_distributor()
        ).select_related(
            "order", "cafe", "distributor", "issued_by"
        ).prefetch_related("order__items", "order__payments__recorded_by")

    @action(detail=True, methods=["get", "post"], url_path="invoice")
    def invoice(self, request, pk=None):
        order = self.get_object()
        if request.method == "POST":
            if self.membership.role not in PAYMENT_WRITE_ROLES:
                raise PermissionDenied("مجوز صدور صورت‌حساب را ندارید.")
            serializer = DistributorInvoiceIssueSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            invoice, created = run_service(
                issue_distributor_invoice,
                order=order,
                user=request.user,
                note=serializer.validated_data.get("note", ""),
            )
            invoice = self._invoice_queryset().get(pk=invoice.pk)
            return Response(
                DistributorInvoiceSerializer(invoice).data,
                status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )
        invoice = self._invoice_queryset().filter(order=order).first()
        if invoice is None:
            return Response(
                {"detail": "صورت‌حسابی برای این سفارش صادر نشده است."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(DistributorInvoiceSerializer(invoice).data)

    @action(detail=True, methods=["get", "post"], url_path="payments")
    def payments(self, request, pk=None):
        order = self.get_object()
        if request.method == "POST":
            if self.membership.role not in PAYMENT_WRITE_ROLES:
                raise PermissionDenied("مجوز ثبت پرداخت را ندارید.")
            serializer = DistributorPaymentCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            payment = run_service(
                record_distributor_payment,
                order=order,
                user=request.user,
                amount=serializer.validated_data["amount"],
                method=serializer.validated_data.get(
                    "method", DistributorPayment.Method.CASH
                ),
                reference=serializer.validated_data.get("reference", ""),
                note=serializer.validated_data.get("note", ""),
                paid_at=serializer.validated_data.get("paid_at"),
            )
            payment = DistributorPayment.objects.select_related(
                "order", "cafe", "distributor", "recorded_by"
            ).get(pk=payment.pk)
            return Response(
                DistributorPaymentSerializer(payment).data,
                status=status.HTTP_201_CREATED,
            )
        rows = DistributorPayment.objects.filter(order=order).select_related(
            "order", "cafe", "distributor", "recorded_by"
        )
        return Response(DistributorPaymentSerializer(rows, many=True).data)


class DistributorInvoiceViewSet(DistributorAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = DistributorInvoiceSerializer

    def get_queryset(self):
        queryset = (
            DistributorInvoice.objects.filter(distributor=self.get_distributor())
            .select_related("order", "cafe", "distributor", "issued_by")
            .prefetch_related("order__items", "order__payments__recorded_by")
        )
        cafe_id = self.request.query_params.get("cafe")
        if cafe_id:
            if not cafe_id.isdigit():
                raise ValidationError({"cafe": "شناسه کافه معتبر نیست."})
            queryset = queryset.filter(cafe_id=int(cafe_id))
        payment_status = self.request.query_params.get("payment_status")
        if payment_status:
            if payment_status not in DistributorOrder.PaymentStatus.values:
                raise ValidationError({"payment_status": "وضعیت پرداخت معتبر نیست."})
            queryset = queryset.filter(order__payment_status=payment_status)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(invoice_number__icontains=search)
                | Q(order__order_number__icontains=search)
                | Q(cafe__name__icontains=search)
            )
        return queryset


class DistributorPaymentViewSet(DistributorAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = DistributorPaymentSerializer

    def get_queryset(self):
        queryset = DistributorPayment.objects.filter(
            distributor=self.get_distributor()
        ).select_related("order", "cafe", "distributor", "recorded_by")
        cafe_id = self.request.query_params.get("cafe")
        if cafe_id:
            if not cafe_id.isdigit():
                raise ValidationError({"cafe": "شناسه کافه معتبر نیست."})
            queryset = queryset.filter(cafe_id=int(cafe_id))
        order_id = self.request.query_params.get("order")
        if order_id:
            if not order_id.isdigit():
                raise ValidationError({"order": "شناسه سفارش معتبر نیست."})
            queryset = queryset.filter(order_id=int(order_id))
        method = self.request.query_params.get("method")
        if method:
            if method not in DistributorPayment.Method.values:
                raise ValidationError({"method": "روش پرداخت معتبر نیست."})
            queryset = queryset.filter(method=method)
        return queryset


DISTRIBUTOR_INVENTORY_EXPORT_HEADERS = [
    "شناسه کالا",
    "نام کالا",
    "کد کالا",
    "بسته",
    "موجودی",
    "رزروشده",
    "قابل فروش",
    "حد هشدار",
    "کمبود موجودی",
    "قیمت",
    "ارزش موجودی",
]


def _distributor_inventory_rows(report):
    return [
        [
            row["product_id"],
            row["product_name"],
            row["sku"],
            row["package_label"],
            row["stock_quantity"],
            row["reserved_quantity"],
            row["available_quantity"],
            row["low_stock_threshold"],
            "بله" if row["is_low_stock"] else "خیر",
            row["price"],
            row["stock_value"],
        ]
        for row in report["products"]
    ]


class DistributorReportViewSet(DistributorAccessMixin, viewsets.ViewSet):
    """Distributor sales, inventory and outstanding-balance reports."""

    def _inventory_low_stock(self, request):
        raw = request.query_params.get("low_stock")
        if raw is None or raw == "":
            return None
        if raw.lower() == "true":
            return True
        if raw.lower() == "false":
            return False
        raise ValidationError({"low_stock": "مقدار فیلتر کمبود موجودی معتبر نیست."})

    def sales(self, request):
        from_date, to_date = run_service(
            parse_distributor_report_range, query_params=request.query_params
        )
        report = build_distributor_sales_report(
            distributor=self.get_distributor(), from_date=from_date, to_date=to_date
        )
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename=f"distributor-sales-{report['from']}-{report['to']}",
                headers=[
                    "نام محصول",
                    "کد کالا",
                    "بسته",
                    "تعداد سفارش",
                    "مقدار فروش",
                    "درآمد",
                ],
                rows=[
                    [
                        row["product_name"],
                        row["sku"],
                        row["package_label"],
                        row["order_count"],
                        row["quantity"],
                        row["revenue"],
                    ]
                    for row in report["products"]
                ],
            )
        return Response(report)

    def inventory(self, request):
        report = build_distributor_inventory_report(
            distributor=self.get_distributor(),
            low_stock=self._inventory_low_stock(request),
            search=request.query_params.get("search", ""),
        )
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename="distributor-inventory",
                headers=DISTRIBUTOR_INVENTORY_EXPORT_HEADERS,
                rows=_distributor_inventory_rows(report),
            )
        return Response(report)

    def outstanding(self, request):
        raw_term = request.query_params.get("term_days")
        term_days = DISTRIBUTOR_PAYMENT_TERM_DAYS
        if raw_term not in (None, ""):
            if not raw_term.isdigit():
                raise ValidationError(
                    {"term_days": "مهلت پرداخت باید عدد صحیح نامنفی باشد."}
                )
            term_days = int(raw_term)
        report = run_service(
            build_distributor_outstanding_report,
            distributor=self.get_distributor(),
            term_days=term_days,
        )
        export = parse_export_format(request.query_params)
        if export:
            return export_response(
                export,
                base_filename="distributor-outstanding",
                headers=[
                    "شماره سفارش",
                    "کافه",
                    "وضعیت",
                    "وضعیت پرداخت",
                    "شماره صورت‌حساب",
                    "مبلغ کل",
                    "اعتبار مرجوعی",
                    "مبلغ خالص",
                    "پرداخت‌شده",
                    "مانده بدهی",
                    "تاریخ تحویل",
                    "سررسید",
                    "روز تأخیر",
                ],
                rows=[
                    [
                        row["order_number"],
                        row["cafe_name"],
                        row["status"],
                        row["payment_status"],
                        row["invoice_number"],
                        row["total"],
                        row["return_credit"],
                        row["net_total"],
                        row["paid_amount"],
                        row["balance"],
                        row["delivered_at"],
                        row["due_date"],
                        row["days_overdue"],
                    ]
                    for row in report["orders"]
                ],
            )
        return Response(report)


class DistributorReturnViewSet(DistributorAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = DistributorReturnSerializer

    def get_queryset(self):
        return (
            DistributorReturn.objects.filter(distributor=self.get_distributor())
            .select_related("order", "cafe", "distributor", "requested_by", "reviewed_by")
            .prefetch_related("items__order_item")
            .order_by("-created_at", "-id")
        )

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        if self.membership.role not in {
            DistributorEmployee.Role.OWNER,
            DistributorEmployee.Role.SALES,
            DistributorEmployee.Role.WAREHOUSE,
        }:
            raise PermissionDenied("مجوز بررسی مرجوعی را ندارید.")
        return_request = self.get_object()
        serializer = DistributorReturnReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = run_service(
            review_distributor_return,
            return_request=return_request,
            user=request.user,
            action=serializer.validated_data["action"],
            note=serializer.validated_data.get("note", ""),
        )
        return Response(DistributorReturnSerializer(updated).data)


class CafeProcurementViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]
    PROCUREMENT_ROLES = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    cafe = None
    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.membership = CafeEmployee.objects.select_related("cafe").filter(
            user=request.user, is_active=True, cafe__slug=self.kwargs["cafe_slug"]
        ).first()
        if self.membership is None or self.membership.cafe.status != Cafe.Status.ACTIVE:
            raise PermissionDenied("شما عضو این کافه فعال نیستید.")
        if self.membership.role not in self.PROCUREMENT_ROLES:
            raise PermissionDenied("فقط مدیر یا حسابدار کافه به این بخش دسترسی دارد.")
        self.cafe = self.membership.cafe

    def list(self, request, *args, **kwargs):
        queryset = DistributorProduct.objects.filter(
            is_active=True, distributor__status=Distributor.Status.ACTIVE,
            catalog_item__is_active=True,
        ).select_related("distributor", "catalog_item").order_by("catalog_item__name")
        search = request.query_params.get("search")
        if search:
            queryset = queryset.filter(Q(catalog_item__name__icontains=search) | Q(sku__icontains=search) | Q(distributor__name__icontains=search))
        return Response([{
            "id": p.id, "distributor_id": p.distributor_id, "distributor_name": p.distributor.name,
            "catalog_item_id": p.catalog_item_id, "name": p.catalog_item.name, "category": p.catalog_item.category,
            "unit": p.catalog_item.base_unit, "package_label": p.package_label, "sku": p.sku,
            "price": p.price, "available_quantity": p.available_quantity,
            "minimum_order_quantity": p.minimum_order_quantity, "city": p.distributor.city,
        } for p in queryset])

    def create(self, request, *args, **kwargs):
        serializer = DistributorOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        distributor = get_object_or_404(Distributor, pk=serializer.validated_data["distributor_id"], status=Distributor.Status.ACTIVE)
        order = run_service(create_distributor_order,
            cafe=self.cafe, user=request.user, distributor=distributor,
            items=serializer.validated_data["items"],
            delivery_address=serializer.validated_data.get("delivery_address", ""),
            requested_delivery_date=serializer.validated_data.get("requested_delivery_date"),
            notes=serializer.validated_data.get("notes", ""),
            idempotency_key=request.headers.get("Idempotency-Key", "")[:100],
        )
        return Response(DistributorOrderSerializer(order).data, status=status.HTTP_201_CREATED)

    def my_orders(self, request, *args, **kwargs):
        queryset = DistributorOrder.objects.filter(cafe=self.cafe).select_related("distributor").prefetch_related("items").order_by("-created_at")
        status_value = request.query_params.get("status")
        if status_value:
            queryset = queryset.filter(status=status_value)
        return Response(DistributorOrderSerializer(queryset, many=True).data)

    def invoices(self, request, *args, **kwargs):
        queryset = (
            DistributorInvoice.objects.filter(cafe=self.cafe)
            .select_related("order", "cafe", "distributor", "issued_by")
            .prefetch_related("order__items", "order__payments__recorded_by")
        )
        return Response(DistributorInvoiceSerializer(queryset, many=True).data)

    def receive(self, request, pk=None, *args, **kwargs):
        order = get_object_or_404(DistributorOrder, pk=pk, cafe=self.cafe)
        updated = run_service(receive_distributor_order, order=order, user=request.user)
        return Response(DistributorOrderSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None, *args, **kwargs):
        order = get_object_or_404(DistributorOrder, pk=pk, cafe=self.cafe)
        if order.status not in {DistributorOrder.Status.PENDING, DistributorOrder.Status.ACCEPTED, DistributorOrder.Status.PROCESSING}:
            return Response({"detail": "این سفارش در وضعیت فعلی قابل لغو نیست."}, status=status.HTTP_400_BAD_REQUEST)
        updated = run_service(transition_distributor_order, order=order, new_status=DistributorOrder.Status.CANCELLED, user=request.user)
        return Response(DistributorOrderSerializer(updated).data)
