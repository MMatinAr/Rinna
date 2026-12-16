from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.cafes.models import Cafe, CafeInvoice, CafeEmployee, Expense, PurchaseReceipt, Supplier
from .models import JournalEntry, JournalLine
from .services import ensure_accounts, post_expense, post_purchase_receipt, reverse_source_entry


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
        self.assertEqual(entry.lines.aggregate(d=__import__("django.db.models").db.models.Sum("debit"))["d"],Decimal("100000.00"))
        self.assertEqual(entry.lines.aggregate(c=__import__("django.db.models").db.models.Sum("credit"))["c"],Decimal("100000.00"))

    def test_purchase_receipt_posts_payable_and_reversal(self):
        supplier=Supplier.objects.create(cafe=self.cafe,name="تأمین‌کننده تست")
        receipt=PurchaseReceipt.objects.create(cafe=self.cafe,supplier=supplier,receipt_number="PR-FIN-1",total_amount=Decimal("250000"),created_by=self.user)
        entry=JournalEntry.objects.get(cafe=self.cafe,source_type="purchase_receipt",source_id=str(receipt.pk))
        self.assertEqual(entry.lines.count(),2)
        reversal=reverse_source_entry(cafe=self.cafe,source_type="purchase_receipt",source_id=receipt.pk,user=self.user,reason="تست")
        entry.refresh_from_db()
        self.assertEqual(entry.status,JournalEntry.Status.REVERSED)
        self.assertEqual(reversal.reversal_of_id,entry.pk)

    def test_system_accounts_are_created_once(self):
        ensure_accounts(self.cafe)
        self.assertEqual(JournalEntry.objects.filter(cafe=self.cafe).count(),0)
        self.assertEqual(self.cafe.ledger_accounts.count(),11)
