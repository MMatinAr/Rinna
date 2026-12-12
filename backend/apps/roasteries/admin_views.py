from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import RoasteryPartnershipRequest
from .serializers import (
    RoasteryPartnershipRequestApproveSerializer,
    RoasteryPartnershipRequestRejectSerializer,
    RoasteryPartnershipRequestSerializer,
)
from .services import approve_partnership_request, reject_partnership_request


class AdminRoasteryPartnershipRequestViewSet(viewsets.ModelViewSet):
    """Admin review of roastery partnership requests."""

    serializer_class = RoasteryPartnershipRequestSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = RoasteryPartnershipRequest.objects.select_related("reviewed_by")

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

    def get_serializer_class(self):
        if self.action == "approve":
            return RoasteryPartnershipRequestApproveSerializer
        if self.action == "reject":
            return RoasteryPartnershipRequestRejectSerializer
        return RoasteryPartnershipRequestSerializer

    @staticmethod
    def _decide(service, **kwargs):
        try:
            return service(**kwargs)
        except DjangoValidationError as error:
            details = error.message_dict if hasattr(error, "error_dict") else error.messages
            raise ValidationError(details) from error

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self._decide(
            approve_partnership_request,
            partnership_request=self.get_object(),
            reviewer=request.user,
            **serializer.validated_data,
        )
        return Response(RoasteryPartnershipRequestSerializer(self.get_object()).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self._decide(
            reject_partnership_request,
            partnership_request=self.get_object(),
            reviewer=request.user,
            **serializer.validated_data,
        )
        return Response(RoasteryPartnershipRequestSerializer(self.get_object()).data)
