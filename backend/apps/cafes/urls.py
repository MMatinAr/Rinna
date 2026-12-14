from django.urls import path

from .views import (
    AddonViewSet,
    CafeEmployeeViewSet,
    CafeProductAddonViewSet,
    CafeProductViewSet,
    CafeTableViewSet,
    CafeViewSet,
    ProductCategoryViewSet,
    PublicCafeMenuViewSet,
    PublicCafePartnershipRequestViewSet,
    CafeOrderViewSet,
    PublicCafeTableMenuView,
    TableCartItemViewSet,
    TableCartViewSet,
    TableOrderViewSet,
)

urlpatterns = [
    path(
        "qr/<uuid:qr_token>/",
        PublicCafeTableMenuView.as_view({"get": "retrieve"}),
        name="cafe-table-qr-menu",
    ),
    path(
        "qr/<uuid:qr_token>/cart/",
        TableCartViewSet.as_view({"post": "create"}),
        name="cafe-table-cart",
    ),
    path(
        "qr/<uuid:qr_token>/cart/<uuid:session_token>/",
        TableCartViewSet.as_view({"get": "retrieve"}),
        name="cafe-table-cart-detail",
    ),
    path(
        "qr/<uuid:qr_token>/cart/items/",
        TableCartItemViewSet.as_view({"post": "create"}),
        name="cafe-table-cart-item-list",
    ),
    path(
        "qr/<uuid:qr_token>/cart/items/<int:pk>/",
        TableCartItemViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="cafe-table-cart-item-detail",
    ),
    path(
        "qr/<uuid:qr_token>/orders/",
        TableOrderViewSet.as_view({"post": "create"}),
        name="cafe-table-order-list",
    ),
    path(
        "qr/<uuid:qr_token>/orders/<str:order_number>/",
        TableOrderViewSet.as_view({"get": "retrieve"}),
        name="cafe-table-order-detail",
    ),
    path(
        "partnership-requests/",
        PublicCafePartnershipRequestViewSet.as_view({"post": "create"}),
        name="cafe-partnership-request-create",
    ),
    path(
        "<str:cafe_slug>/me/",
        CafeViewSet.as_view({"get": "me", "patch": "me"}),
        name="cafe-me",
    ),
    path(
        "<str:cafe_slug>/employees/",
        CafeEmployeeViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-employee-list",
    ),
    path(
        "<str:cafe_slug>/employees/<int:pk>/",
        CafeEmployeeViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-employee-detail",
    ),
    path(
        "<str:cafe_slug>/tables/",
        CafeTableViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-table-list",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/",
        CafeTableViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-table-detail",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/qr/",
        CafeTableViewSet.as_view({"get": "qr"}),
        name="cafe-table-qr",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/qr-rotate/",
        CafeTableViewSet.as_view({"post": "qr_rotate"}),
        name="cafe-table-qr-rotate",
    ),
    path(
        "<str:cafe_slug>/orders/",
        CafeOrderViewSet.as_view({"get": "list"}),
        name="cafe-order-list",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/",
        CafeOrderViewSet.as_view({"get": "retrieve"}),
        name="cafe-order-detail",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/status/",
        CafeOrderViewSet.as_view({"post": "change_status"}),
        name="cafe-order-status",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/payment/",
        CafeOrderViewSet.as_view({"post": "payment"}),
        name="cafe-order-payment",
    ),
    path(
        "<str:cafe_slug>/menu/",
        PublicCafeMenuViewSet.as_view({"get": "retrieve"}),
        name="cafe-public-menu",
    ),
    path(
        "<str:cafe_slug>/menu/categories/",
        ProductCategoryViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-category-list",
    ),
    path(
        "<str:cafe_slug>/menu/categories/<int:pk>/",
        ProductCategoryViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-category-detail",
    ),
    path(
        "<str:cafe_slug>/menu/products/",
        CafeProductViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-product-list",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:pk>/",
        CafeProductViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-product-detail",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/addons/",
        CafeProductAddonViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-product-addon-list",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/addons/<int:addon_pk>/",
        CafeProductAddonViewSet.as_view({"delete": "destroy"}),
        name="cafe-product-addon-detail",
    ),
    path(
        "<str:cafe_slug>/menu/addons/",
        AddonViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-addon-list",
    ),
    path(
        "<str:cafe_slug>/menu/addons/<int:pk>/",
        AddonViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-addon-detail",
    ),
]
