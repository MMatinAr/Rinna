from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CatalogItemViewSet, DistributorOrderViewSet, DistributorProductViewSet, DistributorProfileView

router = DefaultRouter()
router.register("catalog", CatalogItemViewSet, basename="commerce-catalog")
router.register("distributor/products", DistributorProductViewSet, basename="distributor-product")
router.register("distributor/orders", DistributorOrderViewSet, basename="distributor-order")

urlpatterns = [
    path("distributor/me/", DistributorProfileView.as_view({"get": "list", "patch": "partial_update"}), name="distributor-me"),
    path("", include(router.urls)),
]
