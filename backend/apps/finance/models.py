from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from apps.cafes.models import Cafe


class FiscalPeriod(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "باز"
        CLOSED = "closed", "بسته‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="fiscal_periods")
    name = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="closed_fiscal_periods")
    reopened_at = models.DateTimeField(null=True, blank=True)
    reopened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="reopened_fiscal_periods")
    reopen_reason = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="created_fiscal_periods")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["cafe", "name"], name="uq_fiscal_period_name"),
            models.CheckConstraint(condition=Q(end_date__gte=models.F("start_date")), name="chk_fiscal_period_range"),
            models.CheckConstraint(condition=~Q(status="closed") | Q(closed_at__isnull=False, closed_by__isnull=False), name="chk_fiscal_period_close_audit"),
        ]

    def __str__(self):
        return f"{self.name} ({self.start_date}..{self.end_date})"


class LedgerAccount(models.Model):
    class Type(models.TextChoices):
        ASSET = "asset", "دارایی"
        LIABILITY = "liability", "بدهی"
        EQUITY = "equity", "حقوق مالکانه"
        REVENUE = "revenue", "درآمد"
        EXPENSE = "expense", "هزینه"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="ledger_accounts")
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=120)
    account_type = models.CharField(max_length=20, choices=Type.choices)
    is_system = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]
        constraints = [models.UniqueConstraint(fields=["cafe", "code"], name="uq_ledger_account_code")]

    def __str__(self):
        return f"{self.code} — {self.name}"


class JournalEntry(models.Model):
    class Status(models.TextChoices):
        POSTED = "posted", "ثبت قطعی"
        REVERSED = "reversed", "معکوس‌شده"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="journal_entries")
    entry_number = models.CharField(max_length=40)
    source_type = models.CharField(max_length=32)
    source_id = models.CharField(max_length=80)
    memo = models.CharField(max_length=240)
    entry_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.POSTED)
    reversal_of = models.OneToOneField("self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversal")
    replaces = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="replaced_entries")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-entry_date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["cafe", "entry_number"], name="uq_journal_entry_number"),
            models.UniqueConstraint(fields=["cafe", "source_type", "source_id"], condition=~Q(source_type="manual"), name="uq_journal_source"),
        ]


class JournalLine(models.Model):
    class PartyType(models.TextChoices):
        SUPPLIER = "supplier", "تأمین‌کننده"
        CUSTOMER = "customer", "مشتری"
        DISTRIBUTOR = "distributor", "شرکت پخش"
        OTHER = "other", "سایر"

    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(LedgerAccount, on_delete=models.PROTECT, related_name="journal_lines")
    description = models.CharField(max_length=240, blank=True)
    debit = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0"))
    credit = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0"))
    party_type = models.CharField(max_length=20, choices=PartyType.choices, blank=True)
    party_id = models.PositiveBigIntegerField(null=True, blank=True)
    party_label = models.CharField(max_length=180, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=Q(debit__gte=0) & Q(credit__gte=0), name="chk_journal_line_nonnegative"),
            models.CheckConstraint(condition=(Q(debit__gt=0, credit=0) | Q(credit__gt=0, debit=0)), name="chk_journal_line_one_side"),
        ]


class FinanceSettlement(models.Model):
    class Direction(models.TextChoices):
        PAYABLE = "payable", "پرداخت به تأمین‌کننده"
        RECEIVABLE = "receivable", "دریافت از مشتری"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "نقدی"
        BANK = "bank", "انتقال بانکی"
        CARD = "card", "کارت‌خوان"
        OTHER = "other", "سایر"

    cafe = models.ForeignKey(Cafe, on_delete=models.PROTECT, related_name="finance_settlements")
    direction = models.CharField(max_length=20, choices=Direction.choices)
    party_type = models.CharField(max_length=20, choices=JournalLine.PartyType.choices)
    party_id = models.PositiveBigIntegerField(null=True, blank=True)
    party_label = models.CharField(max_length=180)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.BANK)
    reference = models.CharField(max_length=100, blank=True)
    note = models.TextField(blank=True)
    idempotency_key = models.CharField(max_length=100, blank=True)
    journal_entry = models.OneToOneField(JournalEntry, on_delete=models.PROTECT, null=True, blank=True, related_name="settlement")
    settled_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-settled_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="chk_settlement_amount_positive"),
            models.UniqueConstraint(fields=["cafe", "idempotency_key"], condition=~Q(idempotency_key=""), name="uq_settlement_idempotency"),
        ]
