from django.db.models import Q
from rest_framework import permissions, viewsets

from .models import Product, Supplier
from .serializers import ProductSerializer, SupplierSerializer


class PublicModelViewSet(viewsets.ModelViewSet):
    """Public catalog endpoints return raw arrays, not paginated envelopes."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    pagination_class = None


class ProductViewSet(PublicModelViewSet):
    serializer_class = ProductSerializer

    def get_queryset(self):
        queryset = Product.objects.filter(is_active=True).select_related(
            "supplier", "category"
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(category__name__icontains=search)
                | Q(supplier__name__icontains=search)
            )
        category = self.request.query_params.get("category", "").strip()
        if category and category != "همه":
            queryset = queryset.filter(category__name=category)
        return queryset


class SupplierViewSet(PublicModelViewSet):
    serializer_class = SupplierSerializer

    def get_queryset(self):
        queryset = Supplier.objects.filter(is_active=True)
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(name__icontains=search)
        return queryset


from django.contrib.auth import get_user_model
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.commerce.models import Distributor
from apps.roasteries.api_errors import run_service

from .models import (
    Business,
    BusinessDistributor,
    BusinessProduct,
    WholesaleCart,
    WholesaleCartItem,
    WholesaleOrder,
    WholesaleReview,
)
from .serializers import (
    AdminDistributorSerializer,
    AdminOrderStatusSerializer,
    BusinessDistributorSerializer,
    BusinessOwnerUpdateSerializer,
    BusinessProductSerializer,
    BusinessSerializer,
    CartItemInputSerializer,
    CartItemQuantitySerializer,
    WholesaleCartSerializer,
    WholesaleOrderCreateSerializer,
    WholesaleOrderSerializer,
    WholesaleReviewAdminSerializer,
    WholesaleReviewCreateSerializer,
    WholesaleReviewSerializer,
    PublicDistributorSerializer,
)
from .services import (
    add_cart_item,
    admin_cancel_order,
    admin_restore_order,
    attach_distributor,
    cancel_buyer_order,
    create_review,
    get_or_create_cart,
    place_order,
    set_cart_item_quantity,
    transition_order,
)

User = get_user_model()


def _cart_for(user):
    cart = get_or_create_cart(user)
    return (
        WholesaleCart.objects.prefetch_related(
            "items__product__business__distributors__distributor"
        )
        .select_related("buyer")
        .get(pk=cart.pk)
    )


def _business_queryset():
    return (
        Business.objects.select_related("owner")
        .prefetch_related("distributors__distributor", "reviews", "products")
    )


class PublicBusinessViewSet(PublicModelViewSet):
    serializer_class = BusinessSerializer

    def get_queryset(self):
        queryset = _business_queryset().filter(
            is_active=True, status=Business.Status.APPROVED
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(city__icontains=search)
                | Q(description__icontains=search)
            )
        city = self.request.query_params.get("city", "").strip()
        if city:
            queryset = queryset.filter(service_cities__icontains=city)
        return queryset


class PublicBusinessProductViewSet(PublicModelViewSet):
    serializer_class = BusinessProductSerializer

    def get_queryset(self):
        queryset = (
            BusinessProduct.objects.filter(
                is_active=True,
                business__is_active=True,
                business__status=Business.Status.APPROVED,
            )
            .select_related("business")
            .prefetch_related("business__distributors__distributor")
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(category__icontains=search)
                | Q(business__name__icontains=search)
            )
        category = self.request.query_params.get("category", "").strip()
        if category and category != "همه":
            queryset = queryset.filter(category=category)
        business = self.request.query_params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset


class WholesaleCartViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        return Response(WholesaleCartSerializer(_cart_for(request.user)).data)

    @action(detail=False, methods=["post"], url_path="items")
    def add_item(self, request):
        serializer = CartItemInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run_service(
            add_cart_item,
            user=request.user,
            product=serializer.validated_data["product"],
            quantity=serializer.validated_data["quantity"],
        )
        return Response(
            WholesaleCartSerializer(_cart_for(request.user)).data,
            status=status.HTTP_201_CREATED,
        )


class WholesaleCartItemViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return WholesaleCartItem.objects.filter(
            cart__buyer=self.request.user
        ).select_related("product__business")

    def partial_update(self, request, *args, **kwargs):
        item = self.get_object()
        serializer = CartItemQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run_service(
            set_cart_item_quantity,
            item=item,
            quantity=serializer.validated_data["quantity"],
        )
        return Response(WholesaleCartSerializer(_cart_for(request.user)).data)

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WholesaleOrderViewSet(viewsets.ModelViewSet):
    serializer_class = WholesaleOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            WholesaleOrder.objects.filter(buyer=self.request.user)
            .select_related("business", "review")
            .prefetch_related("items")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return WholesaleOrderCreateSerializer
        return WholesaleOrderSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            place_order, user=request.user, **serializer.validated_data
        )
        order = self.get_queryset().get(pk=order.pk)
        return Response(
            WholesaleOrderSerializer(order).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = run_service(cancel_buyer_order, order=self.get_object())
        order = self.get_queryset().get(pk=order.pk)
        return Response(WholesaleOrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        order = self.get_object()
        serializer = WholesaleReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = run_service(
            create_review,
            order=order,
            buyer=request.user,
            rating=serializer.validated_data["rating"],
            comment=serializer.validated_data["comment"],
        )
        return Response(
            WholesaleReviewSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )


class BusinessOwnerViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        queryset = _business_queryset().filter(owner=request.user)
        return Response(BusinessSerializer(queryset, many=True).data)

    def partial_update(self, request, pk=None):
        business = (
            Business.objects.filter(pk=pk, owner=request.user)
            .select_related("owner")
            .first()
        )
        if business is None:
            return Response(
                {"detail": "کسب‌وکار پیدا نشد."}, status=status.HTTP_404_NOT_FOUND
            )
        serializer = BusinessOwnerUpdateSerializer(
            business, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        refreshed = _business_queryset().get(pk=business.pk)
        return Response(BusinessSerializer(refreshed).data)


class BusinessOwnerProductViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessProductSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = (
            BusinessProduct.objects.filter(business__owner=self.request.user)
            .select_related("business")
            .prefetch_related("business__distributors__distributor")
        )
        business = self.request.query_params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset

    def perform_create(self, serializer):
        business = serializer.validated_data.get("business")
        if business is None or business.owner_id != self.request.user.id:
            raise PermissionDenied("این کسب‌وکار متعلق به شما نیست.")
        serializer.save()

    def perform_update(self, serializer):
        business = serializer.validated_data.get("business", serializer.instance.business)
        if business.owner_id != self.request.user.id:
            raise PermissionDenied("این کسب‌وکار متعلق به شما نیست.")
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        product = self.get_object()
        product.is_active = False
        product.save(update_fields=["is_active", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class BusinessOwnerOrderViewSet(viewsets.ModelViewSet):
    serializer_class = WholesaleOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = (
            WholesaleOrder.objects.filter(business__owner=self.request.user)
            .select_related("business", "review")
            .prefetch_related("items")
        )
        business = self.request.query_params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset

    @action(detail=True, methods=["post"])
    def status(self, request, pk=None):
        order = self.get_object()
        new_status = str(request.data.get("status", "")).strip()
        run_service(transition_order, order=order, new_status=new_status)
        order = self.get_queryset().get(pk=order.pk)
        return Response(WholesaleOrderSerializer(order).data)


class BusinessOwnerDistributorViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessDistributorSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = BusinessDistributor.objects.filter(
            business__owner=self.request.user
        ).select_related("business", "distributor")
        business = self.request.query_params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset

    def create(self, request, *args, **kwargs):
        business_id = str(request.data.get("business", "")).strip()
        distributor_id = str(request.data.get("distributor", "")).strip()
        business = Business.objects.filter(
            pk=int(business_id) if business_id.isdigit() else None,
            owner=request.user,
        ).first()
        if business is None:
            return Response(
                {"business": "کسب‌وکار پیدا نشد یا متعلق به شما نیست."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        distributor = Distributor.objects.filter(
            pk=int(distributor_id) if distributor_id.isdigit() else None
        ).first()
        if distributor is None:
            return Response(
                {"distributor": "شرکت پخش انتخاب‌شده پیدا نشد."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        link = run_service(
            attach_distributor,
            business=business,
            distributor=distributor,
            estimated_days=request.data.get("estimated_days", 2),
        )
        return Response(
            BusinessDistributorSerializer(link).data, status=status.HTTP_201_CREATED
        )


class AdminBusinessViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        queryset = _business_queryset().all()
        params = self.request.query_params
        status_value = params.get("status", "").strip()
        if status_value:
            queryset = queryset.filter(status=status_value)
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(city__icontains=search)
                | Q(owner_name__icontains=search)
                | Q(owner__username__icontains=search)
            )
        return queryset

    def _resolve_owner(self, request, required):
        username = str(request.data.get("owner_username", "")).strip()
        if not username:
            if required:
                return None, Response(
                    {"owner_username": "نام کاربری مدیر کسب‌وکار الزامی است."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return None, None
        user = User.objects.filter(username=username).first()
        if user is None:
            return None, Response(
                {"owner_username": "کاربری با این نام کاربری پیدا نشد."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return user, None

    def create(self, request, *args, **kwargs):
        owner, error = self._resolve_owner(request, required=True)
        if error is not None:
            return error
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        business = serializer.save(owner=owner)
        refreshed = _business_queryset().get(pk=business.pk)
        return Response(
            BusinessSerializer(refreshed).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        owner, error = self._resolve_owner(request, required=False)
        if error is not None:
            return error
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save() if owner is None else serializer.save(owner=owner)
        refreshed = _business_queryset().get(pk=instance.pk)
        return Response(BusinessSerializer(refreshed).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)


class AdminBusinessProductViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessProductSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        queryset = BusinessProduct.objects.select_related("business").prefetch_related(
            "business__distributors__distributor"
        )
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(category__icontains=search)
                | Q(business__name__icontains=search)
            )
        category = params.get("category", "").strip()
        if category and category != "همه":
            queryset = queryset.filter(category=category)
        business = params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset


class AdminWholesaleOrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WholesaleOrderSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        queryset = WholesaleOrder.objects.select_related(
            "business", "buyer", "review"
        ).prefetch_related("items")
        params = self.request.query_params
        status_value = params.get("status", "").strip()
        if status_value:
            queryset = queryset.filter(status=status_value)
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(buyer_name__icontains=search)
                | Q(buyer_phone__icontains=search)
                | Q(business__name__icontains=search)
            )
        business = params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset

    @action(detail=True, methods=["post"])
    def status(self, request, pk=None):
        order = self.get_object()
        serializer = AdminOrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data["action"] == "cancel":
            run_service(admin_cancel_order, order=order)
        else:
            run_service(admin_restore_order, order=order)
        order = self.get_queryset().get(pk=order.pk)
        return Response(WholesaleOrderSerializer(order).data)


class AdminWholesaleReviewViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WholesaleReviewAdminSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        queryset = WholesaleReview.objects.select_related(
            "business", "order", "buyer"
        )
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(comment__icontains=search)
                | Q(business__name__icontains=search)
                | Q(order__order_number__icontains=search)
            )
        business = params.get("business", "").strip()
        if business.isdigit():
            queryset = queryset.filter(business_id=int(business))
        return queryset


class PublicDistributorViewSet(PublicModelViewSet):
    serializer_class = PublicDistributorSerializer

    def get_queryset(self):
        return Distributor.objects.filter(status=Distributor.Status.ACTIVE)


class AdminDistributorViewSet(viewsets.ModelViewSet):
    serializer_class = AdminDistributorSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        queryset = Distributor.objects.select_related("owner")
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(city__icontains=search)
                | Q(province__icontains=search)
            )
        status_value = params.get("status", "").strip()
        if status_value:
            queryset = queryset.filter(status=status_value)
        return queryset


from .models import CoffeeMarketArticle
from .serializers import CoffeeMarketArticleSerializer, PublicCoffeeMarketArticleSerializer


class AdminCoffeeMarketArticleViewSet(viewsets.ModelViewSet):
    serializer_class = CoffeeMarketArticleSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = CoffeeMarketArticle.objects.all()


class PublicCoffeeMarketArticleViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublicCoffeeMarketArticleSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    pagination_class = None
    lookup_field = "slug"

    def get_queryset(self):
        queryset = CoffeeMarketArticle.objects.filter(
            status=CoffeeMarketArticle.Status.PUBLISHED
        ).order_by("-published_at", "-id")
        category = self.request.query_params.get("category", "").strip()
        if category:
            queryset = queryset.filter(category=category)
        return queryset
