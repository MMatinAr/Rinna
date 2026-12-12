from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .models import Roastery, RoasteryShippingMethod
from .serializers import (
    PublicRoasteryProductSerializer,
    PublicRoasteryShippingMethodSerializer,
    RoasteryPartnershipRequestCreateSerializer,
)
from .services import buyer_visible_products


class PublicRoasteryProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Buyer-facing catalog; the owner workspace lives in views.py."""

    serializer_class = PublicRoasteryProductSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = buyer_visible_products()
        params = self.request.query_params

        search = params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)

        for field in ("roast_level", "origin_type"):
            value = params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})

        roastery = params.get("roastery")
        if roastery:
            if not roastery.isdigit():
                raise ValidationError({"roastery": "شناسهٔ رستری باید عدد باشد."})
            queryset = queryset.filter(roastery_id=roastery)

        roastery_slug = params.get("roastery_slug")
        if roastery_slug:
            queryset = queryset.filter(roastery__slug=roastery_slug)

        return queryset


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
    """Anonymous submission of a roastery partnership request; only create is routed."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = RoasteryPartnershipRequestCreateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "partnership-requests"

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
