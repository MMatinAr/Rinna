from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .api_errors import run_service
from .models import RoasteryPartnershipRequest
from .serializers import RoasteryPartnershipRequestSerializer
from .services import approve_partnership_request, reject_partnership_request


class AdminRoasteryPartnershipRequestViewSet(viewsets.ModelViewSet):
    """Admin review of roastery partnership requests.

    The admin only accepts or rejects; the owner is the registered user whose
    phone matches the request.
    """

    serializer_class = RoasteryPartnershipRequestSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = RoasteryPartnershipRequest.objects.select_related(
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
                Q(roastery_name__icontains=search)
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
        return Response(RoasteryPartnershipRequestSerializer(self.get_object()).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        run_service(
            reject_partnership_request,
            partnership_request=self.get_object(),
            reviewer=request.user,
        )
        return Response(RoasteryPartnershipRequestSerializer(self.get_object()).data)
