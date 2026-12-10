from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import UserViewSet

router = SimpleRouter()
router.register("auth", UserViewSet, basename="auth")

urlpatterns = [
    # The router exposes create at /auth/; keep the existing client path too.
    path(
        "auth/register/",
        UserViewSet.as_view({"post": "create"}),
        name="auth-register",
    ),
    path("", include(router.urls)),
]
