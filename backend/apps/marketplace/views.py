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
