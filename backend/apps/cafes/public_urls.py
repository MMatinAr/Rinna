from django.urls import path

from .views import PublicCafeMenuContractViewSet

urlpatterns = [
    path(
        "cafes/<str:cafe_slug>/menu/",
        PublicCafeMenuContractViewSet.as_view({"get": "retrieve"}),
        name="public-cafe-menu",
    ),
]
