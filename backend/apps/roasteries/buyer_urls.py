from django.urls import path

from .buyer_views import (
    CustomerCartItemViewSet,
    CustomerCartViewSet,
    CustomerOrderViewSet,
)

urlpatterns = [
    path(
        "cart/",
        CustomerCartViewSet.as_view({"get": "list"}),
        name="market-cart-list",
    ),
    path(
        "cart/items/",
        CustomerCartViewSet.as_view({"post": "add_item"}),
        name="market-cart-item-add",
    ),
    path(
        "cart/items/<int:pk>/",
        CustomerCartItemViewSet.as_view({"patch": "partial_update", "delete": "destroy"}),
        name="market-cart-item-detail",
    ),
    path(
        "orders/",
        CustomerOrderViewSet.as_view({"get": "list", "post": "create"}),
        name="market-order-list",
    ),
    path(
        "orders/<int:pk>/",
        CustomerOrderViewSet.as_view({"get": "retrieve"}),
        name="market-order-detail",
    ),
    path(
        "orders/<int:pk>/cancel/",
        CustomerOrderViewSet.as_view({"post": "cancel"}),
        name="market-order-cancel",
    ),
]
