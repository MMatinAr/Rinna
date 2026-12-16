from datetime import date
from django.db.models import Prefetch
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from apps.cafes.models import CafeEmployee
from apps.roasteries.api_errors import run_service
from .models import FinanceSettlement, JournalEntry, JournalLine
from .serializers import FinanceSettlementCreateSerializer, FinanceSettlementSerializer, JournalEntrySerializer
from .services import create_settlement, finance_summary, party_balances, trial_balance


class CafeFinanceAccessMixin:
    membership = None
    cafe = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.membership = CafeEmployee.objects.select_related("cafe").filter(
            user=request.user, is_active=True, cafe__slug=self.kwargs["cafe_slug"]
        ).first()
        if self.membership is None:
            raise PermissionDenied("شما عضو این کافه نیستید.")
        if self.membership.role not in {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}:
            raise PermissionDenied("دسترسی مالی برای این نقش فعال نیست.")
        self.cafe = self.membership.cafe


def _date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


class FinanceSummaryView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request):
        data = finance_summary(self.cafe, _date(request.query_params.get("from")), _date(request.query_params.get("to")))
        return Response(data)


class TrialBalanceView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request):
        data = trial_balance(self.cafe, _date(request.query_params.get("from")), _date(request.query_params.get("to")))
        return Response(data)


class JournalEntryViewSet(CafeFinanceAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = JournalEntrySerializer

    def get_queryset(self):
        queryset = JournalEntry.objects.filter(cafe=self.cafe).prefetch_related("lines__account").order_by("-entry_date", "-id")
        source = self.request.query_params.get("source")
        if source: queryset = queryset.filter(source_type=source)
        status_value = self.request.query_params.get("status")
        if status_value: queryset = queryset.filter(status=status_value)
        return queryset


class FinanceSettlementViewSet(CafeFinanceAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = FinanceSettlementSerializer

    def get_queryset(self):
        return FinanceSettlement.objects.filter(cafe=self.cafe).select_related("journal_entry").order_by("-settled_at")

    def create(self, request):
        if self.membership.role not in {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}:
            raise PermissionDenied("مجوز ثبت تسویه را ندارید.")
        serializer = FinanceSettlementCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        settlement = run_service(create_settlement,
            cafe=self.cafe, user=request.user, **serializer.validated_data,
            idempotency_key=request.headers.get("Idempotency-Key", "")[:100],
        )
        return Response(FinanceSettlementSerializer(settlement).data, status=status.HTTP_201_CREATED)


class PartyBalanceView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request):
        return Response(party_balances(self.cafe))
