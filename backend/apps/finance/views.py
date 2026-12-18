import csv
import io
import re
from datetime import date
from decimal import Decimal
from django.http import HttpResponse
from openpyxl import Workbook
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from apps.cafes.models import CafeEmployee
from apps.roasteries.api_errors import run_service
from .models import FinanceSettlement, FiscalPeriod, JournalEntry, JournalLine, LedgerAccount
from .serializers import (
    FinanceSettlementCreateSerializer,
    FinanceSettlementSerializer,
    FiscalPeriodCreateSerializer,
    FiscalPeriodReopenSerializer,
    FiscalPeriodSerializer,
    JournalEntrySerializer,
    LedgerAccountSerializer,
    ManualJournalEntryCorrectSerializer,
    ManualJournalEntryCreateSerializer,
)
from .services import (
    correct_manual_entry,
    create_ledger_account,
    create_manual_entry,
    delete_ledger_account,
    payable_aging,
    reopen_fiscal_period,
    update_ledger_account,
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

    def _require_manager(self):
        if self.membership.role != CafeEmployee.Role.MANAGER:
            raise PermissionDenied("این عملیات فقط برای مدیر کافه مجاز است.")


def _parse_date_param(request, name):
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        raise ValidationError({"date": f"پارامتر {name} باید به شکل سال-ماه-روز باشد."})


def _date_range(request):
    from_date = _parse_date_param(request, "from")
    to_date = _parse_date_param(request, "to")
    if from_date and to_date and from_date > to_date:
        raise ValidationError({"to": "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد."})
    return from_date, to_date


class FinanceSummaryView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        from_date, to_date = _date_range(request)
        return Response(finance_summary(self.cafe, from_date, to_date))


def _filename_part(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", str(value)).strip("-") or "all"


def _date_part(from_date, to_date):
    return f"{from_date or 'all'}-{to_date or 'all'}"


class TrialBalanceView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        export = _export_format(request)
        from_date, to_date = _date_range(request)
        data = trial_balance(self.cafe, from_date, to_date)
        if export:
            rows = [
                [row["code"], row["name"], row["account_type"], row["debit"], row["credit"], row["balance"]]
                for row in data
            ]
            rows.append(
                [
                    "",
                    "جمع",
                    "",
                    sum((row["debit"] for row in data), Decimal("0.00")),
                    sum((row["credit"] for row in data), Decimal("0.00")),
                    sum((row["balance"] for row in data), Decimal("0.00")),
                ]
            )
            return _export_response(
                export,
                base_filename=f"cafe-trial-balance-{_date_part(from_date, to_date)}",
                headers=["کد", "نام", "نوع", "بدهکار", "بستانکار", "مانده"],
                rows=rows,
            )
        return Response(data)


class IncomeStatementView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        export = _export_format(request)
        from_date, to_date = _date_range(request)
        data = income_statement(self.cafe, from_date, to_date)
        if export:
            items = [
                ("درآمد فروش", data["revenue"]),
                ("تخفیف فروش", data["discounts"]),
                ("مرجوعی فروش", data["refunds"]),
                ("فروش خالص", data["net_sales"]),
                ("بهای تمام‌شده فروش", data["cost_of_goods_sold"]),
                ("سود ناخالص", data["gross_profit"]),
                ("هزینه‌های عملیاتی", data["operating_expenses"]),
                ("سود خالص", data["net_profit"]),
            ]
            return _export_response(
                export,
                base_filename=f"cafe-income-statement-{_date_part(from_date, to_date)}",
                headers=["شرح", "مبلغ"],
                rows=[[label, amount] for label, amount in items],
            )
        return Response(data)


class BalanceSheetView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        export = _export_format(request)
        as_of = _parse_date_param(request, "as_of")
        data = balance_sheet(self.cafe, as_of)
        if export:
            rows = []
            for key, label in (
                ("assets", "دارایی"),
                ("liabilities", "بدهی"),
                ("equity", "حقوق مالکانه"),
            ):
                for row in data[key]:
                    rows.append([label, row["code"], row["name"], row["balance"]])
                if key == "assets":
                    rows.append([label, "", "جمع دارایی‌ها", data["total_assets"]])
                elif key == "liabilities":
                    rows.append([label, "", "جمع بدهی‌ها", data["total_liabilities"]])
                else:
                    rows.append([label, "", "سود و زیان انباشته بسته‌نشده", data["unclosed_profit"]])
                    rows.append([label, "", "جمع حقوق مالکانه", data["total_equity"]])
            return _export_response(
                export,
                base_filename=f"cafe-balance-sheet-{as_of or 'today'}",
                headers=["بخش", "کد", "نام", "مانده"],
                rows=rows,
            )
        return Response(data)


class GeneralLedgerView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        export = _export_format(request)
        from_date, to_date = _date_range(request)
        data = run_service(
            general_ledger,
            cafe=self.cafe,
            account_code=request.query_params.get("account", "").strip(),
            from_date=from_date,
            to_date=to_date,
        )
        if export:
            rows = []
            if from_date and data["opening_balance"]:
                rows.append(
                    [from_date.isoformat(), "", "", "مانده ابتدا", "", "", data["opening_balance"]]
                )
            for line in data["lines"]:
                rows.append(
                    [
                        line["entry_date"],
                        line["entry_number"],
                        line["memo"],
                        line["description"],
                        line["debit"],
                        line["credit"],
                        line["balance"],
                    ]
                )
            rows.append(
                [
                    "",
                    "",
                    "جمع",
                    "",
                    data["total_debit"],
                    data["total_credit"],
                    data["closing_balance"],
                ]
            )
            return _export_response(
                export,
                base_filename=(
                    f"cafe-general-ledger-{_filename_part(data['account']['code'])}-"
                    f"{_date_part(from_date, to_date)}"
                ),
                headers=["تاریخ", "شماره سند", "شرح سند", "توضیح", "بدهکار", "بستانکار", "مانده"],
                rows=rows,
            )
        return Response(data)


def _export_format(request):
    export = request.query_params.get("export")
    if not export:
        return None
    value = export.lower()
    if value not in {"csv", "xlsx"}:
        raise ValidationError({"export": "فقط خروجی csv یا xlsx پشتیبانی می‌شود."})
    return value


def _csv_cell(value):
    if value is None:
        return ""
    text = str(value)
    if isinstance(value, str) and text[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return f"'{text}"
    return text


def _csv_response(*, filename, headers, rows):
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_csv_cell(value) for value in row])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _xlsx_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    # openpyxl writes Decimal values as exact numeric cells; converting to float
    # would introduce binary rounding on large money amounts.
    if isinstance(value, (Decimal, int, float)):
        return value
    return _csv_cell(str(value))


def _xlsx_response(*, filename, headers, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "گزارش"
    sheet.append(headers)
    for row in rows:
        sheet.append([_xlsx_cell(value) for value in row])
    buffer = io.BytesIO()
    workbook.save(buffer)
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _export_response(export, *, base_filename, headers, rows):
    if export == "csv":
        return _csv_response(filename=f"{base_filename}.csv", headers=headers, rows=rows)
    return _xlsx_response(filename=f"{base_filename}.xlsx", headers=headers, rows=rows)


class LedgerAccountViewSet(CafeFinanceAccessMixin, viewsets.ModelViewSet):
    serializer_class = LedgerAccountSerializer

    def get_queryset(self):
        ensure_accounts(self.cafe)
        return LedgerAccount.objects.filter(cafe=self.cafe).order_by("code")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.cafe is not None:
            context["cafe"] = self.cafe
        return context

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        account = run_service(
            create_ledger_account,
            cafe=self.cafe,
            user=request.user,
            code=data["code"],
            name=data["name"],
            account_type=data["account_type"],
            is_active=data.get("is_active", True),
        )
        return Response(
            self.get_serializer(account).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        account = run_service(
            update_ledger_account,
            cafe=self.cafe,
            account_id=instance.pk,
            payload=dict(serializer.validated_data),
        )
        return Response(self.get_serializer(account).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        run_service(
            delete_ledger_account, cafe=self.cafe, account_id=instance.pk
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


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
        self._require_manager()
        serializer = FiscalPeriodCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        period = run_service(create_fiscal_period, cafe=self.cafe, user=request.user, **serializer.validated_data)
        return Response(FiscalPeriodSerializer(period).data, status=status.HTTP_201_CREATED)

    def close(self, request, pk=None, **kwargs):
        self._require_manager()
        period = run_service(close_fiscal_period, cafe=self.cafe, period_id=pk, user=request.user)
        return Response(FiscalPeriodSerializer(period).data)

    def reopen(self, request, pk=None, **kwargs):
        self._require_manager()
        serializer = FiscalPeriodReopenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        period = run_service(
            reopen_fiscal_period,
            cafe=self.cafe,
            period_id=pk,
            user=request.user,
            reason=serializer.validated_data["reason"],
        )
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

    def create(self, request, *args, **kwargs):
        serializer = ManualJournalEntryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        entry = run_service(
            create_manual_entry,
            cafe=self.cafe,
            user=request.user,
            memo=data["memo"],
            lines=[dict(line) for line in data["lines"]],
            entry_date=data.get("entry_date"),
        )
        return Response(JournalEntrySerializer(entry).data, status=status.HTTP_201_CREATED)

    def correct(self, request, pk=None, **kwargs):
        original = self.get_object()
        serializer = ManualJournalEntryCorrectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        entry = run_service(
            correct_manual_entry,
            cafe=self.cafe,
            user=request.user,
            entry_id=original.pk,
            reason=data["reason"],
            memo=data["memo"],
            lines=[dict(line) for line in data["lines"]],
            entry_date=data.get("entry_date"),
        )
        return Response(JournalEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class FinanceSettlementViewSet(CafeFinanceAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = FinanceSettlementSerializer

    def get_queryset(self):
        return FinanceSettlement.objects.filter(cafe=self.cafe).select_related("journal_entry").order_by("-settled_at")

    def create(self, request, *args, **kwargs):
        self._require_manager()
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


class PayableAgingView(CafeFinanceAccessMixin, viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        export = _export_format(request)
        as_of = _parse_date_param(request, "as_of")
        data = payable_aging(self.cafe, as_of)
        if export:
            rows = [
                [
                    supplier["party_label"],
                    supplier["outstanding"],
                    supplier["current"],
                    supplier["days_1_30"],
                    supplier["days_31_60"],
                    supplier["days_61_90"],
                    supplier["over_90"],
                    supplier["unallocated"],
                ]
                for supplier in data["suppliers"]
            ]
            totals = data["totals"]
            rows.append(
                [
                    "جمع",
                    totals["outstanding"],
                    totals["current"],
                    totals["days_1_30"],
                    totals["days_31_60"],
                    totals["days_61_90"],
                    totals["over_90"],
                    totals["unallocated"],
                ]
            )
            return _export_response(
                export,
                base_filename=f"cafe-payable-aging-{data['as_of']}",
                headers=[
                    "تأمین‌کننده",
                    "مانده کل",
                    "سررسیدنشده",
                    "۱ تا ۳۰ روز",
                    "۳۱ تا ۶۰ روز",
                    "۶۱ تا ۹۰ روز",
                    "بیش از ۹۰ روز",
                    "بدون سند",
                ],
                rows=rows,
            )
        return Response(data)
