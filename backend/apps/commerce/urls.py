from django.urls import include, path
from config.routers import NoPutRouter
from .views import CatalogItemViewSet, DistributorOrderViewSet, DistributorProductViewSet, DistributorProfileView, DistributorReturnViewSet

router = NoPutRouter()
router.register("catalog", CatalogItemViewSet, basename="commerce-catalog")
router.register("distributor/products", DistributorProductViewSet, basename="distributor-product")
router.register("distributor/orders", DistributorOrderViewSet, basename="distributor-order")
router.register("distributor/returns", DistributorReturnViewSet, basename="distributor-return")

urlpatterns = [
    path("distributor/me/", DistributorProfileView.as_view({"get": "list", "patch": "partial_update"}), name="distributor-me"),
    path("", include(router.urls)),
]
