from django.urls import path

from .views import (
    CafeEmployeeViewSet,
    CafeTableViewSet,
    CafeViewSet,
    PublicCafePartnershipRequestViewSet,
)

urlpatterns = [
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
]
