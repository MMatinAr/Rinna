import threading
import time
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections, transaction
from django.db.models import Sum
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from apps.cafes.models import (
    Cafe,
    CafeEmployee,
    CafeInvoice,
    CafeProduct,
    Expense,
    Ingredient,
    ProductRecipeItem,
    PurchaseReceipt,
    Supplier,
)
from apps.cafes.services import (
    add_cafe_invoice_item,
    checkout_cafe_invoice,
    create_manual_cafe_invoice,
    refund_cafe_invoice,
    void_cafe_invoice,
    void_purchase_receipt,
)
from .models import FinanceSettlement, FiscalPeriod, JournalEntry, JournalLine, LedgerAccount
from .services import (
    balance_sheet,
    close_fiscal_period,
    correct_manual_entry,
    create_fiscal_period,
    create_ledger_account,
    create_manual_entry,
    create_settlement,
    reopen_fiscal_period,
    update_ledger_account,
    ensure_accounts,
    general_ledger,
    income_statement,
    payable_aging,
    post_expense,
    post_purchase_receipt,
    reverse_source_entry,
    trial_balance,
)


class CafeFinanceLedgerTests(TestCase):
    def setUp(self):
        User=get_user_model()
        self.user=User.objects.create_user(username="finance-owner",password="StrongPass123!")
        self.cafe=Cafe.objects.create(name="کافه مالی",slug="finance-cafe")
        CafeEmployee.objects.create(cafe=self.cafe,user=self.user,role=CafeEmployee.Role.MANAGER)
        self.accounts=ensure_accounts(self.cafe)

    def test_expense_posts_balanced_journal_entry(self):
        expense=Expense.objects.create(cafe=self.cafe,title="اجاره",amount=Decimal("100000"),created_by=self.user)
        entry=JournalEntry.objects.get(cafe=self.cafe,source_type="expense",source_id=str(expense.pk))
        self.assertEqual(entry.lines.aggregate(d=Sum("debit"))["d"],Decimal("100000.00"))
        self.assertEqual(entry.lines.aggregate(c=Sum("credit"))["c"],Decimal("100000.00"))

    def test_purchase_receipt_posts_payable_and_reversal(self):
        supplier=Supplier.objects.create(cafe=self.cafe,name="تأمین‌کننده تست")
        receipt=PurchaseReceipt.objects.create(cafe=self.cafe,supplier=supplier,receipt_number="PR-FIN-1",total_amount=Decimal("250000"),created_by=self.user)
        entry=JournalEntry.objects.get(cafe=self.cafe,source_type="purchase_receipt",source_id=str(receipt.pk))
        self.assertEqual(entry.lines.count(),2)
        reversal=reverse_source_entry(cafe=self.cafe,source_type="purchase_receipt",source_id=receipt.pk,user=self.user,reason="تست")
        entry.refresh_from_db()
        self.assertEqual(entry.status,JournalEntry.Status.REVERSED)
        self.assertEqual(reversal.reversal_of_id,entry.pk)
        trial={row["code"]:row for row in trial_balance(self.cafe)}
        self.assertEqual(trial["1100"]["balance"],Decimal("0.00"))
        self.assertEqual(trial["2000"]["balance"],Decimal("0.00"))

    def test_paid_invoice_posts_revenue_and_cash(self):
        invoice = CafeInvoice.objects.create(
            cafe=self.cafe, invoice_number="INV-FIN-1",
            subtotal=Decimal("100000"), total_price=Decimal("100000"),
            created_by=self.user,
        )
        invoice.status = CafeInvoice.Status.PAID
        invoice.paid_at = timezone.now()
        invoice.save(update_fields=["status", "paid_at", "updated_at"])
        entry = JournalEntry.objects.get(cafe=self.cafe, source_type="invoice", source_id=str(invoice.pk))
        self.assertEqual(entry.lines.count(), 2)
        self.assertEqual(entry.lines.aggregate(d=Sum("debit"))["d"], Decimal("100000.00"))
        self.assertEqual(entry.lines.aggregate(c=Sum("credit"))["c"], Decimal("100000.00"))

    def test_supplier_settlement_creates_one_balanced_journal(self):
        supplier = Supplier.objects.create(cafe=self.cafe, name="تأمین‌کننده تسویه")
        PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-FIN-SETTLE",
            total_amount=Decimal("45000"), created_by=self.user,
        )
        settlement = create_settlement(
            cafe=self.cafe, user=self.user, direction=FinanceSettlement.Direction.PAYABLE,
            party_type=JournalLine.PartyType.SUPPLIER, party_id=supplier.pk, party_label=supplier.name,
            amount=Decimal("45000"), payment_method=FinanceSettlement.PaymentMethod.BANK,
            idempotency_key="settlement-test-1",
        )
        self.assertIsNotNone(settlement.journal_entry_id)
        self.assertEqual(settlement.journal_entry.lines.aggregate(d=Sum("debit"))["d"], Decimal("45000.00"))
        self.assertEqual(settlement.journal_entry.lines.aggregate(c=Sum("credit"))["c"], Decimal("45000.00"))
        replay = create_settlement(
            cafe=self.cafe, user=self.user, direction=FinanceSettlement.Direction.PAYABLE,
            party_type=JournalLine.PartyType.SUPPLIER, party_id=77, party_label="تأمین‌کننده",
            amount=Decimal("45000"), payment_method=FinanceSettlement.PaymentMethod.BANK,
            idempotency_key="settlement-test-1",
        )
        self.assertEqual(settlement.pk, replay.pk)
        with self.assertRaises(ValidationError):
            create_settlement(
                cafe=self.cafe, user=self.user, direction=FinanceSettlement.Direction.PAYABLE,
                party_type=JournalLine.PartyType.SUPPLIER, party_id=supplier.pk, party_label=supplier.name,
                amount=Decimal("1"), payment_method=FinanceSettlement.PaymentMethod.BANK,
            )

    def test_system_accounts_are_created_once(self):
        ensure_accounts(self.cafe)
        self.assertEqual(JournalEntry.objects.filter(cafe=self.cafe).count(),0)
        self.assertEqual(self.cafe.ledger_accounts.count(),13)

    def _create_product_invoice(self):
        ingredient=Ingredient.objects.create(
            cafe=self.cafe,name="دانه قهوه",unit=Ingredient.Unit.GRAM,
            current_stock=Decimal("1000.000"),average_cost=Decimal("10.0000"),
        )
        product=CafeProduct.objects.create(
            cafe=self.cafe,name="اسپرسو",price=Decimal("500.00"),
            status=CafeProduct.Status.PUBLISHED,
        )
        ProductRecipeItem.objects.create(cafe_product=product,ingredient=ingredient,quantity=Decimal("10.000"))
        invoice=create_manual_cafe_invoice(cafe=self.cafe,user=self.user)
        item=add_cafe_invoice_item(invoice=invoice,product_id=product.pk,quantity=2)
        return ingredient,invoice,item

    def test_cogs_posts_on_payment_and_reverses_on_refund(self):
        ingredient,invoice,item=self._create_product_invoice()
        checkout_cafe_invoice(invoice=invoice,user=self.user,payment_method="cash")
        cogs=JournalEntry.objects.get(cafe=self.cafe,source_type="invoice_cogs",source_id=str(invoice.pk))
        self.assertEqual(cogs.lines.get(account__code="5000").debit,Decimal("200.00"))
        self.assertEqual(cogs.lines.get(account__code="1100").credit,Decimal("200.00"))
        ingredient.average_cost=Decimal("99.0000")
        ingredient.save(update_fields=["average_cost","updated_at"])
        refund=refund_cafe_invoice(
            invoice=CafeInvoice.objects.get(pk=invoice.pk),user=self.user,
            items=[{"invoice_item_id":item.pk,"quantity":1}],
        )
        refund_cogs=JournalEntry.objects.get(cafe=self.cafe,source_type="refund_cogs",source_id=str(refund.pk))
        self.assertEqual(refund_cogs.lines.get(account__code="5000").credit,Decimal("100.00"))
        self.assertEqual(refund_cogs.lines.get(account__code="1100").debit,Decimal("100.00"))

    def test_void_paid_invoice_reverses_cogs(self):
        ingredient,invoice,item=self._create_product_invoice()
        checkout_cafe_invoice(invoice=invoice,user=self.user,payment_method="cash")
        void_cafe_invoice(invoice=CafeInvoice.objects.get(pk=invoice.pk),user=self.user,reason="تست")
        void_cogs=JournalEntry.objects.get(cafe=self.cafe,source_type="void_cogs",source_id=str(invoice.pk))
        self.assertEqual(void_cogs.lines.get(account__code="5000").credit,Decimal("200.00"))
        self.assertEqual(void_cogs.lines.get(account__code="1100").debit,Decimal("200.00"))

    def test_fiscal_period_close_blocks_entries_and_rejects_overlap(self):
        today=timezone.localdate()
        period=create_fiscal_period(
            cafe=self.cafe,user=self.user,name="دوره تست",
            start_date=today-timedelta(days=5),end_date=today+timedelta(days=5),
        )
        with self.assertRaises(ValidationError):
            create_fiscal_period(
                cafe=self.cafe,user=self.user,name="دوره هم‌پوشان",
                start_date=today,end_date=today+timedelta(days=10),
            )
        closed=close_fiscal_period(cafe=self.cafe,period_id=period.pk,user=self.user)
        self.assertEqual(closed.status,FiscalPeriod.Status.CLOSED)
        self.assertEqual(closed.closed_by_id,self.user.pk)
        with self.assertRaises(ValidationError):
            close_fiscal_period(cafe=self.cafe,period_id=period.pk,user=self.user)
        with self.assertRaises(ValidationError):
            with transaction.atomic():
                Expense.objects.create(cafe=self.cafe,title="هزینه دوره بسته",amount=Decimal("1000"),created_by=self.user)
        self.assertFalse(JournalEntry.objects.filter(cafe=self.cafe,source_type="expense").exists())

    def test_income_statement_balance_sheet_and_general_ledger(self):
        supplier=Supplier.objects.create(cafe=self.cafe,name="تأمین‌کننده گزارش")
        PurchaseReceipt.objects.create(
            cafe=self.cafe,supplier=supplier,receipt_number="PR-RPT-1",
            total_amount=Decimal("250000"),created_by=self.user,
        )
        Expense.objects.create(cafe=self.cafe,title="اجاره",amount=Decimal("100000"),created_by=self.user)
        statement=income_statement(self.cafe)
        self.assertEqual(statement["operating_expenses"],Decimal("100000.00"))
        self.assertEqual(statement["net_profit"],Decimal("-100000.00"))
        sheet=balance_sheet(self.cafe)
        self.assertEqual(sheet["total_assets"],Decimal("150000.00"))
        self.assertEqual(sheet["total_liabilities"],Decimal("250000.00"))
        self.assertEqual(sheet["unclosed_profit"],Decimal("-100000.00"))
        self.assertTrue(sheet["balanced"])
        ledger=general_ledger(self.cafe,"6000")
        self.assertEqual(ledger["closing_balance"],Decimal("100000.00"))
        self.assertEqual(len(ledger["lines"]),1)
        with self.assertRaises(ValidationError):
            general_ledger(self.cafe,"9999")


    def test_closing_period_posts_closing_entry_and_preserves_reports(self):
        today = timezone.localdate()
        invoice = CafeInvoice.objects.create(
            cafe=self.cafe, invoice_number="INV-CLOSE-1",
            subtotal=Decimal("250000"), total_price=Decimal("250000"),
            created_by=self.user,
        )
        invoice.status = CafeInvoice.Status.PAID
        invoice.paid_at = timezone.now()
        invoice.save(update_fields=["status", "paid_at", "updated_at"])
        Expense.objects.create(
            cafe=self.cafe, title="اجاره", amount=Decimal("100000"), created_by=self.user
        )
        period = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره اختتامیه",
            start_date=today - timedelta(days=5), end_date=today + timedelta(days=5),
        )
        close_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user)
        entry = JournalEntry.objects.get(
            cafe=self.cafe, source_type="period_close", source_id=str(period.pk)
        )
        self.assertEqual(entry.entry_date, period.end_date)
        self.assertEqual(entry.lines.aggregate(d=Sum("debit"))["d"], Decimal("250000.00"))
        self.assertEqual(entry.lines.aggregate(c=Sum("credit"))["c"], Decimal("250000.00"))
        self.assertEqual(entry.lines.get(account__code="4000").debit, Decimal("250000.00"))
        self.assertEqual(entry.lines.get(account__code="6000").credit, Decimal("100000.00"))
        self.assertEqual(entry.lines.get(account__code="3100").credit, Decimal("150000.00"))
        statement = income_statement(
            self.cafe, today - timedelta(days=5), today + timedelta(days=5)
        )
        self.assertEqual(statement["revenue"], Decimal("250000.00"))
        self.assertEqual(statement["operating_expenses"], Decimal("100000.00"))
        self.assertEqual(statement["net_profit"], Decimal("150000.00"))
        trial = {row["code"]: row for row in trial_balance(self.cafe, to_date=period.end_date)}
        self.assertEqual(trial["4000"]["balance"], Decimal("0.00"))
        self.assertEqual(trial["6000"]["balance"], Decimal("0.00"))
        self.assertEqual(trial["3100"]["balance"], Decimal("-150000.00"))
        sheet = balance_sheet(self.cafe, as_of=period.end_date)
        self.assertTrue(sheet["balanced"])
        self.assertEqual(sheet["unclosed_profit"], Decimal("0.00"))
        self.assertEqual(sheet["total_equity"], Decimal("150000.00"))

    def test_closing_period_with_loss_debits_retained_earnings(self):
        today = timezone.localdate()
        Expense.objects.create(
            cafe=self.cafe, title="هزینه سنگین", amount=Decimal("200000"), created_by=self.user
        )
        period = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره زیان",
            start_date=today, end_date=today,
        )
        close_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user)
        entry = JournalEntry.objects.get(
            cafe=self.cafe, source_type="period_close", source_id=str(period.pk)
        )
        self.assertEqual(entry.lines.get(account__code="3100").debit, Decimal("200000.00"))
        self.assertEqual(entry.lines.get(account__code="6000").credit, Decimal("200000.00"))
        sheet = balance_sheet(self.cafe, as_of=today)
        self.assertTrue(sheet["balanced"])
        self.assertEqual(sheet["unclosed_profit"], Decimal("0.00"))

    def test_closing_period_without_activity_creates_no_entry(self):
        today = timezone.localdate()
        period = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره خالی",
            start_date=today, end_date=today,
        )
        close_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user)
        self.assertFalse(
            JournalEntry.objects.filter(
                cafe=self.cafe, source_type="period_close", source_id=str(period.pk)
            ).exists()
        )

    def test_payable_aging_allocates_fifo_and_buckets(self):
        today = timezone.localdate()
        supplier = Supplier.objects.create(cafe=self.cafe, name="تأمین‌کننده سن بدهی")
        old = PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-AGE-1",
            purchased_at=today - timedelta(days=100),
            due_date=today - timedelta(days=70),
            total_amount=Decimal("1000.00"), created_by=self.user,
        )
        mid = PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-AGE-2",
            purchased_at=today - timedelta(days=50),
            total_amount=Decimal("500.00"), created_by=self.user,
        )
        PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-AGE-3",
            purchased_at=today - timedelta(days=5),
            due_date=today + timedelta(days=10),
            total_amount=Decimal("300.00"), created_by=self.user,
        )
        create_settlement(
            cafe=self.cafe, user=self.user,
            direction=FinanceSettlement.Direction.PAYABLE,
            party_type=JournalLine.PartyType.SUPPLIER,
            party_id=supplier.pk, party_label=supplier.name,
            amount=Decimal("700.00"),
            payment_method=FinanceSettlement.PaymentMethod.BANK,
        )
        report = payable_aging(self.cafe, as_of=today)
        self.assertEqual(report["totals"]["outstanding"], Decimal("1100.00"))
        self.assertEqual(report["totals"]["days_61_90"], Decimal("1000.00"))
        self.assertEqual(report["totals"]["days_1_30"], Decimal("100.00"))
        self.assertEqual(report["totals"]["current"], Decimal("0.00"))
        row = report["suppliers"][0]
        self.assertEqual(row["party_id"], supplier.pk)
        self.assertEqual(len(row["documents"]), 2)
        self.assertEqual(row["documents"][0]["receipt_id"], old.pk)
        self.assertEqual(row["documents"][0]["bucket"], "days_61_90")
        self.assertEqual(row["documents"][0]["amount"], Decimal("1000.00"))
        self.assertEqual(row["documents"][1]["receipt_id"], mid.pk)
        self.assertEqual(row["documents"][1]["bucket"], "days_1_30")
        self.assertEqual(row["documents"][1]["amount"], Decimal("100.00"))
        earlier = payable_aging(self.cafe, as_of=today - timedelta(days=1))
        self.assertEqual(earlier["totals"]["outstanding"], Decimal("1800.00"))
        self.assertEqual(earlier["totals"]["days_61_90"], Decimal("1000.00"))
        self.assertEqual(earlier["totals"]["days_1_30"], Decimal("500.00"))
        self.assertEqual(earlier["totals"]["current"], Decimal("300.00"))


    def test_closing_period_handles_deactivated_custom_account(self):
        today = timezone.localdate()
        account = create_ledger_account(
            cafe=self.cafe, user=self.user, code="7000",
            name="هزینه تبلیغات", account_type=LedgerAccount.Type.EXPENSE,
        )
        create_manual_entry(
            cafe=self.cafe, user=self.user, memo="تبلیغات", entry_date=today,
            lines=[
                {"account": "7000", "debit": Decimal("500.00")},
                {"account": "1000", "credit": Decimal("500.00")},
            ],
        )
        update_ledger_account(
            cafe=self.cafe, account_id=account.pk, payload={"is_active": False}
        )
        period = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره سرفصل غیرفعال",
            start_date=today, end_date=today,
        )
        close_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user)
        entry = JournalEntry.objects.get(
            cafe=self.cafe, source_type="period_close", source_id=str(period.pk)
        )
        self.assertEqual(entry.lines.get(account__code="7000").credit, Decimal("500.00"))
        self.assertEqual(entry.lines.get(account__code="3100").debit, Decimal("500.00"))

    def test_payable_aging_merges_labels_and_handles_voided_receipts(self):
        today = timezone.localdate()
        supplier = Supplier.objects.create(cafe=self.cafe, name="تأمین‌کننده ادغام")
        PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-AGE-MERGE-1",
            purchased_at=today - timedelta(days=10),
            due_date=today + timedelta(days=20),
            total_amount=Decimal("1000.00"), created_by=self.user,
        )
        second = PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-AGE-MERGE-2",
            purchased_at=today - timedelta(days=30),
            due_date=today - timedelta(days=10),
            total_amount=Decimal("200.00"), created_by=self.user,
        )
        create_settlement(
            cafe=self.cafe, user=self.user,
            direction=FinanceSettlement.Direction.PAYABLE,
            party_type=JournalLine.PartyType.SUPPLIER,
            party_id=supplier.pk, party_label="برچسب متفاوت",
            amount=Decimal("400.00"),
            payment_method=FinanceSettlement.PaymentMethod.BANK,
        )
        void_purchase_receipt(receipt=second, user=self.user, reason="تست ابطال")
        report = payable_aging(self.cafe, as_of=today)
        self.assertEqual(len(report["suppliers"]), 1)
        self.assertEqual(report["totals"]["outstanding"], Decimal("600.00"))
        self.assertEqual(report["totals"]["current"], Decimal("600.00"))
        earlier = payable_aging(self.cafe, as_of=today - timedelta(days=1))
        self.assertEqual(earlier["totals"]["outstanding"], Decimal("1200.00"))
        self.assertEqual(earlier["totals"]["current"], Decimal("1000.00"))
        self.assertEqual(earlier["totals"]["days_1_30"], Decimal("200.00"))


    def test_reopen_fiscal_period_reverses_closing_and_allows_reposting(self):
        today = timezone.localdate()
        Expense.objects.create(
            cafe=self.cafe, title="هزینه اول", amount=Decimal("1000.00"), created_by=self.user
        )
        period = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره بازگشایی",
            start_date=today, end_date=today,
        )
        close_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user)
        with self.assertRaises(ValidationError):
            reopen_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user, reason=" ")
        reopened = reopen_fiscal_period(
            cafe=self.cafe, period_id=period.pk, user=self.user, reason="اصلاح هزینه"
        )
        self.assertEqual(reopened.status, FiscalPeriod.Status.OPEN)
        self.assertEqual(reopened.reopened_by_id, self.user.pk)
        self.assertEqual(reopened.reopen_reason, "اصلاح هزینه")
        first_close = JournalEntry.objects.get(
            cafe=self.cafe, source_type="period_close", source_id=str(period.pk)
        )
        self.assertEqual(first_close.status, JournalEntry.Status.REVERSED)
        self.assertTrue(JournalEntry.objects.filter(cafe=self.cafe, reversal_of=first_close).exists())
        with self.assertRaises(ValidationError):
            reopen_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user, reason="تکراری")
        reopened_statement = income_statement(self.cafe)
        self.assertEqual(reopened_statement["operating_expenses"], Decimal("1000.00"))
        self.assertEqual(reopened_statement["net_profit"], Decimal("-1000.00"))
        Expense.objects.create(
            cafe=self.cafe, title="هزینه دوم", amount=Decimal("2000.00"), created_by=self.user
        )
        self.assertTrue(
            JournalEntry.objects.filter(
                cafe=self.cafe, source_type="expense", memo__contains="هزینه دوم"
            ).exists()
        )
        close_fiscal_period(cafe=self.cafe, period_id=period.pk, user=self.user)
        second_close = JournalEntry.objects.get(
            cafe=self.cafe, source_type="period_close", source_id=f"{period.pk}:2"
        )
        self.assertEqual(second_close.lines.get(account__code="6000").credit, Decimal("3000.00"))
        self.assertEqual(second_close.lines.get(account__code="3100").debit, Decimal("3000.00"))
        trial = {row["code"]: row for row in trial_balance(self.cafe, to_date=today)}
        self.assertEqual(trial["6000"]["balance"], Decimal("0.00"))

    def test_reopen_blocked_when_later_period_is_closed(self):
        today = timezone.localdate()
        first = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره اول",
            start_date=today - timedelta(days=10), end_date=today - timedelta(days=5),
        )
        second = create_fiscal_period(
            cafe=self.cafe, user=self.user, name="دوره دوم",
            start_date=today - timedelta(days=4), end_date=today,
        )
        close_fiscal_period(cafe=self.cafe, period_id=first.pk, user=self.user)
        close_fiscal_period(cafe=self.cafe, period_id=second.pk, user=self.user)
        with self.assertRaises(ValidationError):
            reopen_fiscal_period(cafe=self.cafe, period_id=first.pk, user=self.user, reason="تست")

    def test_correct_manual_entry_reverses_and_links_replacement(self):
        today = timezone.localdate()
        original = create_manual_entry(
            cafe=self.cafe, user=self.user, memo="سند اولیه", entry_date=today,
            lines=[
                {"account": "6000", "debit": Decimal("100.00")},
                {"account": "1000", "credit": Decimal("100.00")},
            ],
        )
        with self.assertRaises(ValidationError):
            correct_manual_entry(
                cafe=self.cafe, user=self.user, entry_id=original.pk, reason="تست",
                memo="نامتراز",
                lines=[
                    {"account": "6000", "debit": Decimal("150.00")},
                    {"account": "1000", "credit": Decimal("100.00")},
                ],
            )
        original.refresh_from_db()
        self.assertEqual(original.status, JournalEntry.Status.POSTED)
        self.assertFalse(JournalEntry.objects.filter(cafe=self.cafe, reversal_of=original).exists())
        corrected = correct_manual_entry(
            cafe=self.cafe, user=self.user, entry_id=original.pk, reason="مبلغ اشتباه",
            memo="سند اصلاحی",
            lines=[
                {"account": "6000", "debit": Decimal("150.00")},
                {"account": "1000", "credit": Decimal("150.00")},
            ],
        )
        original.refresh_from_db()
        self.assertEqual(original.status, JournalEntry.Status.REVERSED)
        self.assertEqual(corrected.replaces_id, original.pk)
        self.assertEqual(corrected.entry_date, original.entry_date)
        reversal = JournalEntry.objects.get(cafe=self.cafe, reversal_of=original)
        self.assertEqual(reversal.lines.get(account__code="6000").credit, Decimal("100.00"))
        trial = {row["code"]: row for row in trial_balance(self.cafe)}
        self.assertEqual(trial["6000"]["balance"], Decimal("150.00"))
        with self.assertRaises(ValidationError):
            correct_manual_entry(
                cafe=self.cafe, user=self.user, entry_id=original.pk, reason="تکراری",
                memo="دوباره",
                lines=[
                    {"account": "6000", "debit": Decimal("150.00")},
                    {"account": "1000", "credit": Decimal("150.00")},
                ],
            )
        expense = Expense.objects.create(
            cafe=self.cafe, title="هزینه", amount=Decimal("50.00"), created_by=self.user
        )
        expense_entry = JournalEntry.objects.get(
            cafe=self.cafe, source_type="expense", source_id=str(expense.pk)
        )
        with self.assertRaises(ValidationError):
            correct_manual_entry(
                cafe=self.cafe, user=self.user, entry_id=expense_entry.pk, reason="تست",
                memo="اصلاح هزینه",
                lines=[
                    {"account": "6000", "debit": Decimal("50.00")},
                    {"account": "1000", "credit": Decimal("50.00")},
                ],
            )

    def test_payable_aging_handles_supplier_with_debit_only_line(self):
        create_manual_entry(
            cafe=self.cafe, user=self.user, memo="بدهکار بدون بستانکار",
            lines=[
                {
                    "account": "2000", "debit": Decimal("50.00"),
                    "party_type": JournalLine.PartyType.SUPPLIER,
                    "party_id": 999, "party_label": "تأمین‌کننده پیش‌پرداخت",
                },
                {"account": "1000", "credit": Decimal("50.00")},
            ],
        )
        report = payable_aging(self.cafe)
        self.assertEqual(report["totals"]["outstanding"], Decimal("0.00"))


class SettlementConcurrencyTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="finance-race", password="StrongPass123!"
        )
        self.cafe = Cafe.objects.create(
            name="کافه تسویه هم‌زمان", slug="finance-race-cafe"
        )
        CafeEmployee.objects.create(
            cafe=self.cafe, user=self.user, role=CafeEmployee.Role.MANAGER
        )
        ensure_accounts(self.cafe)
        self.supplier = Supplier.objects.create(
            cafe=self.cafe, name="تأمین‌کننده هم‌زمان"
        )
        PurchaseReceipt.objects.create(
            cafe=self.cafe,
            supplier=self.supplier,
            receipt_number="PR-RACE-1",
            total_amount=Decimal("100000"),
            created_by=self.user,
        )

    def tearDown(self):
        connections.close_all()
        super().tearDown()

    def test_concurrent_same_idempotency_key_creates_one_settlement(self):
        started = threading.Event()
        finished = threading.Event()
        results = []
        errors = []
        kwargs = dict(
            cafe=self.cafe,
            user=self.user,
            direction=FinanceSettlement.Direction.PAYABLE,
            party_type=JournalLine.PartyType.SUPPLIER,
            party_id=self.supplier.pk,
            party_label=self.supplier.name,
            amount=Decimal("40000"),
            payment_method=FinanceSettlement.PaymentMethod.BANK,
            idempotency_key="settlement-race-key",
        )

        def racer():
            try:
                finished.wait(timeout=5)
                started.set()
                settlement = create_settlement(**kwargs)
                results.append(settlement.pk)
            except Exception as exc:  # pragma: no cover - asserted below
                errors.append(exc)
            finally:
                connections.close_all()

        thread = threading.Thread(target=racer)
        thread.start()
        try:
            with transaction.atomic():
                first = create_settlement(**kwargs)
                finished.set()
                started.wait(timeout=5)
                # Let the other request reach the idempotency/balance check
                # while this settlement is still uncommitted.
                time.sleep(0.5)
        finally:
            finished.set()
        thread.join(timeout=20)

        self.assertEqual(errors, [])
        self.assertEqual(results, [first.pk])
        self.assertEqual(
            FinanceSettlement.objects.filter(
                cafe=self.cafe, idempotency_key="settlement-race-key"
            ).count(),
            1,
        )
        self.assertEqual(
            JournalEntry.objects.filter(
                cafe=self.cafe, source_type="settlement"
            ).count(),
            1,
        )


class CafeFinanceApiTests(APITestCase):
    def setUp(self):
        User=get_user_model()
        self.manager=User.objects.create_user(username="finance-api-manager",password="StrongPass123!")
        self.cashier=User.objects.create_user(username="finance-api-cashier",password="StrongPass123!")
        self.accountant=User.objects.create_user(username="finance-api-accountant",password="StrongPass123!")
        self.cafe=Cafe.objects.create(name="کافه وب مالی",slug="finance-api-cafe")
        CafeEmployee.objects.create(cafe=self.cafe,user=self.manager,role=CafeEmployee.Role.MANAGER)
        CafeEmployee.objects.create(cafe=self.cafe,user=self.cashier,role=CafeEmployee.Role.CASHIER)
        CafeEmployee.objects.create(cafe=self.cafe,user=self.accountant,role=CafeEmployee.Role.ACCOUNTANT)
        self.accounts_url=reverse("cafe-finance-accounts",kwargs={"cafe_slug":self.cafe.slug})
        self.periods_url=reverse("cafe-finance-periods",kwargs={"cafe_slug":self.cafe.slug})

    def test_accounts_list_and_access_control(self):
        self.client.force_authenticate(self.manager)
        response=self.client.get(self.accounts_url)
        self.assertEqual(response.status_code,status.HTTP_200_OK)
        accounts=response.data["results"] if isinstance(response.data,dict) else response.data
        self.assertEqual(len(accounts),13)
        self.client.force_authenticate(self.cashier)
        self.assertEqual(self.client.get(self.accounts_url).status_code,status.HTTP_403_FORBIDDEN)

    def test_periods_and_reports_via_api(self):
        Expense.objects.create(cafe=self.cafe,title="اجاره",amount=Decimal("100000"),created_by=self.manager)
        self.client.force_authenticate(self.manager)
        today=timezone.localdate()
        created=self.client.post(
            self.periods_url,
            {"name":"دوره تست","start_date":today.isoformat(),"end_date":today.isoformat()},
            format="json",
        )
        self.assertEqual(created.status_code,status.HTTP_201_CREATED)
        period_id=created.data["id"]
        close_url=reverse("cafe-finance-period-close",kwargs={"cafe_slug":self.cafe.slug,"pk":period_id})
        closed=self.client.post(close_url)
        self.assertEqual(closed.status_code,status.HTTP_200_OK)
        self.assertEqual(closed.data["status"],"closed")
        self.assertEqual(closed.data["closed_by_name"],self.manager.get_username())
        income=self.client.get(reverse("cafe-finance-income-statement",kwargs={"cafe_slug":self.cafe.slug}))
        self.assertEqual(income.status_code,status.HTTP_200_OK)
        self.assertEqual(Decimal(str(income.data["operating_expenses"])),Decimal("100000.00"))
        sheet=self.client.get(reverse("cafe-finance-balance-sheet",kwargs={"cafe_slug":self.cafe.slug}))
        self.assertEqual(sheet.status_code,status.HTTP_200_OK)
        self.assertTrue(sheet.data["balanced"])
        ledger=self.client.get(
            reverse("cafe-finance-general-ledger",kwargs={"cafe_slug":self.cafe.slug}),
            {"account":"6000"},
        )
        self.assertEqual(ledger.status_code,status.HTTP_200_OK)
        self.assertEqual(Decimal(str(ledger.data["closing_balance"])),Decimal("0.00"))
        self.assertEqual(len(ledger.data["lines"]),2)
        missing=self.client.get(
            reverse("cafe-finance-general-ledger",kwargs={"cafe_slug":self.cafe.slug}),
            {"account":"9999"},
        )
        self.assertEqual(missing.status_code,status.HTTP_400_BAD_REQUEST)

    def test_custom_account_crud_permissions_and_delete_rules(self):
        self.client.force_authenticate(self.accountant)
        created = self.client.post(
            self.accounts_url,
            {"code": "7000", "name": "هزینه تبلیغات", "account_type": "expense"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertFalse(created.data["is_system"])
        account_id = created.data["id"]
        duplicate = self.client.post(
            self.accounts_url,
            {"code": "7000", "name": "تکراری", "account_type": "expense"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        detail_url = reverse(
            "cafe-finance-account-detail",
            kwargs={"cafe_slug": self.cafe.slug, "pk": account_id},
        )
        patched = self.client.patch(
            detail_url,
            {"name": "هزینه بازاریابی", "code": "7010", "account_type": "expense"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.assertEqual(patched.data["code"], "7010")
        system = LedgerAccount.objects.get(cafe=self.cafe, code="1000")
        system_url = reverse(
            "cafe-finance-account-detail",
            kwargs={"cafe_slug": self.cafe.slug, "pk": system.pk},
        )
        self.assertEqual(
            self.client.patch(system_url, {"name": "تغییر"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.delete(system_url).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        unused = self.client.post(
            self.accounts_url,
            {"code": "7020", "name": "موقت", "account_type": "expense"},
            format="json",
        )
        unused_url = reverse(
            "cafe-finance-account-detail",
            kwargs={"cafe_slug": self.cafe.slug, "pk": unused.data["id"]},
        )
        self.assertEqual(
            self.client.delete(unused_url).status_code, status.HTTP_204_NO_CONTENT
        )
        self.assertFalse(LedgerAccount.objects.filter(pk=unused.data["id"]).exists())
        entry = JournalEntry.objects.create(
            cafe=self.cafe, entry_number="JE-CUSTOM-1", source_type="manual",
            source_id="custom-1", memo="تست", created_by=self.manager,
        )
        JournalLine.objects.create(
            entry=entry, account=LedgerAccount.objects.get(pk=account_id),
            debit=Decimal("100.00"),
        )
        JournalLine.objects.create(
            entry=entry, account=LedgerAccount.objects.get(cafe=self.cafe, code="1000"),
            credit=Decimal("100.00"),
        )
        self.assertEqual(
            self.client.patch(detail_url, {"code": "7099"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.delete(detail_url).status_code, status.HTTP_204_NO_CONTENT
        )
        account = LedgerAccount.objects.get(pk=account_id)
        self.assertFalse(account.is_active)
        trial = self.client.get(
            reverse("cafe-finance-trial-balance", kwargs={"cafe_slug": self.cafe.slug})
        )
        self.assertEqual(trial.status_code, status.HTTP_200_OK)
        self.assertIn("7010", [row["code"] for row in trial.data])
        self.client.force_authenticate(self.cashier)
        self.assertEqual(
            self.client.get(self.accounts_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.accounts_url,
                {"code": "8000", "name": "بدون دسترسی", "account_type": "expense"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_accountant_can_write_accounts_and_manual_entries_but_not_periods_or_settlements(self):
        self.client.force_authenticate(self.accountant)
        entries_url = reverse(
            "cafe-finance-journal-entries", kwargs={"cafe_slug": self.cafe.slug}
        )
        entry = self.client.post(
            entries_url,
            {
                "memo": "manual entry",
                "lines": [
                    {"account": "6000", "debit": "100.00"},
                    {"account": "1000", "credit": "100.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(entry.status_code, status.HTTP_201_CREATED)
        correct = self.client.post(
            reverse(
                "cafe-finance-journal-entry-correct",
                kwargs={"cafe_slug": self.cafe.slug, "pk": entry.data["id"]},
            ),
            {
                "reason": "fix",
                "memo": "corrected",
                "lines": [
                    {"account": "6000", "debit": "100.00"},
                    {"account": "1000", "credit": "100.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(correct.status_code, status.HTTP_201_CREATED)

        today = timezone.localdate()
        create_period = self.client.post(
            self.periods_url,
            {
                "name": "accountant period",
                "start_date": today.isoformat(),
                "end_date": today.isoformat(),
            },
            format="json",
        )
        self.assertEqual(create_period.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.manager)
        period = self.client.post(
            self.periods_url,
            {
                "name": "manager period",
                "start_date": today.isoformat(),
                "end_date": today.isoformat(),
            },
            format="json",
        )
        self.assertEqual(period.status_code, status.HTTP_201_CREATED)
        close_url = reverse(
            "cafe-finance-period-close",
            kwargs={"cafe_slug": self.cafe.slug, "pk": period.data["id"]},
        )
        reopen_url = reverse(
            "cafe-finance-period-reopen",
            kwargs={"cafe_slug": self.cafe.slug, "pk": period.data["id"]},
        )
        self.client.force_authenticate(self.accountant)
        self.assertEqual(
            self.client.post(close_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(self.manager)
        self.assertEqual(
            self.client.post(close_url).status_code, status.HTTP_200_OK
        )
        self.client.force_authenticate(self.accountant)
        self.assertEqual(
            self.client.post(
                reopen_url, {"reason": "recheck"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        settlements_url = reverse(
            "cafe-finance-settlements", kwargs={"cafe_slug": self.cafe.slug}
        )
        settlement = self.client.post(
            settlements_url,
            {
                "supplier": "1",
                "amount": "10.00",
                "settled_at": today.isoformat(),
                "method": "cash",
            },
            format="json",
        )
        self.assertEqual(settlement.status_code, status.HTTP_403_FORBIDDEN)

    def test_manual_journal_entry_api_and_validation(self):
        self.client.force_authenticate(self.manager)
        url = reverse("cafe-finance-journal-entries", kwargs={"cafe_slug": self.cafe.slug})
        created = self.client.post(
            url,
            {
                "memo": "سند دستی تست",
                "entry_date": timezone.localdate().isoformat(),
                "lines": [
                    {"account": "6000", "debit": "120.00", "description": "هزینه"},
                    {"account": "1000", "credit": "120.00", "description": "نقد"},
                ],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["source_type"], "manual")
        self.assertEqual(len(created.data["lines"]), 2)
        unbalanced = self.client.post(
            url,
            {
                "memo": "نامتراز",
                "lines": [
                    {"account": "6000", "debit": "120.00"},
                    {"account": "1000", "credit": "100.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(unbalanced.status_code, status.HTTP_400_BAD_REQUEST)
        empty = self.client.post(url, {"memo": "خالی", "lines": []}, format="json")
        self.assertEqual(empty.status_code, status.HTTP_400_BAD_REQUEST)
        inactive = self.client.post(
            self.accounts_url,
            {"code": "7050", "name": "غیرفعال", "account_type": "expense", "is_active": False},
            format="json",
        )
        inactive_entry = self.client.post(
            url,
            {
                "memo": "با حساب غیرفعال",
                "lines": [
                    {"account": "7050", "debit": "10.00"},
                    {"account": "1000", "credit": "10.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(inactive_entry.status_code, status.HTTP_400_BAD_REQUEST)
        today = timezone.localdate()
        period = self.client.post(
            self.periods_url,
            {"name": "دوره قفل سند دستی", "start_date": today.isoformat(), "end_date": today.isoformat()},
            format="json",
        )
        self.client.post(
            reverse(
                "cafe-finance-period-close",
                kwargs={"cafe_slug": self.cafe.slug, "pk": period.data["id"]},
            )
        )
        closed_entry = self.client.post(
            url,
            {
                "memo": "در دوره بسته",
                "lines": [
                    {"account": "6000", "debit": "10.00"},
                    {"account": "1000", "credit": "10.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(closed_entry.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(self.cashier)
        self.assertEqual(
            self.client.post(
                url,
                {
                    "memo": "بدون دسترسی",
                    "lines": [
                        {"account": "6000", "debit": "10.00"},
                        {"account": "1000", "credit": "10.00"},
                    ],
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_period_reopen_and_manual_entry_correct_api(self):
        self.client.force_authenticate(self.manager)
        today = timezone.localdate()
        period = self.client.post(
            self.periods_url,
            {"name": "دوره بازگشایی وب", "start_date": today.isoformat(), "end_date": today.isoformat()},
            format="json",
        )
        close_url = reverse(
            "cafe-finance-period-close",
            kwargs={"cafe_slug": self.cafe.slug, "pk": period.data["id"]},
        )
        self.assertEqual(self.client.post(close_url).status_code, status.HTTP_200_OK)
        reopen_url = reverse(
            "cafe-finance-period-reopen",
            kwargs={"cafe_slug": self.cafe.slug, "pk": period.data["id"]},
        )
        self.assertEqual(self.client.post(reopen_url, {}, format="json").status_code, status.HTTP_400_BAD_REQUEST)
        reopened = self.client.post(reopen_url, {"reason": "اصلاح سند"}, format="json")
        self.assertEqual(reopened.status_code, status.HTTP_200_OK)
        self.assertEqual(reopened.data["status"], "open")
        self.assertEqual(reopened.data["reopened_by_name"], self.manager.get_username())
        self.assertEqual(reopened.data["reopen_reason"], "اصلاح سند")
        entries_url = reverse("cafe-finance-journal-entries", kwargs={"cafe_slug": self.cafe.slug})
        created = self.client.post(
            entries_url,
            {
                "memo": "سند دستی",
                "lines": [
                    {"account": "6000", "debit": "100.00"},
                    {"account": "1000", "credit": "100.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        correct_url = reverse(
            "cafe-finance-journal-entry-correct",
            kwargs={"cafe_slug": self.cafe.slug, "pk": created.data["id"]},
        )
        corrected = self.client.post(
            correct_url,
            {
                "reason": "مبلغ اشتباه",
                "memo": "سند اصلاحی",
                "lines": [
                    {"account": "6000", "debit": "200.00"},
                    {"account": "1000", "credit": "200.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(corrected.status_code, status.HTTP_201_CREATED)
        self.assertEqual(corrected.data["replaces"], created.data["id"])
        self.assertEqual(
            self.client.post(
                correct_url,
                {
                    "reason": "تکراری",
                    "memo": "سند اصلاحی",
                    "lines": [
                        {"account": "6000", "debit": "200.00"},
                        {"account": "1000", "credit": "200.00"},
                    ],
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.client.force_authenticate(self.cashier)
        self.assertEqual(
            self.client.post(reopen_url, {"reason": "بدون دسترسی"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                correct_url,
                {
                    "reason": "بدون دسترسی",
                    "memo": "سند",
                    "lines": [
                        {"account": "6000", "debit": "1.00"},
                        {"account": "1000", "credit": "1.00"},
                    ],
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_financial_report_exports_csv_and_xlsx(self):
        from openpyxl import load_workbook
        from io import BytesIO

        Expense.objects.create(cafe=self.cafe, title="اجاره", amount=Decimal("100000"), created_by=self.manager)
        self.client.force_authenticate(self.manager)
        today = timezone.localdate().isoformat()
        reports = [
            (reverse("cafe-finance-trial-balance", kwargs={"cafe_slug": self.cafe.slug}), {}),
            (reverse("cafe-finance-income-statement", kwargs={"cafe_slug": self.cafe.slug}), {}),
            (reverse("cafe-finance-balance-sheet", kwargs={"cafe_slug": self.cafe.slug}), {}),
            (reverse("cafe-finance-general-ledger", kwargs={"cafe_slug": self.cafe.slug}), {"account": "6000"}),
        ]
        for url, params in reports:
            csv_response = self.client.get(url, {**params, "export": "csv", "from": today, "to": today})
            self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
            self.assertTrue(csv_response["Content-Type"].startswith("text/csv"))
            self.assertIn("attachment;", csv_response["Content-Disposition"])
            xlsx_response = self.client.get(url, {**params, "export": "xlsx", "from": today, "to": today})
            self.assertEqual(xlsx_response.status_code, status.HTTP_200_OK)
            self.assertIn("spreadsheetml", xlsx_response["Content-Type"])
            self.assertIn(".xlsx", xlsx_response["Content-Disposition"])
            workbook = load_workbook(BytesIO(xlsx_response.content))
            sheet = workbook.active
            self.assertGreaterEqual(sheet.max_row, 2)
            self.assertIsNotNone(sheet.cell(row=2, column=1).value)
            self.assertEqual(self.client.get(url, {**params, "export": "xml"}).status_code, status.HTTP_400_BAD_REQUEST)
        bad_date = self.client.get(reports[0][0], {"from": "not-a-date"})
        self.assertEqual(bad_date.status_code, status.HTTP_400_BAD_REQUEST)
        reversed_range = self.client.get(reports[0][0], {"from": "2026-12-20", "to": "2026-12-01"})
        self.assertEqual(reversed_range.status_code, status.HTTP_400_BAD_REQUEST)
        aging_url = reverse("cafe-finance-aging", kwargs={"cafe_slug": self.cafe.slug})
        xlsx = self.client.get(aging_url, {"export": "xlsx"})
        self.assertEqual(xlsx.status_code, status.HTTP_200_OK)
        self.assertIn("spreadsheetml", xlsx["Content-Type"])

    def test_xlsx_cell_keeps_decimal_values_exact(self):
        from apps.finance.views import _xlsx_cell, _xlsx_response

        amount = Decimal("999999999999.99")
        self.assertEqual(_xlsx_cell(amount), amount)
        self.assertIsInstance(_xlsx_cell(amount), Decimal)
        response = _xlsx_response(
            filename="exact.xlsx",
            headers=["amount"],
            rows=[[amount]],
        )
        from io import BytesIO
        import zipfile

        content = response.content
        with zipfile.ZipFile(BytesIO(content)) as archive:
            sheet_xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertIn("<v>999999999999.99</v>", sheet_xml)

    def test_aging_report_api_and_csv(self):
        today = timezone.localdate()
        supplier = Supplier.objects.create(cafe=self.cafe, name="تأمین‌کننده گزارش")
        PurchaseReceipt.objects.create(
            cafe=self.cafe, supplier=supplier, receipt_number="PR-API-AGE-1",
            purchased_at=today - timedelta(days=40),
            due_date=today - timedelta(days=10),
            total_amount=Decimal("500.00"), created_by=self.manager,
        )
        self.client.force_authenticate(self.manager)
        url = reverse("cafe-finance-aging", kwargs={"cafe_slug": self.cafe.slug})
        response = self.client.get(url, {"as_of": today.isoformat()})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(response.data["totals"]["outstanding"])), Decimal("500.00"))
        self.assertEqual(Decimal(str(response.data["totals"]["days_1_30"])), Decimal("500.00"))
        self.assertEqual(response.data["suppliers"][0]["party_label"], supplier.name)
        csv_response = self.client.get(
            url, {"as_of": today.isoformat(), "export": "csv"}
        )
        self.assertEqual(csv_response.status_code, status.HTTP_200_OK)
        self.assertTrue(csv_response["Content-Type"].startswith("text/csv"))
        content = csv_response.content.decode("utf-8-sig")
        self.assertIn("تأمین‌کننده", content.splitlines()[0])
        self.assertIn("جمع", content)
        self.assertEqual(
            self.client.get(url, {"as_of": "bad"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(url, {"export": "xml"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.client.force_authenticate(self.cashier)
        self.assertEqual(
            self.client.get(url).status_code, status.HTTP_403_FORBIDDEN
        )
