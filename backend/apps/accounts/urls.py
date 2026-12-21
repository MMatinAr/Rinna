from django.urls import include, path

from config.routers import NoPutRouter

from apps.cafes.views import (
    AcceptCafeEmployeeInviteView,
    CafeEmployeeInviteDetailView,
)

from .views import CustomerProfileView, UserViewSet

router = NoPutRouter()
router.register("auth", UserViewSet, basename="auth")

urlpatterns = [
    path(
        "auth/accept-invite/",
        AcceptCafeEmployeeInviteView.as_view(),
        name="cafe-employee-invite-accept",
    ),
    path(
        "auth/accept-invite/<str:token>/",
        CafeEmployeeInviteDetailView.as_view(),
        name="cafe-employee-invite-detail",
    ),
    # The router exposes create at /auth/; keep the existing client path too.
    path(
        "auth/register/",
        UserViewSet.as_view({"post": "create"}),
        name="auth-register",
    ),
    path(
        "customer/profile/",
        CustomerProfileView.as_view(),
        name="customer-profile",
    ),
    path("", include(router.urls)),
]
