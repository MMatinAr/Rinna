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
    PublicCafeTableMenuView,
)

urlpatterns = [
    path(
        "qr/<uuid:qr_token>/",
        PublicCafeTableMenuView.as_view({"get": "retrieve"}),
        name="cafe-table-qr-menu",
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
