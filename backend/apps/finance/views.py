from datetime import date
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from apps.cafes.models import CafeEmployee
from apps.roasteries.api_errors import run_service
from .models import FinanceSettlement, FiscalPeriod, JournalEntry, JournalLine, LedgerAccount
from .serializers import (
    FinanceSettlementCreateSerializer,
    FinanceSettlementSerializer,
    FiscalPeriodCreateSerializer,
    FiscalPeriodSerializer,
    JournalEntrySerializer,
    LedgerAccountSerializer,
)
from .services import (
    balance_sheet,
    close_fiscal_period,
    create_fiscal_period,
    create_settlement,
    ensure_accounts,
    finance_summary,
    general_ledger,
    income_statement,
    party_balances,
    trial_balance,
)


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
    def list(self, request, *args, **kwargs):
        data = finance_summary(self.cafe, _date(request.query_params.get("from")), _date(request.query_params.get("to")))
        return Response(data)


class TrialBalanceView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        data = trial_balance(self.cafe, _date(request.query_params.get("from")), _date(request.query_params.get("to")))
        return Response(data)


class IncomeStatementView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        data = income_statement(self.cafe, _date(request.query_params.get("from")), _date(request.query_params.get("to")))
        return Response(data)


class BalanceSheetView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        return Response(balance_sheet(self.cafe, _date(request.query_params.get("as_of"))))


class GeneralLedgerView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        data = run_service(
            general_ledger,
            cafe=self.cafe,
            account_code=request.query_params.get("account", "").strip(),
            from_date=_date(request.query_params.get("from")),
            to_date=_date(request.query_params.get("to")),
        )
        return Response(data)


class LedgerAccountViewSet(CafeFinanceAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = LedgerAccountSerializer

    def get_queryset(self):
        ensure_accounts(self.cafe)
        return LedgerAccount.objects.filter(cafe=self.cafe).order_by("code")


class FiscalPeriodViewSet(CafeFinanceAccessMixin, viewsets.GenericViewSet):
    serializer_class = FiscalPeriodSerializer

    def get_queryset(self):
        return FiscalPeriod.objects.filter(cafe=self.cafe).select_related("closed_by").order_by("-start_date", "-id")

    def list(self, request, *args, **kwargs):
        return Response(FiscalPeriodSerializer(self.get_queryset(), many=True).data)

    def retrieve(self, request, pk=None, **kwargs):
        period = self.get_queryset().filter(pk=pk).first()
        if period is None:
            raise NotFound("دوره مالی پیدا نشد.")
        return Response(FiscalPeriodSerializer(period).data)

    def create(self, request, *args, **kwargs):
        serializer = FiscalPeriodCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        period = run_service(create_fiscal_period, cafe=self.cafe, user=request.user, **serializer.validated_data)
        return Response(FiscalPeriodSerializer(period).data, status=status.HTTP_201_CREATED)

    def close(self, request, pk=None, **kwargs):
        period = run_service(close_fiscal_period, cafe=self.cafe, period_id=pk, user=request.user)
        return Response(FiscalPeriodSerializer(period).data)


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

    def create(self, request, *args, **kwargs):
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
    def list(self, request, *args, **kwargs):
        return Response(party_balances(self.cafe))
