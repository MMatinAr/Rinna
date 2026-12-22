from datetime import timedelta
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, Sum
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


ENTRY_STATUSES = (JournalEntry.Status.POSTED, JournalEntry.Status.REVERSED)

SYSTEM_ACCOUNTS = [
    ("1000", "صندوق نقدی", LedgerAccount.Type.ASSET),
    ("1010", "بانک", LedgerAccount.Type.ASSET),
    ("1100", "موجودی مواد و کالا", LedgerAccount.Type.ASSET),
    ("1200", "حساب‌های دریافتنی", LedgerAccount.Type.ASSET),
    ("2000", "حساب‌های پرداختنی", LedgerAccount.Type.LIABILITY),
    ("2100", "مالیات پرداختنی", LedgerAccount.Type.LIABILITY),
    ("3000", "سرمایه", LedgerAccount.Type.EQUITY),
    ("3100", "سود و زیان انباشته", LedgerAccount.Type.EQUITY),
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


def _post_entry(*, cafe, source_type, source_id, memo, lines, user=None, entry_date=None, reversal_of=None, allow_inactive=False, replaces=None):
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
    if allow_inactive:
        accounts = {account.code: account for account in LedgerAccount.objects.filter(cafe=cafe)}
    normalized = []
    debit_total = Decimal("0")
    credit_total = Decimal("0")
    for row in lines:
        debit = Decimal(str(row.get("debit", 0))).quantize(Decimal("0.01"))
        credit = Decimal(str(row.get("credit", 0))).quantize(Decimal("0.01"))
        if (debit > 0) == (credit > 0) or debit < 0 or credit < 0:
            raise ValidationError("هر ردیف سند باید دقیقاً یک طرف بدهکار یا بستانکار داشته باشد.")
        account = accounts.get(row.get("account"))
        if account is None or (not allow_inactive and not account.is_active):
            raise ValidationError({"account": f"حساب {row.get('account', '')} تعریف نشده یا غیرفعال است."})
        debit_total += debit
        credit_total += credit
        normalized.append((account, debit, credit, row.get("description", ""), row.get("party_type", ""), row.get("party_id"), row.get("party_label", "")))
    if not normalized or debit_total != credit_total:
        raise ValidationError("سند حسابداری تراز نیست.")
    entry = JournalEntry.objects.create(
        cafe=cafe, entry_number=_entry_number(cafe), source_type=source_type,
        source_id=str(source_id), memo=memo, entry_date=entry_date,
        created_by=user, reversal_of=reversal_of, replaces=replaces,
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
def post_purchase_return(*, cafe, return_id, receipt, amount, user, memo):
    """Post the payable/inventory correction for an approved distributor return."""
    amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if amount <= 0:
        return None
    party = receipt.supplier
    return _post_entry(
        cafe=cafe,
        source_type="purchase_return",
        source_id=return_id,
        memo=memo,
        lines=[
            {
                "account": "2000",
                "debit": amount,
                "description": "کاهش بدهی خرید به‌دلیل مرجوعی",
                "party_type": JournalLine.PartyType.SUPPLIER if party else "",
                "party_id": party.pk if party else None,
                "party_label": party.name if party else "",
            },
            {
                "account": "1100",
                "credit": amount,
                "description": "خروج کالا از انبار به‌دلیل مرجوعی",
            },
        ],
        user=user,
    )


@transaction.atomic
def _reverse_entry(*, entry, user, reason, entry_date=None):
    existing = JournalEntry.objects.filter(cafe=entry.cafe, reversal_of=entry).first()
    if existing:
        return existing
    reversed_lines = [
        {"account": line.account.code, "debit": line.credit, "credit": line.debit,
         "description": f"برگشت: {line.description}", "party_type": line.party_type,
         "party_id": line.party_id, "party_label": line.party_label}
        for line in entry.lines.select_related("account").all()
    ]
    reversal = _post_entry(cafe=entry.cafe, source_type="reversal", source_id=f"{entry.source_type}:{entry.pk}",
        memo=f"برگشت سند {entry.entry_number}: {reason}"[:240], lines=reversed_lines,
        user=user, reversal_of=entry, entry_date=entry_date or timezone.localdate(),
        allow_inactive=True)
    entry.status = JournalEntry.Status.REVERSED
    entry.save(update_fields=["status"])
    return reversal


@transaction.atomic
def reverse_source_entry(*, cafe, source_type, source_id, user, reason):
    original = JournalEntry.objects.filter(cafe=cafe, source_type=source_type, source_id=str(source_id), status=JournalEntry.Status.POSTED).first()
    if original is None:
        return None
    return _reverse_entry(entry=original, user=user, reason=reason)


def party_balances(cafe):
    rows = JournalLine.objects.filter(
        entry__cafe=cafe, entry__status__in=ENTRY_STATUSES,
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
    # Serialize settlements per cafe so concurrent retries and concurrent
    # balance calculations cannot both pass the checks.
    Cafe.objects.select_for_update().get(pk=cafe.pk)
    if idempotency_key:
        existing = FinanceSettlement.objects.filter(cafe=cafe, idempotency_key=idempotency_key).select_related("journal_entry").first()
        if existing:
            return existing
    account_code = "2000" if direction == FinanceSettlement.Direction.PAYABLE else "1200"
    party_query = JournalLine.objects.filter(
        entry__cafe=cafe, entry__status__in=ENTRY_STATUSES,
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


@transaction.atomic
def create_fiscal_period(*, cafe, user, name, start_date, end_date):
    # Lock the cafe row so period creation cannot race with another creation or
    # with _post_entry checking whether the date falls into a closed period.
    Cafe.objects.select_for_update().get(pk=cafe.pk)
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
    # Same lock order as _post_entry (cafe first): postings cannot slip in
    # between reading the balances and closing the period.
    Cafe.objects.select_for_update().get(pk=cafe.pk)
    period = FiscalPeriod.objects.select_for_update().filter(pk=period_id, cafe=cafe).first()
    if period is None:
        raise ValidationError("دوره مالی پیدا نشد.")
    if period.status == FiscalPeriod.Status.CLOSED:
        raise ValidationError("این دوره مالی قبلاً بسته شده است.")
    ensure_accounts(cafe)
    balances = (
        JournalLine.objects.filter(
            entry__cafe=cafe,
            entry__status__in=ENTRY_STATUSES,
            entry__entry_date__lte=period.end_date,
            account__account_type__in=[
                LedgerAccount.Type.REVENUE,
                LedgerAccount.Type.EXPENSE,
            ],
        )
        .values("account__code")
        .annotate(debit=Sum("debit"), credit=Sum("credit"))
        .order_by("account__code")
    )
    closing_lines = []
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    for row in balances:
        net_debit = (row["debit"] or Decimal("0")) - (row["credit"] or Decimal("0"))
        if net_debit > 0:
            closing_lines.append(
                {
                    "account": row["account__code"],
                    "credit": net_debit,
                    "description": "بستن حساب هزینه دوره",
                }
            )
            total_credit += net_debit
        elif net_debit < 0:
            closing_lines.append(
                {
                    "account": row["account__code"],
                    "debit": -net_debit,
                    "description": "بستن حساب درآمد دوره",
                }
            )
            total_debit += -net_debit
    if closing_lines:
        difference = total_debit - total_credit
        if difference > 0:
            closing_lines.append(
                {
                    "account": "3100",
                    "credit": difference,
                    "description": "انتقال سود دوره به سود و زیان انباشته",
                }
            )
        elif difference < 0:
            closing_lines.append(
                {
                    "account": "3100",
                    "debit": -difference,
                    "description": "انتقال زیان دوره به سود و زیان انباشته",
                }
            )
        closing_source_id = str(period.pk)
        if JournalEntry.objects.filter(
            cafe=cafe, source_type="period_close", source_id=closing_source_id
        ).exists():
            attempt = 2
            while JournalEntry.objects.filter(
                cafe=cafe,
                source_type="period_close",
                source_id=f"{period.pk}:{attempt}",
            ).exists():
                attempt += 1
            closing_source_id = f"{period.pk}:{attempt}"
        _post_entry(
            cafe=cafe,
            source_type="period_close",
            source_id=closing_source_id,
            memo=f"سند اختتامیه دوره مالی {period.name}",
            lines=closing_lines,
            user=user,
            entry_date=period.end_date,
            allow_inactive=True,
        )
    period.status = FiscalPeriod.Status.CLOSED
    period.closed_at = timezone.now()
    period.closed_by = user
    period.save(update_fields=["status", "closed_at", "closed_by"])
    return period


@transaction.atomic
def reopen_fiscal_period(*, cafe, period_id, user, reason):
    Cafe.objects.select_for_update().get(pk=cafe.pk)
    period = FiscalPeriod.objects.select_for_update().filter(pk=period_id, cafe=cafe).first()
    if period is None:
        raise ValidationError("دوره مالی پیدا نشد.")
    if period.status != FiscalPeriod.Status.CLOSED:
        raise ValidationError("این دوره مالی بسته نیست.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "دلیل بازگشایی الزامی است."})
    if len(reason) > 500:
        raise ValidationError({"reason": "دلیل بازگشایی حداکثر ۵۰۰ کاراکتر است."})
    if FiscalPeriod.objects.filter(
        cafe=cafe, status=FiscalPeriod.Status.CLOSED, start_date__gt=period.end_date
    ).exists():
        raise ValidationError(
            "ابتدا دوره‌های مالی بعدی را بازگشایی کنید."
        )
    period.status = FiscalPeriod.Status.OPEN
    period.reopened_at = timezone.now()
    period.reopened_by = user
    period.reopen_reason = reason
    period.save(update_fields=["status", "reopened_at", "reopened_by", "reopen_reason"])
    closing = (
        JournalEntry.objects.filter(
            cafe=cafe,
            source_type="period_close",
            status=JournalEntry.Status.POSTED,
        )
        .filter(Q(source_id=str(period.pk)) | Q(source_id__startswith=f"{period.pk}:"))
        .order_by("-id")
        .first()
    )
    if closing is not None:
        _reverse_entry(
            entry=closing,
            user=user,
            reason=f"بازگشایی دوره مالی: {reason}",
            entry_date=period.end_date,
        )
    return period


def _report_accounts(cafe):
    ensure_accounts(cafe)
    return {
        account.code: account
        for account in LedgerAccount.objects.filter(cafe=cafe)
        .filter(Q(is_active=True) | Q(journal_lines__isnull=False))
        .distinct()
    }


def _posted_lines(cafe, from_date=None, to_date=None, exclude_closing=False):
    lines = JournalLine.objects.filter(entry__cafe=cafe, entry__status__in=ENTRY_STATUSES)
    if exclude_closing:
        lines = lines.exclude(
            Q(entry__source_type="period_close")
            | Q(
                entry__source_type="reversal",
                entry__reversal_of__source_type="period_close",
            )
        )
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
    lines = _posted_lines(cafe, from_date, to_date, exclude_closing=True)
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
    accounts = _report_accounts(cafe)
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
    accounts = _report_accounts(cafe)
    account = accounts.get(account_code)
    if account is None:
        raise ValidationError({"account": "حساب انتخاب‌شده وجود ندارد."})
    base = JournalLine.objects.filter(
        entry__cafe=cafe, entry__status__in=ENTRY_STATUSES, account=account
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
    entries = JournalEntry.objects.filter(cafe=cafe, status__in=ENTRY_STATUSES).exclude(
        Q(source_type="period_close")
        | Q(source_type="reversal", reversal_of__source_type="period_close")
    )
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
    accounts = _report_accounts(cafe)
    result = []
    for account in accounts.values():
        rows = JournalLine.objects.filter(entry__cafe=cafe, entry__status__in=ENTRY_STATUSES, account=account)
        if from_date: rows = rows.filter(entry__entry_date__gte=from_date)
        if to_date: rows = rows.filter(entry__entry_date__lte=to_date)
        debit = rows.aggregate(total=Sum("debit"))["total"] or Decimal("0")
        credit = rows.aggregate(total=Sum("credit"))["total"] or Decimal("0")
        result.append({"code": account.code, "name": account.name, "account_type": account.account_type,
                       "debit": debit, "credit": credit, "balance": debit-credit})
    return result


def _clean_account_code(value):
    code = (value or "").strip()
    if not code:
        raise ValidationError({"code": "کد سرفصل الزامی است."})
    if len(code) > 20:
        raise ValidationError({"code": "کد سرفصل حداکثر ۲۰ کاراکتر است."})
    return code


def _clean_account_name(value):
    name = (value or "").strip()
    if not name:
        raise ValidationError({"name": "نام سرفصل الزامی است."})
    if len(name) > 120:
        raise ValidationError({"name": "نام سرفصل حداکثر ۱۲۰ کاراکتر است."})
    return name


@transaction.atomic
def create_ledger_account(*, cafe, user, code, name, account_type, is_active=True):
    ensure_accounts(cafe)
    code = _clean_account_code(code)
    name = _clean_account_name(name)
    if account_type not in LedgerAccount.Type.values:
        raise ValidationError({"account_type": "نوع سرفصل معتبر نیست."})
    if LedgerAccount.objects.filter(cafe=cafe, code=code).exists():
        raise ValidationError({"code": "این کد سرفصل قبلاً ثبت شده است."})
    return LedgerAccount.objects.create(
        cafe=cafe,
        code=code,
        name=name,
        account_type=account_type,
        is_system=False,
        is_active=is_active,
    )


@transaction.atomic
def update_ledger_account(*, cafe, account_id, payload):
    account = (
        LedgerAccount.objects.select_for_update()
        .filter(pk=account_id, cafe=cafe)
        .first()
    )
    if account is None:
        raise ValidationError("سرفصل حساب پیدا نشد.")
    if account.is_system:
        raise ValidationError("سرفصل سیستمی فقط‌خواندنی است و قابل ویرایش نیست.")
    new_code = _clean_account_code(payload.get("code", account.code))
    new_name = _clean_account_name(payload.get("name", account.name))
    new_type = payload.get("account_type", account.account_type)
    if new_type not in LedgerAccount.Type.values:
        raise ValidationError({"account_type": "نوع سرفصل معتبر نیست."})
    has_lines = account.journal_lines.exists()
    if has_lines and (
        new_code != account.code or new_type != account.account_type
    ):
        raise ValidationError(
            "سرفصل دارای سند حسابداری است؛ کد و نوع آن قابل تغییر نیست."
        )
    if (
        new_code != account.code
        and LedgerAccount.objects.filter(cafe=cafe, code=new_code)
        .exclude(pk=account.pk)
        .exists()
    ):
        raise ValidationError({"code": "این کد سرفصل قبلاً ثبت شده است."})
    account.code = new_code
    account.name = new_name
    account.account_type = new_type
    if "is_active" in payload:
        account.is_active = payload["is_active"]
    account.save(update_fields=["code", "name", "account_type", "is_active"])
    return account


@transaction.atomic
def create_manual_entry(*, cafe, user, memo, lines, entry_date=None, replaces=None):
    """Create a balanced manual journal entry using any active cafe account."""
    memo = (memo or "").strip()
    if not memo:
        raise ValidationError({"memo": "شرح سند الزامی است."})
    if len(memo) > 240:
        raise ValidationError({"memo": "شرح سند حداکثر ۲۴۰ کاراکتر است."})
    if entry_date is None:
        entry_date = timezone.localdate()
    if not lines:
        raise ValidationError({"lines": "سند باید حداقل یک ردیف داشته باشد."})
    ensure_accounts(cafe)
    active_codes = set(
        LedgerAccount.objects.filter(cafe=cafe, is_active=True).values_list("code", flat=True)
    )
    normalized = []
    debit_total = Decimal("0.00")
    credit_total = Decimal("0.00")
    for index, row in enumerate(lines, start=1):
        code = (row.get("account") or "").strip()
        if not code:
            raise ValidationError({"lines": f"ردیف {index}: حساب الزامی است."})
        if code not in active_codes:
            raise ValidationError({"lines": f"ردیف {index}: حساب {code} تعریف نشده یا غیرفعال است."})
        try:
            debit = Decimal(str(row.get("debit", 0) or 0)).quantize(Decimal("0.01"))
            credit = Decimal(str(row.get("credit", 0) or 0)).quantize(Decimal("0.01"))
        except InvalidOperation:
            raise ValidationError({"lines": f"ردیف {index}: مبلغ بدهکار یا بستانکار معتبر نیست."})
        if debit < 0 or credit < 0 or (debit > 0) == (credit > 0):
            raise ValidationError(
                {"lines": f"ردیف {index}: باید دقیقاً یک طرف بدهکار یا بستانکار مثبت باشد."}
            )
        party_type = row.get("party_type") or ""
        if party_type and party_type not in JournalLine.PartyType.values:
            raise ValidationError(
                {"lines": f"ردیف {index}: نوع طرف حساب معتبر نیست."}
            )
        debit_total += debit
        credit_total += credit
        normalized.append(
            {
                "account": code,
                "debit": debit,
                "credit": credit,
                "description": (row.get("description") or "")[:240],
                "party_type": party_type,
                "party_id": row.get("party_id"),
                "party_label": (row.get("party_label") or "")[:180],
            }
        )
    if debit_total != credit_total:
        raise ValidationError({"lines": "جمع بدهکار و بستانکار سند برابر نیست."})
    return _post_entry(
        cafe=cafe,
        source_type="manual",
        source_id=uuid4().hex,
        memo=memo,
        lines=normalized,
        user=user,
        entry_date=entry_date,
        replaces=replaces,
    )


@transaction.atomic
def correct_manual_entry(*, cafe, user, entry_id, reason, memo, lines, entry_date=None):
    """Reverse a posted manual entry and post its corrected replacement atomically."""
    original = (
        JournalEntry.objects.select_for_update()
        .filter(pk=entry_id, cafe=cafe)
        .first()
    )
    if original is None:
        raise ValidationError("سند حسابداری پیدا نشد.")
    if original.source_type != "manual":
        raise ValidationError("فقط سند دستی قابل اصلاح است.")
    if original.status != JournalEntry.Status.POSTED:
        raise ValidationError("این سند قبلاً برگشت شده است.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "دلیل اصلاح سند الزامی است."})
    if len(reason) > 500:
        raise ValidationError({"reason": "دلیل اصلاح حداکثر ۵۰۰ کاراکتر است."})
    if entry_date is None:
        entry_date = original.entry_date
    # Validate the replacement before touching the original entry.
    normalized_lines = []
    for row in lines:
        normalized_lines.append(dict(row))
    if not normalized_lines:
        raise ValidationError({"lines": "سند اصلاحی باید حداقل یک ردیف داشته باشد."})
    _reverse_entry(entry=original, user=user, reason=reason, entry_date=original.entry_date)
    return create_manual_entry(
        cafe=cafe,
        user=user,
        memo=memo,
        lines=normalized_lines,
        entry_date=entry_date,
        replaces=original,
    )


@transaction.atomic
def delete_ledger_account(*, cafe, account_id):
    account = (
        LedgerAccount.objects.select_for_update()
        .filter(pk=account_id, cafe=cafe)
        .first()
    )
    if account is None:
        raise ValidationError("سرفصل حساب پیدا نشد.")
    if account.is_system:
        raise ValidationError("سرفصل سیستمی فقط‌خواندنی است و قابل حذف نیست.")
    if account.journal_lines.exists():
        if account.is_active:
            account.is_active = False
            account.save(update_fields=["is_active"])
        return {"deleted": False, "deactivated": True}
    account.delete()
    return {"deleted": True, "deactivated": False}


def payable_aging(cafe, as_of=None):
    """Supplier payable aging with FIFO allocation of outstanding to receipts."""
    as_of = as_of or timezone.localdate()
    bucket_defs = [
        ("current", "سررسیدنشده"),
        ("days_1_30", "۱ تا ۳۰ روز"),
        ("days_31_60", "۳۱ تا ۶۰ روز"),
        ("days_61_90", "۶۱ تا ۹۰ روز"),
        ("over_90", "بیش از ۹۰ روز"),
    ]
    bucket_keys = [key for key, _label in bucket_defs] + ["unallocated"]
    party_rows = (
        JournalLine.objects.filter(
            entry__cafe=cafe,
            entry__status__in=ENTRY_STATUSES,
            account__code="2000",
            party_type=JournalLine.PartyType.SUPPLIER,
            entry__entry_date__lte=as_of,
        )
        .values("party_id", "party_label")
        .annotate(debit=Sum("debit"), credit=Sum("credit"))
    )
    grouped = {}
    for row in party_rows:
        key = (
            ("id", row["party_id"])
            if row["party_id"] is not None
            else ("label", row["party_label"] or "")
        )
        item = grouped.setdefault(
            key,
            {
                "party_id": row["party_id"],
                "party_label": "",
                "debit": Decimal("0"),
                "credit": Decimal("0"),
            },
        )
        item["debit"] += row["debit"] or Decimal("0")
        item["credit"] += row["credit"] or Decimal("0")
        if row["party_label"] and (
            (row["credit"] or Decimal("0")) > 0 or not item["party_label"]
        ):
            item["party_label"] = row["party_label"]
    suppliers = []
    totals = {key: Decimal("0.00") for key in bucket_keys}
    totals["outstanding"] = Decimal("0.00")
    for row in grouped.values():
        outstanding = (
            row["credit"] - row["debit"]
        ).quantize(Decimal("0.01"))
        if outstanding <= 0:
            continue
        receipts = []
        if row["party_id"] is not None:
            receipts = list(
                PurchaseReceipt.objects.filter(
                    cafe=cafe,
                    supplier_id=row["party_id"],
                    purchased_at__lte=as_of,
                    total_amount__gt=0,
                )
                .filter(
                    Q(status=PurchaseReceipt.Status.ACTIVE)
                    | Q(
                        status=PurchaseReceipt.Status.VOIDED,
                        voided_at__isnull=False,
                        voided_at__date__gt=as_of,
                    )
                )
                .select_related("supplier")
                .order_by("purchased_at", "id")
            )
        remaining = outstanding
        bucket_amounts = {key: Decimal("0.00") for key in bucket_keys}
        documents = []
        for receipt in receipts:
            if remaining <= 0:
                break
            amount = min(remaining, receipt.total_amount).quantize(Decimal("0.01"))
            due_date = receipt.due_date or (
                receipt.purchased_at + timedelta(days=30)
            )
            days_overdue = (as_of - due_date).days
            if days_overdue <= 0:
                key = "current"
            elif days_overdue <= 30:
                key = "days_1_30"
            elif days_overdue <= 60:
                key = "days_31_60"
            elif days_overdue <= 90:
                key = "days_61_90"
            else:
                key = "over_90"
            bucket_amounts[key] += amount
            documents.append(
                {
                    "receipt_id": receipt.pk,
                    "receipt_number": receipt.receipt_number,
                    "purchased_at": receipt.purchased_at.isoformat(),
                    "due_date": due_date.isoformat(),
                    "days_overdue": max(days_overdue, 0),
                    "amount": amount,
                    "bucket": key,
                }
            )
            remaining -= amount
        if remaining > 0:
            remaining = remaining.quantize(Decimal("0.01"))
            bucket_amounts["unallocated"] += remaining
            documents.append(
                {
                    "receipt_id": None,
                    "receipt_number": None,
                    "purchased_at": None,
                    "due_date": None,
                    "days_overdue": None,
                    "amount": remaining,
                    "bucket": "unallocated",
                }
            )
        label = row["party_label"] or (
            receipts[0].supplier.name if receipts and receipts[0].supplier_id else ""
        )
        suppliers.append(
            {
                "party_id": row["party_id"],
                "party_label": label,
                "outstanding": outstanding,
                "current": bucket_amounts["current"],
                "days_1_30": bucket_amounts["days_1_30"],
                "days_31_60": bucket_amounts["days_31_60"],
                "days_61_90": bucket_amounts["days_61_90"],
                "over_90": bucket_amounts["over_90"],
                "unallocated": bucket_amounts["unallocated"],
                "documents": documents,
            }
        )
        totals["outstanding"] += outstanding
        for key in bucket_keys:
            totals[key] += bucket_amounts[key]
    suppliers.sort(key=lambda item: (-item["outstanding"], item["party_label"]))
    return {
        "as_of": as_of.isoformat(),
        "buckets": [
            {"key": key, "label": label} for key, label in bucket_defs
        ],
        "suppliers": suppliers,
        "totals": {
            key: value.quantize(Decimal("0.01"))
            for key, value in totals.items()
        },
    }
