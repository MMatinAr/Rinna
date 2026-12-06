from django.urls import path

from .views import ProductListView, SupplierListView

urlpatterns = [
    path("marketplace/products/", ProductListView.as_view(), name="marketplace-products"),
    path("marketplace/suppliers/", SupplierListView.as_view(), name="marketplace-suppliers"),
]
