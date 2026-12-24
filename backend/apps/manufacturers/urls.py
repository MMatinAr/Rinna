from django.urls import path

from .views import (
    ManufacturerCatalogProductViewSet,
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
        "catalog/products/",
        ManufacturerCatalogProductViewSet.as_view({"get": "list", "post": "create"}),
        name="manufacturer-catalog-products",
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
        ManufacturerDistributorViewSet.as_view({"get": "list"}),
        name="manufacturer-distributors",
    ),
    path(
        "regions/",
        ManufacturerRegionViewSet.as_view({"get": "list"}),
        name="manufacturer-regions",
    ),
]
