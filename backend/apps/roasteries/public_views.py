from decimal import Decimal, InvalidOperation

from django.db.models import Exists, F, Min, OuterRef, Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.fields import BooleanField
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .api_errors import run_service
from .models import (
    Roastery,
    RoasteryPartnershipRequest,
    RoasteryProductReview,
    RoasteryProductVariant,
    RoasteryShippingMethod,
)
from .serializers import (
    PublicRoasteryDetailSerializer,
    PublicRoasteryProductSerializer,
    PublicRoasterySerializer,
    PublicRoasteryShippingMethodSerializer,
    RoasteryPartnershipRequestCreateSerializer,
    RoasteryPartnershipRequestSerializer,
    RoasteryProductReviewSerializer,
    RoasteryProductReviewWriteSerializer,
)
from .services import (
    add_review,
    buyer_visible_products,
    buyer_visible_roasteries,
    update_review,
)


def decimal_param(params, name):
    value = params.get(name)
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        raise ValidationError({name: "مبلغ باید عدد معتبر باشد."})


def boolean_param(params, name):
    value = params.get(name)
    if not value:
        return False
    try:
        return BooleanField().to_internal_value(value)
    except ValidationError:
        raise ValidationError({name: "مقدار باید true یا false باشد."})


class PublicRoasteryViewSet(viewsets.ReadOnlyModelViewSet):
    """Buyer-facing directory of active roasteries."""

    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"

    def get_serializer_class(self):
        if self.action == "retrieve":
            return PublicRoasteryDetailSerializer
        return PublicRoasterySerializer

    def get_queryset(self):
        queryset = buyer_visible_roasteries()
        if self.action != "list":
            return queryset

        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(city__icontains=search)
            )
        return queryset.order_by("name", "id")


class PublicRoasteryProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Buyer-facing catalog; the owner workspace lives in views.py."""

    serializer_class = PublicRoasteryProductSerializer
    permission_classes = [permissions.AllowAny]

    SORT_ORDERS = {
        "newest": ("-created_at", "-id"),
        "roast": (F("roasted_at").desc(nulls_last=True), "-id"),
        "price_asc": (F("lowest_price").asc(nulls_last=True), "-id"),
        "price_desc": (F("lowest_price").desc(nulls_last=True), "-id"),
    }

    def get_queryset(self):
        queryset = buyer_visible_products()
        if self.action != "list":
            return queryset

        params = self.request.query_params

        search = params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)

        for field in ("roast_level", "origin_type"):
            value = params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})

        coffee_type = params.get("coffee_type")
        if coffee_type:
            queryset = queryset.filter(coffee_type__iexact=coffee_type)

        roastery = params.get("roastery")
        if roastery:
            if not roastery.isdigit():
                raise ValidationError({"roastery": "شناسهٔ رستری باید عدد باشد."})
            queryset = queryset.filter(roastery_id=roastery)

        roastery_slug = params.get("roastery_slug")
        if roastery_slug:
            queryset = queryset.filter(roastery__slug=roastery_slug)

        # A price range and the stock filter must hold for one and the same package.
        variant_filters = {}
        min_price = decimal_param(params, "min_price")
        max_price = decimal_param(params, "max_price")
        if min_price is not None:
            variant_filters["price__gte"] = min_price
        if max_price is not None:
            variant_filters["price__lte"] = max_price
        if boolean_param(params, "in_stock"):
            variant_filters["stock_quantity__gt"] = 0
        if variant_filters:
            queryset = queryset.filter(
                Exists(
                    RoasteryProductVariant.objects.filter(
                        roastery_product=OuterRef("pk"),
                        is_active=True,
                        **variant_filters,
                    )
                )
            )

        sort = params.get("sort") or "newest"
        if sort not in self.SORT_ORDERS:
            raise ValidationError({"sort": "مقدار مرتب‌سازی معتبر نیست."})
        if sort.startswith("price"):
            queryset = queryset.annotate(
                lowest_price=Min("variants__price", filter=Q(variants__is_active=True))
            )
        return queryset.order_by(*self.SORT_ORDERS[sort])


class RoasteryProductReviewViewSet(viewsets.ModelViewSet):
    """Reviews of one catalog product: anyone reads them, only its buyers write."""

    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    product = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.product = get_object_or_404(
            buyer_visible_products(), pk=self.kwargs["product_pk"]
        )

    def get_queryset(self):
        queryset = RoasteryProductReview.objects.filter(
            roastery_product=self.product
        ).select_related("user")
        if self.action in {"partial_update", "destroy"}:
            queryset = queryset.filter(user=self.request.user)
        elif self.request.user.is_authenticated:
            # Published reviews plus the caller's own review while pending.
            queryset = queryset.filter(
                Q(status=RoasteryProductReview.Status.APPROVED)
                | Q(user=self.request.user)
            )
        else:
            queryset = queryset.filter(
                status=RoasteryProductReview.Status.APPROVED
            )
        return queryset.order_by("-created_at", "-id")

    def get_serializer_class(self):
        if self.action in {"create", "partial_update"}:
            return RoasteryProductReviewWriteSerializer
        return RoasteryProductReviewSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = run_service(
            add_review,
            user=request.user,
            product=self.product,
            **serializer.validated_data,
        )
        return Response(
            RoasteryProductReviewSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        review = run_service(
            update_review, review=self.get_object(), **serializer.validated_data
        )
        return Response(RoasteryProductReviewSerializer(review).data)


class PublicRoasteryShippingMethodViewSet(viewsets.ReadOnlyModelViewSet):
    """Active shipping methods of one active roastery, for the buyer's checkout."""

    serializer_class = PublicRoasteryShippingMethodSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        params = self.request.query_params
        roastery = params.get("roastery")
        roastery_slug = params.get("roastery_slug")
        if not roastery and not roastery_slug:
            raise ValidationError({"roastery": "شناسه یا نامک رستری را مشخص کنید."})

        queryset = RoasteryShippingMethod.objects.filter(
            is_active=True, roastery__status=Roastery.Status.ACTIVE
        )
        if roastery:
            if not roastery.isdigit():
                raise ValidationError({"roastery": "شناسهٔ رستری باید عدد باشد."})
            queryset = queryset.filter(roastery_id=roastery)
        if roastery_slug:
            queryset = queryset.filter(roastery__slug=roastery_slug)
        return queryset


class PublicRoasteryPartnershipRequestViewSet(viewsets.ModelViewSet):
    """Signed-in user's roastery partnership request; only create and me are routed."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = RoasteryPartnershipRequestCreateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "partnership-requests"

    def get_throttles(self):
        if self.action != "create":
            return []
        return super().get_throttles()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        partnership_request = serializer.save(applicant=request.user)
        return Response(
            {
                "request_id": partnership_request.id,
                "status": partnership_request.status,
                "detail": "درخواست همکاری رستری ثبت شد و در انتظار بررسی مدیر است.",
            },
            status=status.HTTP_201_CREATED,
        )

    def me(self, request):
        """GET /roastery/partnership-requests/me/ — the caller's latest request."""
        latest = (
            RoasteryPartnershipRequest.objects.filter(applicant=request.user)
            .select_related("applicant", "reviewed_by")
            .order_by("-created_at", "-id")
            .first()
        )
        return Response(
            {
                "has_request": latest is not None,
                "request": (
                    RoasteryPartnershipRequestSerializer(latest).data
                    if latest is not None
                    else None
                ),
            }
        )
