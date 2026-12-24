from django.urls import path

from .views import (
    InvitationAcceptView,
    InvitationCreateView,
    InvitationRevokeView,
    InvitationTokenLookupView,
)

urlpatterns = [
    path(
        "invitations/",
        InvitationCreateView.as_view(),
        name="invitation-create",
    ),
    path(
        "invitations/<int:pk>/",
        InvitationRevokeView.as_view(),
        name="invitation-revoke",
    ),
    path(
        "invitations/token/<str:token>/",
        InvitationTokenLookupView.as_view(),
        name="invitation-token-lookup",
    ),
    path(
        "invitations/token/<str:token>/accept/",
        InvitationAcceptView.as_view(),
        name="invitation-token-accept",
    ),
]
