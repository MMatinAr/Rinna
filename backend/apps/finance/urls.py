from django.urls import path
from .views import FinanceSettlementViewSet, FinanceSummaryView, JournalEntryViewSet, PartyBalanceView, TrialBalanceView

urlpatterns = [
    path("<str:cafe_slug>/finance/summary/", FinanceSummaryView.as_view({"get": "list"}), name="cafe-finance-summary"),
    path("<str:cafe_slug>/finance/party-balances/", PartyBalanceView.as_view({"get": "list"}), name="cafe-finance-party-balances"),
    path("<str:cafe_slug>/finance/trial-balance/", TrialBalanceView.as_view({"get": "list"}), name="cafe-finance-trial-balance"),
    path("<str:cafe_slug>/finance/journal-entries/", JournalEntryViewSet.as_view({"get": "list"}), name="cafe-finance-journal-entries"),
    path("<str:cafe_slug>/finance/journal-entries/<int:pk>/", JournalEntryViewSet.as_view({"get": "retrieve"}), name="cafe-finance-journal-entry-detail"),
    path("<str:cafe_slug>/finance/settlements/", FinanceSettlementViewSet.as_view({"get": "list", "post": "create"}), name="cafe-finance-settlements"),
]
