from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .serializers import LeadCreateSerializer


class LeadCreateView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = LeadCreateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "leads"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "درخواست شما ثبت شد. به‌زودی با شما تماس می‌گیریم.",
            },
            status=status.HTTP_201_CREATED,
        )
