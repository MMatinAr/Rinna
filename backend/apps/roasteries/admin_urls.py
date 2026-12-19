from django.urls import path

from .admin_views import AdminRoasteryPartnershipRequestViewSet

urlpatterns = [
    path(
        "partnership-requests/",
        AdminRoasteryPartnershipRequestViewSet.as_view({"get": "list"}),
        name="admin-partnership-request-list",
    ),
    path(
        "partnership-requests/<int:pk>/",
        AdminRoasteryPartnershipRequestViewSet.as_view({"get": "retrieve"}),
        name="admin-partnership-request-detail",
    ),
    path(
        "partnership-requests/<int:pk>/approve/",
        AdminRoasteryPartnershipRequestViewSet.as_view({"post": "approve"}),
        name="admin-partnership-request-approve",
    ),
    path(
        "partnership-requests/<int:pk>/reject/",
        AdminRoasteryPartnershipRequestViewSet.as_view({"post": "reject"}),
        name="admin-partnership-request-reject",
    ),
]
