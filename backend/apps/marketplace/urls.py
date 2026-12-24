from django.urls import path

from .views import (
    PublicCoffeeMarketArticleViewSet,
    BusinessOwnerDistributorViewSet,
    BusinessOwnerOrderViewSet,
    BusinessOwnerProductViewSet,
    BusinessOwnerViewSet,
    PublicBusinessProductViewSet,
    PublicBusinessViewSet,
    PublicDistributorViewSet,
    ProductViewSet,
    SupplierViewSet,
    WholesaleCartItemViewSet,
    WholesaleCartViewSet,
    WholesaleOrderViewSet,
)

urlpatterns = [
    path("public/coffee-market/articles/", PublicCoffeeMarketArticleViewSet.as_view({"get": "list"}), name="public-coffee-market-article-list"),
    path("public/coffee-market/articles/<slug:slug>/", PublicCoffeeMarketArticleViewSet.as_view({"get": "retrieve"}), name="public-coffee-market-article-detail"),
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
    path(
        "marketplace/businesses/",
        PublicBusinessViewSet.as_view({"get": "list"}),
        name="marketplace-business-list",
    ),
    path(
        "marketplace/businesses/<int:pk>/",
        PublicBusinessViewSet.as_view({"get": "retrieve"}),
        name="marketplace-business-detail",
    ),
    path(
        "marketplace/business-products/",
        PublicBusinessProductViewSet.as_view({"get": "list"}),
        name="marketplace-business-product-list",
    ),
    path(
        "marketplace/business-products/<int:pk>/",
        PublicBusinessProductViewSet.as_view({"get": "retrieve"}),
        name="marketplace-business-product-detail",
    ),
    path(
        "marketplace/distributors/",
        PublicDistributorViewSet.as_view({"get": "list"}),
        name="marketplace-distributor-list",
    ),
    path(
        "marketplace/cart/",
        WholesaleCartViewSet.as_view({"get": "list"}),
        name="marketplace-cart",
    ),
    path(
        "marketplace/cart/items/",
        WholesaleCartViewSet.as_view({"post": "add_item"}),
        name="marketplace-cart-item-add",
    ),
    path(
        "marketplace/cart/items/<int:pk>/",
        WholesaleCartItemViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="marketplace-cart-item-detail",
    ),
    path(
        "marketplace/orders/",
        WholesaleOrderViewSet.as_view({"get": "list", "post": "create"}),
        name="marketplace-order-list",
    ),
    path(
        "marketplace/orders/<int:pk>/",
        WholesaleOrderViewSet.as_view({"get": "retrieve"}),
        name="marketplace-order-detail",
    ),
    path(
        "marketplace/orders/<int:pk>/cancel/",
        WholesaleOrderViewSet.as_view({"post": "cancel"}),
        name="marketplace-order-cancel",
    ),
    path(
        "marketplace/orders/<int:pk>/review/",
        WholesaleOrderViewSet.as_view({"post": "review"}),
        name="marketplace-order-review",
    ),
    path(
        "marketplace/business/me/",
        BusinessOwnerViewSet.as_view({"get": "list"}),
        name="marketplace-owner-business-list",
    ),
    path(
        "marketplace/business/me/<int:pk>/",
        BusinessOwnerViewSet.as_view({"patch": "partial_update"}),
        name="marketplace-owner-business-detail",
    ),
    path(
        "marketplace/business/products/",
        BusinessOwnerProductViewSet.as_view({"get": "list", "post": "create"}),
        name="marketplace-owner-product-list",
    ),
    path(
        "marketplace/business/products/<int:pk>/",
        BusinessOwnerProductViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="marketplace-owner-product-detail",
    ),
    path(
        "marketplace/business/orders/",
        BusinessOwnerOrderViewSet.as_view({"get": "list"}),
        name="marketplace-owner-order-list",
    ),
    path(
        "marketplace/business/orders/<int:pk>/",
        BusinessOwnerOrderViewSet.as_view({"get": "retrieve"}),
        name="marketplace-owner-order-detail",
    ),
    path(
        "marketplace/business/orders/<int:pk>/status/",
        BusinessOwnerOrderViewSet.as_view({"post": "status"}),
        name="marketplace-owner-order-status",
    ),
    path(
        "marketplace/business/distributors/",
        BusinessOwnerDistributorViewSet.as_view({"get": "list", "post": "create"}),
        name="marketplace-owner-distributor-list",
    ),
    path(
        "marketplace/business/distributors/<int:pk>/",
        BusinessOwnerDistributorViewSet.as_view({"delete": "destroy"}),
        name="marketplace-owner-distributor-detail",
    ),
]
