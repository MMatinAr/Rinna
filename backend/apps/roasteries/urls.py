from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .public_views import PublicRoasteryPartnershipRequestViewSet
from .views import (
    RoasteryEmployeeViewSet,
    RoasteryOrderViewSet,
    RoasteryProductVariantViewSet,
    RoasteryProductViewSet,
    RoasteryShippingMethodViewSet,
    RoasteryViewSet,
)

router = SimpleRouter()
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
        RoasteryViewSet.as_view({"get": "me", "put": "me", "patch": "me"}),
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
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="roastery-variant-detail",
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
