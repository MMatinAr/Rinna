from django.urls import path

from .public_views import PublicRoasteryProductViewSet

urlpatterns = [
    path(
        "roastery-products/",
        PublicRoasteryProductViewSet.as_view({"get": "list"}),
        name="market-roastery-product-list",
    ),
]
