from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from apps.cafes.models import (
    Cafe,
    CafeInvoice,
    CafeInvoiceItemIngredient,
    Expense,
    InventoryTransaction,
    PurchaseReceipt,
)
from .models import FinanceSettlement, FiscalPeriod, JournalEntry, JournalLine, LedgerAccount


SYSTEM_ACCOUNTS = [
    ("1000", "صندوق نقدی", LedgerAccount.Type.ASSET),
    ("1010", "بانک", LedgerAccount.Type.ASSET),
    ("1100", "موجودی مواد و کالا", LedgerAccount.Type.ASSET),
    ("1200", "حساب‌های دریافتنی", LedgerAccount.Type.ASSET),
    ("2000", "حساب‌های پرداختنی", LedgerAccount.Type.LIABILITY),
    ("2100", "مالیات پرداختنی", LedgerAccount.Type.LIABILITY),
    ("3000", "سرمایه", LedgerAccount.Type.EQUITY),
    ("4000", "درآمد فروش", LedgerAccount.Type.REVENUE),
    ("4080", "مرجوعی فروش", LedgerAccount.Type.EXPENSE),
    ("4090", "تخفیف فروش", LedgerAccount.Type.EXPENSE),
    ("5000", "بهای تمام‌شده فروش", LedgerAccount.Type.EXPENSE),
    ("6000", "هزینه‌های عملیاتی", LedgerAccount.Type.EXPENSE),
]


def ensure_accounts(cafe):
    for code, name, account_type in SYSTEM_ACCOUNTS:
        LedgerAccount.objects.get_or_create(cafe=cafe, code=code, defaults={"name": name, "account_type": account_type})
    return {account.code: account for account in LedgerAccount.objects.filter(cafe=cafe, is_active=True)}


def _entry_number(cafe):
    last = JournalEntry.objects.filter(cafe=cafe).order_by("-id").values_list("id", flat=True).first() or 0
    return f"JE-{last + 1:08d}"


def _post_entry(*, cafe, source_type, source_id, memo, lines, user=None, entry_date=None, reversal_of=None):
    Cafe.objects.select_for_update().get(pk=cafe.pk)
    entry_date = entry_date or timezone.localdate()
    if FiscalPeriod.objects.filter(
        cafe=cafe, status=FiscalPeriod.Status.CLOSED,
        start_date__lte=entry_date, end_date__gte=entry_date,
    ).exists():
        raise ValidationError("دوره مالی این تاریخ بسته شده است و ثبت سند جدید مجاز نیست.")
    if source_type != "manual":
        existing = JournalEntry.objects.filter(cafe=cafe, source_type=source_type, source_id=str(source_id)).first()
        if existing:
            return existing
    accounts = ensure_accounts(cafe)
    normalized = []
    debit_total = Decimal("0")
    credit_total = Decimal("0")
    for row in lines:
        debit = Decimal(str(row.get("debit", 0))).quantize(Decimal("0.01"))
        credit = Decimal(str(row.get("credit", 0))).quantize(Decimal("0.01"))
        if (debit > 0) == (credit > 0) or debit < 0 or credit < 0:
            raise ValidationError("هر ردیف سند باید دقیقاً یک طرف بدهکار یا بستانکار داشته باشد.")
        account = accounts.get(row["account"])
        if account is None:
            raise ValidationError({"account": f"حساب {row['account']} تعریف نشده است."})
        debit_total += debit
        credit_total += credit
        normalized.append((account, debit, credit, row.get("description", ""), row.get("party_type", ""), row.get("party_id"), row.get("party_label", "")))
    if not normalized or debit_total != credit_total:
        raise ValidationError("سند حسابداری تراز نیست.")
    entry = JournalEntry.objects.create(
        cafe=cafe, entry_number=_entry_number(cafe), source_type=source_type,
        source_id=str(source_id), memo=memo, entry_date=entry_date,
        created_by=user, reversal_of=reversal_of,
    )
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=account, debit=debit, credit=credit,
                    description=description, party_type=party_type, party_id=party_id, party_label=party_label)
        for account, debit, credit, description, party_type, party_id, party_label in normalized
    ])
    return entry


@transaction.atomic
def post_invoice_payment(invoice: CafeInvoice):
    if invoice.status != CafeInvoice.Status.PAID or invoice.total_price <= 0:
        return None
    payment_account = "1000" if invoice.payment_method == CafeInvoice.PaymentMethod.CASH else "1010"
    lines = [
        {"account": payment_account, "debit": invoice.total_price, "description": "دریافت وجه فاکتور"},
        {"account": "4000", "credit": invoice.subtotal - invoice.tax_total, "description": "درآمد فروش"},
    ]
    if invoice.discount_total:
        lines.append({"account": "4090", "debit": invoice.discount_total, "description": "تخفیف فروش"})
    if invoice.tax_total:
        lines.append({"account": "2100", "credit": invoice.tax_total, "description": "مالیات فروش"})
    entry = _post_entry(cafe=invoice.cafe, source_type="invoice", source_id=invoice.pk, memo=f"ثبت فروش فاکتور {invoice.invoice_number}", lines=lines, user=invoice.created_by, entry_date=invoice.paid_at.date() if invoice.paid_at else None)
    post_invoice_cogs(invoice)
    return entry


def _invoice_transaction_cost(invoice, transactions):
    """Cost of inventory movements using the invoice's frozen snapshot costs."""
    snapshots = {
        (snap.invoice_item_id, snap.ingredient_id): snap.unit_cost
        for snap in CafeInvoiceItemIngredient.objects.filter(invoice_item__invoice=invoice)
    }
    fallback = {}
    for (_item_id, ingredient_id), unit_cost in snapshots.items():
        fallback.setdefault(ingredient_id, unit_cost)
    total = Decimal("0.00")
    for tx in transactions:
        unit_cost = snapshots.get((tx.invoice_item_id, tx.ingredient_id))
        if unit_cost is None:
            unit_cost = fallback.get(tx.ingredient_id, Decimal("0.0000"))
        total += abs(tx.quantity_delta) * unit_cost
    return total.quantize(Decimal("0.01"))


@transaction.atomic
def post_invoice_cogs(invoice: CafeInvoice):
    """Record cost of goods sold for the ingredients actually deducted for this invoice."""
    if invoice.status != CafeInvoice.Status.PAID:
        return None
    if JournalEntry.objects.filter(cafe=invoice.cafe, source_type="invoice_cogs", source_id=str(invoice.pk)).exists():
        return None
    transactions = list(InventoryTransaction.objects.filter(
        invoice=invoice,
        transaction_type__in=[
            InventoryTransaction.TransactionType.INVOICE_DEDUCTION,
            InventoryTransaction.TransactionType.ORDER_DEDUCTION,
        ],
    ))
    amount = _invoice_transaction_cost(invoice, transactions)
    if amount <= 0:
        return None
    return _post_entry(
        cafe=invoice.cafe, source_type="invoice_cogs", source_id=invoice.pk,
        memo=f"بهای تمام‌شده فاکتور {invoice.invoice_number}",
        lines=[
            {"account": "5000", "debit": amount, "description": "بهای تمام‌شده فروش"},
            {"account": "1100", "credit": amount, "description": "کاهش موجودی مواد"},
        ],
        user=invoice.created_by,
        entry_date=invoice.paid_at.date() if invoice.paid_at else None,
    )


@transaction.atomic
def post_refund_cogs(refund):
    """Reverse the cost of the ingredients returned to stock by this refund."""
    refund = type(refund).objects.select_related("invoice", "invoice__cafe").get(pk=refund.pk)
    transactions = list(InventoryTransaction.objects.filter(
        refund=refund, transaction_type=InventoryTransaction.TransactionType.REFUND_RETURN,
    ))
    amount = _invoice_transaction_cost(refund.invoice, transactions)
    if amount <= 0:
        return None
    return _post_entry(
        cafe=refund.invoice.cafe, source_type="refund_cogs", source_id=refund.pk,
        memo=f"برگشت بهای تمام‌شده مرجوعی فاکتور {refund.invoice.invoice_number}",
        lines=[
            {"account": "1100", "debit": amount, "description": "بازگشت موجودی مواد مرجوعی"},
            {"account": "5000", "credit": amount, "description": "کاهش بهای تمام‌شده فروش"},
        ],
        user=refund.created_by, entry_date=refund.created_at.date(),
    )


@transaction.atomic
def post_void_cogs(invoice: CafeInvoice, user=None, reason=""):
    """Reverse the remaining cost of goods sold when a paid invoice is cancelled."""
    if JournalEntry.objects.filter(cafe=invoice.cafe, source_type="void_cogs", source_id=str(invoice.pk)).exists():
        return None
    original = JournalEntry.objects.filter(
        cafe=invoice.cafe, source_type="invoice_cogs", source_id=str(invoice.pk),
        status=JournalEntry.Status.POSTED,
    ).prefetch_related("lines__account").first()
    if original is None:
        return None
    original_cost = sum(
        (line.debit for line in original.lines.all() if line.account.code == "5000"), Decimal("0.00")
    )
    refund_ids = [str(pk) for pk in invoice.refunds.values_list("pk", flat=True)]
    reversed_cost = Decimal("0.00")
    if refund_ids:
        refund_entries = JournalEntry.objects.filter(
            cafe=invoice.cafe, source_type="refund_cogs", source_id__in=refund_ids,
            status=JournalEntry.Status.POSTED,
        ).prefetch_related("lines__account")
        for entry in refund_entries:
            reversed_cost += sum(
                (line.credit for line in entry.lines.all() if line.account.code == "5000"), Decimal("0.00")
            )
    remaining = (original_cost - reversed_cost).quantize(Decimal("0.01"))
    if remaining <= 0:
        return None
    return _post_entry(
        cafe=invoice.cafe, source_type="void_cogs", source_id=invoice.pk,
        memo=f"برگشت بهای تمام‌شده ابطال فاکتور {invoice.invoice_number}",
        lines=[
            {"account": "1100", "debit": remaining, "description": "بازگشت موجودی مواد ابطال فاکتور"},
            {"account": "5000", "credit": remaining, "description": "کاهش بهای تمام‌شده فروش"},
        ],
        user=user, entry_date=invoice.cancelled_at.date() if invoice.cancelled_at else None,
    )


@transaction.atomic
def post_expense(expense: Expense):
    if expense.status != Expense.Status.ACTIVE:
        return None
    return _post_entry(
        cafe=expense.cafe, source_type="expense", source_id=expense.pk,
        memo=f"ثبت هزینه: {expense.title}",
        lines=[
            {"account": "6000", "debit": expense.amount, "description": expense.title},
            {"account": "1000", "credit": expense.amount, "description": "پرداخت هزینه از صندوق"},
        ], user=expense.created_by, entry_date=expense.spent_at,
    )


@transaction.atomic
def post_invoice_refund(refund):
    if refund.amount <= 0:
        return None
    payment_account = "1000" if refund.payment_method == CafeInvoice.PaymentMethod.CASH else "1010"
    return _post_entry(
        cafe=refund.invoice.cafe, source_type="refund", source_id=refund.pk,
        memo=f"مرجوعی فاکتور {refund.invoice.invoice_number}",
        lines=[
            {"account": "4080", "debit": refund.amount, "description": "مرجوعی فروش"},
            {"account": payment_account, "credit": refund.amount, "description": "بازپرداخت به مشتری"},
        ], user=refund.created_by, entry_date=refund.created_at.date(),
    )


@transaction.atomic
def post_purchase_receipt(receipt: PurchaseReceipt):
    if receipt.status != PurchaseReceipt.Status.ACTIVE or receipt.total_amount <= 0:
        return None
    party = receipt.supplier
    return _post_entry(
        cafe=receipt.cafe, source_type="purchase_receipt", source_id=receipt.pk,
        memo=f"رسید خرید {receipt.receipt_number}",
        lines=[
            {"account": "1100", "debit": receipt.total_amount, "description": "ورود کالا به انبار"},
            {"account": "2000", "credit": receipt.total_amount, "description": "بدهی خرید",
             "party_type": JournalLine.PartyType.SUPPLIER if party else "", "party_id": party.pk if party else None,
             "party_label": party.name if party else ""},
        ], user=receipt.created_by, entry_date=receipt.purchased_at,
    )


@transaction.atomic
def reverse_source_entry(*, cafe, source_type, source_id, user, reason):
    original = JournalEntry.objects.filter(cafe=cafe, source_type=source_type, source_id=str(source_id), status=JournalEntry.Status.POSTED).first()
    if original is None:
        return None
    existing = JournalEntry.objects.filter(cafe=cafe, reversal_of=original).first()
    if existing:
        return existing
    reversed_lines = [
        {"account": line.account.code, "debit": line.credit, "credit": line.debit,
         "description": f"برگشت: {line.description}", "party_type": line.party_type,
         "party_id": line.party_id, "party_label": line.party_label}
        for line in original.lines.select_related("account").all()
    ]
    reversal = _post_entry(cafe=cafe, source_type="reversal", source_id=f"{source_type}:{source_id}",
        memo=f"برگشت سند {original.entry_number}: {reason}", lines=reversed_lines,
        user=user, reversal_of=original)
    original.status = JournalEntry.Status.REVERSED
    original.save(update_fields=["status"])
    return reversal


def party_balances(cafe):
    rows = JournalLine.objects.filter(
        entry__cafe=cafe, entry__status=JournalEntry.Status.POSTED,
        account__code__in=["2000", "1200"],
    ).values("account__code", "party_type", "party_id", "party_label").annotate(
        debit_total=Sum("debit"), credit_total=Sum("credit")
    )
    result = []
    for row in rows:
        debit = row["debit_total"] or Decimal("0")
        credit = row["credit_total"] or Decimal("0")
        balance = credit - debit if row["account__code"] == "2000" else debit - credit
        if balance:
            result.append({
                "account_code": row["account__code"], "party_type": row["party_type"],
                "party_id": row["party_id"], "party_label": row["party_label"],
                "balance": balance,
                "direction": "payable" if row["account__code"] == "2000" else "receivable",
            })
    return result


@transaction.atomic
def create_settlement(*, cafe, user, direction, party_type, party_id, party_label, amount, payment_method, reference="", note="", idempotency_key=""):
    amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValidationError({"amount": "مبلغ تسویه باید بیشتر از صفر باشد."})
    if direction == FinanceSettlement.Direction.PAYABLE and party_type not in {JournalLine.PartyType.SUPPLIER, JournalLine.PartyType.DISTRIBUTOR}:
        raise ValidationError({"party_type": "پرداخت بدهی فقط برای تأمین‌کننده یا شرکت پخش مجاز است."})
    if direction == FinanceSettlement.Direction.RECEIVABLE and party_type != JournalLine.PartyType.CUSTOMER:
        raise ValidationError({"party_type": "دریافت طلب فقط برای مشتری مجاز است."})
    if idempotency_key:
        existing = FinanceSettlement.objects.filter(cafe=cafe, idempotency_key=idempotency_key).select_related("journal_entry").first()
        if existing:
            return existing
    account_code = "2000" if direction == FinanceSettlement.Direction.PAYABLE else "1200"
    party_query = JournalLine.objects.filter(
        entry__cafe=cafe, entry__status=JournalEntry.Status.POSTED,
        account__code=account_code, party_type=party_type,
    )
    if party_id is not None:
        party_query = party_query.filter(party_id=party_id)
    else:
        party_query = party_query.filter(party_id__isnull=True, party_label=party_label)
    totals = party_query.aggregate(debit=Sum("debit"), credit=Sum("credit"))
    outstanding = (totals["credit"] or Decimal("0")) - (totals["debit"] or Decimal("0")) if account_code == "2000" else (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if outstanding < amount:
        raise ValidationError({"amount": f"مبلغ تسویه از مانده طرف حساب بیشتر است. مانده فعلی: {outstanding}."})
    settlement = FinanceSettlement.objects.create(
        cafe=cafe, direction=direction, party_type=party_type, party_id=party_id,
        party_label=party_label, amount=amount, payment_method=payment_method,
        reference=reference, note=note, idempotency_key=idempotency_key,
        journal_entry=None, created_by=user,
    )
    cash_account = "1000" if payment_method == FinanceSettlement.PaymentMethod.CASH else "1010"
    if direction == FinanceSettlement.Direction.PAYABLE:
        lines = [
            {"account": "2000", "debit": amount, "description": "کاهش بدهی تأمین‌کننده", "party_type": party_type, "party_id": party_id, "party_label": party_label},
            {"account": cash_account, "credit": amount, "description": "پرداخت به تأمین‌کننده"},
        ]
    else:
        lines = [
            {"account": cash_account, "debit": amount, "description": "دریافت از مشتری"},
            {"account": "1200", "credit": amount, "description": "کاهش مطالبات مشتری", "party_type": party_type, "party_id": party_id, "party_label": party_label},
        ]
    entry = _post_entry(cafe=cafe, source_type="settlement", source_id=settlement.pk,
        memo=f"تسویه {party_label}", lines=lines, user=user)
    settlement.journal_entry = entry
    settlement.save(update_fields=["journal_entry"])
    return settlement


def create_fiscal_period(*, cafe, user, name, start_date, end_date):
    name = (name or "").strip()
    if not name:
        raise ValidationError({"name": "نام دوره مالی الزامی است."})
    if start_date > end_date:
        raise ValidationError({"end_date": "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد."})
    if FiscalPeriod.objects.filter(cafe=cafe, name=name).exists():
        raise ValidationError({"name": "دوره مالی با این نام قبلاً ثبت شده است."})
    if FiscalPeriod.objects.filter(cafe=cafe, start_date__lte=end_date, end_date__gte=start_date).exists():
        raise ValidationError({"start_date": "این بازه با دوره مالی دیگری هم‌پوشانی دارد."})
    return FiscalPeriod.objects.create(
        cafe=cafe, name=name, start_date=start_date, end_date=end_date, created_by=user
    )


@transaction.atomic
def close_fiscal_period(*, cafe, period_id, user):
    period = FiscalPeriod.objects.select_for_update().filter(pk=period_id, cafe=cafe).first()
    if period is None:
        raise ValidationError("دوره مالی پیدا نشد.")
    if period.status == FiscalPeriod.Status.CLOSED:
        raise ValidationError("این دوره مالی قبلاً بسته شده است.")
    period.status = FiscalPeriod.Status.CLOSED
    period.closed_at = timezone.now()
    period.closed_by = user
    period.save(update_fields=["status", "closed_at", "closed_by"])
    return period


def _posted_lines(cafe, from_date=None, to_date=None):
    lines = JournalLine.objects.filter(entry__cafe=cafe, entry__status=JournalEntry.Status.POSTED)
    if from_date:
        lines = lines.filter(entry__entry_date__gte=from_date)
    if to_date:
        lines = lines.filter(entry__entry_date__lte=to_date)
    return lines


def _net_credit(lines, code):
    return (
        lines.filter(account__code=code).aggregate(total=Sum("credit"))["total"] or Decimal("0")
    ) - (
        lines.filter(account__code=code).aggregate(total=Sum("debit"))["total"] or Decimal("0")
    )


def _net_debit(lines, code):
    return (
        lines.filter(account__code=code).aggregate(total=Sum("debit"))["total"] or Decimal("0")
    ) - (
        lines.filter(account__code=code).aggregate(total=Sum("credit"))["total"] or Decimal("0")
    )


def income_statement(cafe, from_date=None, to_date=None):
    lines = _posted_lines(cafe, from_date, to_date)
    revenue = _net_credit(lines, "4000")
    discounts = _net_debit(lines, "4090")
    refunds = _net_debit(lines, "4080")
    net_sales = revenue - discounts - refunds
    cogs = _net_debit(lines, "5000")
    gross_profit = net_sales - cogs
    expenses = _net_debit(lines, "6000")
    return {
        "revenue": revenue,
        "discounts": discounts,
        "refunds": refunds,
        "net_sales": net_sales,
        "cost_of_goods_sold": cogs,
        "gross_profit": gross_profit,
        "operating_expenses": expenses,
        "net_profit": gross_profit - expenses,
    }


def balance_sheet(cafe, as_of=None):
    lines = _posted_lines(cafe, to_date=as_of)
    accounts = ensure_accounts(cafe)
    rows = lines.values("account__code").annotate(debit=Sum("debit"), credit=Sum("credit"))
    totals = {
        row["account__code"]: (row["debit"] or Decimal("0")) - (row["credit"] or Decimal("0"))
        for row in rows
    }
    assets, liabilities, equity = [], [], []
    total_assets = total_liabilities = equity_accounts = Decimal("0.00")
    revenue_total = expense_total = Decimal("0.00")
    for code, account in sorted(accounts.items()):
        net_debit = totals.get(code, Decimal("0.00"))
        if account.account_type == LedgerAccount.Type.ASSET:
            balance = net_debit
            if balance:
                assets.append({"code": code, "name": account.name, "balance": balance})
            total_assets += balance
        elif account.account_type == LedgerAccount.Type.LIABILITY:
            balance = -net_debit
            if balance:
                liabilities.append({"code": code, "name": account.name, "balance": balance})
            total_liabilities += balance
        elif account.account_type == LedgerAccount.Type.EQUITY:
            balance = -net_debit
            if balance:
                equity.append({"code": code, "name": account.name, "balance": balance})
            equity_accounts += balance
        elif account.account_type == LedgerAccount.Type.REVENUE:
            revenue_total += -net_debit
        elif account.account_type == LedgerAccount.Type.EXPENSE:
            expense_total += net_debit
    unclosed_profit = revenue_total - expense_total
    total_equity = equity_accounts + unclosed_profit
    return {
        "as_of": as_of.isoformat() if as_of else None,
        "assets": assets,
        "total_assets": total_assets,
        "liabilities": liabilities,
        "total_liabilities": total_liabilities,
        "equity": equity,
        "unclosed_profit": unclosed_profit,
        "total_equity": total_equity,
        "balanced": total_assets == total_liabilities + total_equity,
    }


def general_ledger(cafe, account_code, from_date=None, to_date=None):
    accounts = ensure_accounts(cafe)
    account = accounts.get(account_code)
    if account is None:
        raise ValidationError({"account": "حساب انتخاب‌شده وجود ندارد."})
    base = JournalLine.objects.filter(
        entry__cafe=cafe, entry__status=JournalEntry.Status.POSTED, account=account
    )
    opening = Decimal("0.00")
    if from_date:
        opening_rows = base.filter(entry__entry_date__lt=from_date)
        opening = (
            opening_rows.aggregate(total=Sum("debit"))["total"] or Decimal("0")
        ) - (
            opening_rows.aggregate(total=Sum("credit"))["total"] or Decimal("0")
        )
    lines = base.select_related("entry").order_by("entry__entry_date", "entry_id", "id")
    if from_date:
        lines = lines.filter(entry__entry_date__gte=from_date)
    if to_date:
        lines = lines.filter(entry__entry_date__lte=to_date)
    running = opening
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    result_lines = []
    for line in lines:
        running += line.debit - line.credit
        total_debit += line.debit
        total_credit += line.credit
        result_lines.append({
            "entry_id": line.entry_id,
            "entry_number": line.entry.entry_number,
            "entry_date": line.entry.entry_date.isoformat(),
            "memo": line.entry.memo,
            "description": line.description,
            "debit": line.debit,
            "credit": line.credit,
            "balance": running,
        })
    return {
        "account": {"code": account.code, "name": account.name, "account_type": account.account_type},
        "from": from_date.isoformat() if from_date else None,
        "to": to_date.isoformat() if to_date else None,
        "opening_balance": opening,
        "lines": result_lines,
        "total_debit": total_debit,
        "total_credit": total_credit,
        "closing_balance": running,
    }


def finance_summary(cafe, from_date=None, to_date=None):
    entries = JournalEntry.objects.filter(cafe=cafe, status=JournalEntry.Status.POSTED)
    if from_date:
        entries = entries.filter(entry_date__gte=from_date)
    if to_date:
        entries = entries.filter(entry_date__lte=to_date)
    lines = JournalLine.objects.filter(entry__in=entries)
    revenue = lines.filter(account__code="4000").aggregate(total=Sum("credit"))["total"] or Decimal("0")
    discounts = lines.filter(account__code="4090").aggregate(total=Sum("debit"))["total"] or Decimal("0")
    refunds = lines.filter(account__code="4080").aggregate(total=Sum("debit"))["total"] or Decimal("0")
    expenses = lines.filter(account__code="6000").aggregate(total=Sum("debit"))["total"] or Decimal("0")
    purchases = lines.filter(account__code="1100").aggregate(total=Sum("debit"))["total"] or Decimal("0")
    cogs = _net_debit(lines, "5000")
    net_sales = revenue - discounts - refunds
    return {"revenue": revenue, "discounts": discounts, "refunds": refunds,
            "net_sales": net_sales, "cost_of_goods_sold": cogs,
            "gross_profit": net_sales - cogs, "operating_expenses": expenses,
            "inventory_purchases": purchases, "net_operating": net_sales-expenses,
            "entry_count": entries.count()}


def trial_balance(cafe, from_date=None, to_date=None):
    accounts = ensure_accounts(cafe)
    result = []
    for account in accounts.values():
        rows = JournalLine.objects.filter(entry__cafe=cafe, entry__status=JournalEntry.Status.POSTED, account=account)
        if from_date: rows = rows.filter(entry__entry_date__gte=from_date)
        if to_date: rows = rows.filter(entry__entry_date__lte=to_date)
        debit = rows.aggregate(total=Sum("debit"))["total"] or Decimal("0")
        credit = rows.aggregate(total=Sum("credit"))["total"] or Decimal("0")
        result.append({"code": account.code, "name": account.name, "account_type": account.account_type,
                       "debit": debit, "credit": credit, "balance": debit-credit})
    return result
