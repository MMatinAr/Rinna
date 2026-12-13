from django.urls import path

from .public_views import (
    PublicRoasteryProductViewSet,
    PublicRoasteryShippingMethodViewSet,
    PublicRoasteryViewSet,
    RoasteryProductReviewViewSet,
)

urlpatterns = [
    path(
        "roasteries/",
        PublicRoasteryViewSet.as_view({"get": "list"}),
        name="market-roastery-list",
    ),
    path(
        "roasteries/<str:slug>/",
        PublicRoasteryViewSet.as_view({"get": "retrieve"}),
        name="market-roastery-detail",
    ),
    path(
        "roastery-products/",
        PublicRoasteryProductViewSet.as_view({"get": "list"}),
        name="market-roastery-product-list",
    ),
    path(
        "roastery-products/<int:pk>/",
        PublicRoasteryProductViewSet.as_view({"get": "retrieve"}),
        name="market-roastery-product-detail",
    ),
    path(
        "roastery-products/<int:product_pk>/reviews/",
        RoasteryProductReviewViewSet.as_view({"get": "list", "post": "create"}),
        name="market-roastery-review-list",
    ),
    path(
        "roastery-products/<int:product_pk>/reviews/<int:pk>/",
        RoasteryProductReviewViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="market-roastery-review-detail",
    ),
    path(
        "roastery-shipping-methods/",
        PublicRoasteryShippingMethodViewSet.as_view({"get": "list"}),
        name="market-roastery-shipping-method-list",
    ),
]
