from django.urls import include, path

from config.routers import NoPutRouter

from .public_views import PublicRoasteryPartnershipRequestViewSet
from .views import (
    RoasteryEmployeeViewSet,
    RoasteryInventoryViewSet,
    RoasteryOrderViewSet,
    RoasteryProductVariantViewSet,
    RoasteryProductViewSet,
    RoasteryReportViewSet,
    RoasteryShippingMethodViewSet,
    RoasteryViewSet,
)

router = NoPutRouter()
router.register("products", RoasteryProductViewSet, basename="roastery-product")
router.register(
    "shipping-methods",
    RoasteryShippingMethodViewSet,
    basename="roastery-shipping-method",
)
router.register("employees", RoasteryEmployeeViewSet, basename="roastery-employee")

urlpatterns = [
    path(
        "me/",
        RoasteryViewSet.as_view({"get": "me", "patch": "me"}),
        name="roastery-me",
    ),
    path(
        "products/<int:product_pk>/variants/",
        RoasteryProductVariantViewSet.as_view({"get": "list", "post": "create"}),
        name="roastery-variant-list",
    ),
    path(
        "products/<int:product_pk>/variants/<int:pk>/",
        RoasteryProductVariantViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="roastery-variant-detail",
    ),
    path(
        "products/<int:product_pk>/variants/<int:pk>/stock-movements/",
        RoasteryProductVariantViewSet.as_view({"get": "stock_movements"}),
        name="roastery-variant-stock-movements",
    ),
    path(
        "inventory/",
        RoasteryInventoryViewSet.as_view({"get": "list"}),
        name="roastery-inventory",
    ),
    path(
        "inventory/movements/",
        RoasteryInventoryViewSet.as_view({"get": "movements"}),
        name="roastery-inventory-movements",
    ),
    path(
        "inventory/<int:pk>/adjustments/",
        RoasteryInventoryViewSet.as_view({"post": "adjust"}),
        name="roastery-inventory-adjust",
    ),
    path(
        "reports/sales/",
        RoasteryReportViewSet.as_view({"get": "sales"}),
        name="roastery-report-sales",
    ),
    path(
        "reports/inventory/",
        RoasteryReportViewSet.as_view({"get": "inventory"}),
        name="roastery-report-inventory",
    ),
    path(
        "reports/outstanding/",
        RoasteryReportViewSet.as_view({"get": "outstanding"}),
        name="roastery-report-outstanding",
    ),
    path(
        "partnership-requests/",
        PublicRoasteryPartnershipRequestViewSet.as_view({"post": "create"}),
        name="roastery-partnership-request-create",
    ),
    path(
        "orders/",
        RoasteryOrderViewSet.as_view({"get": "list"}),
        name="roastery-order-list",
    ),
    path(
        "orders/<int:pk>/",
        RoasteryOrderViewSet.as_view({"get": "retrieve"}),
        name="roastery-order-detail",
    ),
    path(
        "orders/<int:pk>/status/",
        RoasteryOrderViewSet.as_view({"post": "set_status"}),
        name="roastery-order-status",
    ),
    path("", include(router.urls)),
]
