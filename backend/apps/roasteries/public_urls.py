from django.urls import path

from .public_views import (
    PublicRoasteryProductViewSet,
    PublicRoasteryShippingMethodViewSet,
)

urlpatterns = [
    path(
        "roastery-products/",
        PublicRoasteryProductViewSet.as_view({"get": "list"}),
        name="market-roastery-product-list",
    ),
    path(
        "roastery-shipping-methods/",
        PublicRoasteryShippingMethodViewSet.as_view({"get": "list"}),
        name="market-roastery-shipping-method-list",
    ),
]
