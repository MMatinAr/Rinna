from django.urls import path

from .admin_views import AdminCafePartnershipRequestViewSet

urlpatterns = [
    path(
        "cafe-partnership-requests/",
        AdminCafePartnershipRequestViewSet.as_view({"get": "list"}),
        name="admin-cafe-partnership-request-list",
    ),
    path(
        "cafe-partnership-requests/<int:pk>/",
        AdminCafePartnershipRequestViewSet.as_view({"get": "retrieve"}),
        name="admin-cafe-partnership-request-detail",
    ),
    path(
        "cafe-partnership-requests/<int:pk>/approve/",
        AdminCafePartnershipRequestViewSet.as_view({"post": "approve"}),
        name="admin-cafe-partnership-request-approve",
    ),
    path(
        "cafe-partnership-requests/<int:pk>/reject/",
        AdminCafePartnershipRequestViewSet.as_view({"post": "reject"}),
        name="admin-cafe-partnership-request-reject",
    ),
]
