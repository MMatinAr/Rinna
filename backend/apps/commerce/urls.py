from django.urls import include, path
from config.routers import NoPutRouter
from .views import (
    CatalogItemViewSet,
    DistributorInvoiceViewSet,
    DistributorOrderViewSet,
    DistributorPaymentViewSet,
    DistributorProductViewSet,
    DistributorProfileView,
    DistributorReportViewSet,
    DistributorReturnViewSet,
)

router = NoPutRouter()
router.register("catalog", CatalogItemViewSet, basename="commerce-catalog")
router.register("distributor/products", DistributorProductViewSet, basename="distributor-product")
router.register("distributor/orders", DistributorOrderViewSet, basename="distributor-order")
router.register("distributor/returns", DistributorReturnViewSet, basename="distributor-return")
router.register("distributor/invoices", DistributorInvoiceViewSet, basename="distributor-invoice")
router.register("distributor/payments", DistributorPaymentViewSet, basename="distributor-payment")

urlpatterns = [
    path("distributor/me/", DistributorProfileView.as_view({"get": "list", "patch": "partial_update"}), name="distributor-me"),
    path(
        "distributor/reports/sales/",
        DistributorReportViewSet.as_view({"get": "sales"}),
        name="distributor-report-sales",
    ),
    path(
        "distributor/reports/inventory/",
        DistributorReportViewSet.as_view({"get": "inventory"}),
        name="distributor-report-inventory",
    ),
    path(
        "distributor/reports/outstanding/",
        DistributorReportViewSet.as_view({"get": "outstanding"}),
        name="distributor-report-outstanding",
    ),
    path("", include(router.urls)),
]
