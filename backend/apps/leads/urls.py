from django.urls import path

from .views import LeadViewSet

urlpatterns = [
    path("leads/", LeadViewSet.as_view({"post": "create"}), name="lead-create"),
]
