from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.roasteries.api_errors import run_service

from .models import CafePartnershipRequest
from .serializers import CafePartnershipRequestSerializer
from .services import approve_partnership_request, reject_partnership_request


class AdminCafePartnershipRequestViewSet(viewsets.ModelViewSet):
    """Admin review of cafe partnership requests.

    The admin only accepts or rejects; the manager is the registered user
    whose phone matches the request.
    """

    serializer_class = CafePartnershipRequestSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = CafePartnershipRequest.objects.select_related(
        "applicant", "reviewed_by"
    )

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params

        status_value = params.get("status")
        if status_value:
            queryset = queryset.filter(status=status_value)

        search = params.get("search")
        if search:
            queryset = queryset.filter(
                Q(cafe_name__icontains=search)
                | Q(manager_full_name__icontains=search)
                | Q(phone__icontains=search)
            )
        return queryset

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        run_service(
            approve_partnership_request,
            partnership_request=self.get_object(),
            reviewer=request.user,
        )
        return Response(CafePartnershipRequestSerializer(self.get_object()).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        run_service(
            reject_partnership_request,
            partnership_request=self.get_object(),
            reviewer=request.user,
        )
        return Response(CafePartnershipRequestSerializer(self.get_object()).data)
