from django.urls import path

from .views import (
    AdminCoffeeMarketArticleViewSet,
    AdminBusinessProductViewSet,
    AdminBusinessViewSet,
    AdminDistributorViewSet,
    AdminWholesaleOrderViewSet,
    AdminWholesaleReviewViewSet,
)

urlpatterns = [
    path("coffee-market/articles/", AdminCoffeeMarketArticleViewSet.as_view({"get": "list", "post": "create"}), name="admin-coffee-market-article-list"),
    path("coffee-market/articles/<int:pk>/", AdminCoffeeMarketArticleViewSet.as_view({"get": "retrieve", "patch": "partial_update", "put": "update", "delete": "destroy"}), name="admin-coffee-market-article-detail"),
    path(
        "marketplace/businesses/",
        AdminBusinessViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-marketplace-business-list",
    ),
    path(
        "marketplace/businesses/<int:pk>/",
        AdminBusinessViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "put": "update"}
        ),
        name="admin-marketplace-business-detail",
    ),
    path(
        "marketplace/products/",
        AdminBusinessProductViewSet.as_view({"get": "list"}),
        name="admin-marketplace-product-list",
    ),
    path(
        "marketplace/products/<int:pk>/",
        AdminBusinessProductViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="admin-marketplace-product-detail",
    ),
    path(
        "marketplace/orders/",
        AdminWholesaleOrderViewSet.as_view({"get": "list"}),
        name="admin-marketplace-order-list",
    ),
    path(
        "marketplace/orders/<int:pk>/",
        AdminWholesaleOrderViewSet.as_view({"get": "retrieve"}),
        name="admin-marketplace-order-detail",
    ),
    path(
        "marketplace/orders/<int:pk>/status/",
        AdminWholesaleOrderViewSet.as_view({"post": "status"}),
        name="admin-marketplace-order-status",
    ),
    path(
        "marketplace/distributors/",
        AdminDistributorViewSet.as_view({"get": "list"}),
        name="admin-marketplace-distributor-list",
    ),
    path(
        "marketplace/distributors/<int:pk>/",
        AdminDistributorViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="admin-marketplace-distributor-detail",
    ),
    path(
        "marketplace/reviews/",
        AdminWholesaleReviewViewSet.as_view({"get": "list"}),
        name="admin-marketplace-review-list",
    ),
    path(
        "marketplace/reviews/<int:pk>/",
        AdminWholesaleReviewViewSet.as_view({"get": "retrieve"}),
        name="admin-marketplace-review-detail",
    ),
]
