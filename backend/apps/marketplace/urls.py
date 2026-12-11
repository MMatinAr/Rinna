from django.urls import path

from .views import ProductViewSet, SupplierViewSet

urlpatterns = [
    path(
        "marketplace/products/",
        ProductViewSet.as_view({"get": "list"}),
        name="marketplace-products",
    ),
    path(
        "marketplace/suppliers/",
        SupplierViewSet.as_view({"get": "list"}),
        name="marketplace-suppliers",
    ),
]
