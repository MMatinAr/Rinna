from django.urls import path
from .views import (
    BalanceSheetView,
    FinanceSettlementViewSet,
    FinanceSummaryView,
    FiscalPeriodViewSet,
    GeneralLedgerView,
    IncomeStatementView,
    JournalEntryViewSet,
    LedgerAccountViewSet,
    PartyBalanceView,
    TrialBalanceView,
)

urlpatterns = [
    path("<str:cafe_slug>/finance/summary/", FinanceSummaryView.as_view({"get": "list"}), name="cafe-finance-summary"),
    path("<str:cafe_slug>/finance/accounts/", LedgerAccountViewSet.as_view({"get": "list"}), name="cafe-finance-accounts"),
    path("<str:cafe_slug>/finance/periods/", FiscalPeriodViewSet.as_view({"get": "list", "post": "create"}), name="cafe-finance-periods"),
    path("<str:cafe_slug>/finance/periods/<int:pk>/", FiscalPeriodViewSet.as_view({"get": "retrieve"}), name="cafe-finance-period-detail"),
    path("<str:cafe_slug>/finance/periods/<int:pk>/close/", FiscalPeriodViewSet.as_view({"post": "close"}), name="cafe-finance-period-close"),
    path("<str:cafe_slug>/finance/reports/income-statement/", IncomeStatementView.as_view({"get": "list"}), name="cafe-finance-income-statement"),
    path("<str:cafe_slug>/finance/reports/balance-sheet/", BalanceSheetView.as_view({"get": "list"}), name="cafe-finance-balance-sheet"),
    path("<str:cafe_slug>/finance/reports/general-ledger/", GeneralLedgerView.as_view({"get": "list"}), name="cafe-finance-general-ledger"),
    path("<str:cafe_slug>/finance/party-balances/", PartyBalanceView.as_view({"get": "list"}), name="cafe-finance-party-balances"),
    path("<str:cafe_slug>/finance/trial-balance/", TrialBalanceView.as_view({"get": "list"}), name="cafe-finance-trial-balance"),
    path("<str:cafe_slug>/finance/journal-entries/", JournalEntryViewSet.as_view({"get": "list"}), name="cafe-finance-journal-entries"),
    path("<str:cafe_slug>/finance/journal-entries/<int:pk>/", JournalEntryViewSet.as_view({"get": "retrieve"}), name="cafe-finance-journal-entry-detail"),
    path("<str:cafe_slug>/finance/settlements/", FinanceSettlementViewSet.as_view({"get": "list", "post": "create"}), name="cafe-finance-settlements"),
]
