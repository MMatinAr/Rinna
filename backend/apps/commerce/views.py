from decimal import InvalidOperation
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from apps.cafes.models import Cafe, CafeEmployee
from apps.roasteries.api_errors import run_service
from .models import CatalogItem, Distributor, DistributorEmployee, DistributorInventoryMovement, DistributorOrder, DistributorProduct, DistributorReturn
from .serializers import CatalogItemSerializer, DistributorOrderCreateSerializer, DistributorOrderSerializer, DistributorProductSerializer, DistributorReturnReviewSerializer, DistributorReturnSerializer, DistributorSerializer
from .services import adjust_distributor_stock, create_distributor_order, receive_distributor_order, review_distributor_return, transition_distributor_order, update_distributor_product_price


class DistributorAccessMixin:
    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.membership = (
            DistributorEmployee.objects.select_related("distributor")
            .filter(user=request.user, is_active=True)
            .first()
        )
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
    cafe = None
    membership = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.membership = CafeEmployee.objects.select_related("cafe").filter(
            user=request.user, is_active=True, cafe__slug=self.kwargs["cafe_slug"]
        ).first()
        if self.membership is None or self.membership.cafe.status != Cafe.Status.ACTIVE:
            raise PermissionDenied("شما عضو این کافه فعال نیستید.")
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
        if self.membership.role not in {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}:
            raise PermissionDenied("فقط مدیر یا حسابدار کافه می‌تواند سفارش خرید ثبت کند.")
        order = run_service(create_distributor_order,
            cafe=self.cafe, user=request.user, distributor=distributor,
            items=serializer.validated_data["items"],
            delivery_address=serializer.validated_data.get("delivery_address", ""),
            requested_delivery_date=serializer.validated_data.get("requested_delivery_date"),
            notes=serializer.validated_data.get("notes", ""),
            shipping_fee=serializer.validated_data["shipping_fee"],
            idempotency_key=request.headers.get("Idempotency-Key", "")[:100],
        )
        return Response(DistributorOrderSerializer(order).data, status=status.HTTP_201_CREATED)

    def my_orders(self, request, *args, **kwargs):
        queryset = DistributorOrder.objects.filter(cafe=self.cafe).select_related("distributor").prefetch_related("items").order_by("-created_at")
        status_value = request.query_params.get("status")
        if status_value:
            queryset = queryset.filter(status=status_value)
        return Response(DistributorOrderSerializer(queryset, many=True).data)

    def receive(self, request, pk=None, *args, **kwargs):
        if self.membership.role not in {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}:
            raise PermissionDenied("فقط مدیر یا حسابدار کافه می‌تواند دریافت کالا را تأیید کند.")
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
