from django.urls import path

from .views import (
    ManufacturerCatalogProductViewSet,
    ManufacturerCategoryListView,
    ManufacturerDashboardView,
    ManufacturerDistributorViewSet,
    ManufacturerPriceListViewSet,
    ManufacturerPricePublishView,
    ManufacturerRegionViewSet,
)

urlpatterns = [
    path(
        "dashboard/",
        ManufacturerDashboardView.as_view(),
        name="manufacturer-dashboard",
    ),
    path(
        "catalog/categories/",
        ManufacturerCategoryListView.as_view(),
        name="manufacturer-catalog-categories",
    ),
    path(
        "catalog/products/",
        ManufacturerCatalogProductViewSet.as_view({"get": "list", "post": "create"}),
        name="manufacturer-catalog-products",
    ),
    path(
        "catalog/products/<int:pk>/",
        ManufacturerCatalogProductViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="manufacturer-catalog-product-detail",
    ),
    path(
        "prices/",
        ManufacturerPriceListViewSet.as_view({"get": "list"}),
        name="manufacturer-prices",
    ),
    path(
        "prices/publish/",
        ManufacturerPricePublishView.as_view(),
        name="manufacturer-prices-publish",
    ),
    path(
        "distributors/",
        ManufacturerDistributorViewSet.as_view({"get": "list", "post": "create"}),
        name="manufacturer-distributors",
    ),
    path(
        "distributors/<int:pk>/",
        ManufacturerDistributorViewSet.as_view({"delete": "destroy"}),
        name="manufacturer-distributor-detail",
    ),
    path(
        "regions/",
        ManufacturerRegionViewSet.as_view({"get": "list"}),
        name="manufacturer-regions",
    ),
]
