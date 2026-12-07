"""Versioned API routes. Frontend base URL: http://localhost:8000/api/v1/."""

from django.urls import include, path

urlpatterns = [
    path("", include("apps.accounts.urls")),
    path("", include("apps.marketplace.urls")),
    path("", include("apps.leads.urls")),
]
