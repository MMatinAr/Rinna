from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.test import TestCase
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
)
from .models import FinanceSettlement, FiscalPeriod, JournalEntry, JournalLine
from .services import (
    balance_sheet,
    close_fiscal_period,
    create_fiscal_period,
    create_settlement,
    ensure_accounts,
    general_ledger,
    income_statement,
    post_expense,
    post_purchase_receipt,
    reverse_source_entry,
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
        self.assertEqual(self.cafe.ledger_accounts.count(),12)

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


class CafeFinanceApiTests(APITestCase):
    def setUp(self):
        User=get_user_model()
        self.manager=User.objects.create_user(username="finance-api-manager",password="StrongPass123!")
        self.cashier=User.objects.create_user(username="finance-api-cashier",password="StrongPass123!")
        self.cafe=Cafe.objects.create(name="کافه وب مالی",slug="finance-api-cafe")
        CafeEmployee.objects.create(cafe=self.cafe,user=self.manager,role=CafeEmployee.Role.MANAGER)
        CafeEmployee.objects.create(cafe=self.cafe,user=self.cashier,role=CafeEmployee.Role.CASHIER)
        self.accounts_url=reverse("cafe-finance-accounts",kwargs={"cafe_slug":self.cafe.slug})
        self.periods_url=reverse("cafe-finance-periods",kwargs={"cafe_slug":self.cafe.slug})

    def test_accounts_list_and_access_control(self):
        self.client.force_authenticate(self.manager)
        response=self.client.get(self.accounts_url)
        self.assertEqual(response.status_code,status.HTTP_200_OK)
        accounts=response.data["results"] if isinstance(response.data,dict) else response.data
        self.assertEqual(len(accounts),12)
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
        self.assertEqual(Decimal(str(ledger.data["closing_balance"])),Decimal("100000.00"))
        missing=self.client.get(
            reverse("cafe-finance-general-ledger",kwargs={"cafe_slug":self.cafe.slug}),
            {"account":"9999"},
        )
        self.assertEqual(missing.status_code,status.HTTP_400_BAD_REQUEST)
