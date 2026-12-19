import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ("cafes", "0012_ingredient_catalog_item"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="LedgerAccount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=20)),
                ("name", models.CharField(max_length=120)),
                ("account_type", models.CharField(choices=[("asset", "دارایی"), ("liability", "بدهی"), ("equity", "حقوق مالکانه"), ("revenue", "درآمد"), ("expense", "هزینه")], max_length=20)),
                ("is_system", models.BooleanField(default=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("cafe", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="ledger_accounts", to="cafes.cafe")),
            ],
            options={"ordering": ["code"]},
        ),
        migrations.CreateModel(
            name="JournalEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("entry_number", models.CharField(max_length=40)),
                ("source_type", models.CharField(max_length=32)),
                ("source_id", models.CharField(max_length=80)),
                ("memo", models.CharField(max_length=240)),
                ("entry_date", models.DateField(default=django.utils.timezone.localdate)),
                ("status", models.CharField(choices=[("posted", "ثبت قطعی"), ("reversed", "معکوس‌شده")], default="posted", max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("cafe", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="journal_entries", to="cafes.cafe")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("reversal_of", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="reversal", to="finance.journalentry")),
            ],
            options={"ordering": ["-entry_date", "-id"]},
        ),
        migrations.CreateModel(
            name="JournalLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("description", models.CharField(blank=True, max_length=240)),
                ("debit", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=16)),
                ("credit", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=16)),
                ("party_type", models.CharField(blank=True, choices=[("supplier", "تأمین‌کننده"), ("customer", "مشتری"), ("distributor", "شرکت پخش"), ("other", "سایر")], max_length=20)),
                ("party_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("party_label", models.CharField(blank=True, max_length=180)),
                ("account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="journal_lines", to="finance.ledgeraccount")),
                ("entry", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="lines", to="finance.journalentry")),
            ],
            options={"ordering": ["id"]},
        ),
        migrations.CreateModel(
            name="FinanceSettlement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("direction", models.CharField(choices=[("payable", "پرداخت به تأمین‌کننده"), ("receivable", "دریافت از مشتری")], max_length=20)),
                ("party_type", models.CharField(choices=[("supplier", "تأمین‌کننده"), ("customer", "مشتری"), ("distributor", "شرکت پخش"), ("other", "سایر")], max_length=20)),
                ("party_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("party_label", models.CharField(max_length=180)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=16)),
                ("payment_method", models.CharField(choices=[("cash", "نقدی"), ("bank", "انتقال بانکی"), ("card", "کارت‌خوان"), ("other", "سایر")], default="bank", max_length=20)),
                ("reference", models.CharField(blank=True, max_length=100)),
                ("note", models.TextField(blank=True)),
                ("idempotency_key", models.CharField(blank=True, max_length=100)),
                ("settled_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("cafe", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="finance_settlements", to="cafes.cafe")),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("journal_entry", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="settlement", to="finance.journalentry")),
            ],
            options={"ordering": ["-settled_at", "-id"]},
        ),
        migrations.AddConstraint(model_name="ledgeraccount", constraint=models.UniqueConstraint(fields=("cafe", "code"), name="uq_ledger_account_code")),
        migrations.AddConstraint(model_name="journalentry", constraint=models.UniqueConstraint(fields=("cafe", "entry_number"), name="uq_journal_entry_number")),
        migrations.AddConstraint(model_name="journalentry", constraint=models.UniqueConstraint(condition=~models.Q(source_type="manual"), fields=("cafe", "source_type", "source_id"), name="uq_journal_source")),
        migrations.AddConstraint(model_name="journalline", constraint=models.CheckConstraint(condition=models.Q(debit__gte=0) & models.Q(credit__gte=0), name="chk_journal_line_nonnegative")),
        migrations.AddConstraint(model_name="journalline", constraint=models.CheckConstraint(condition=(models.Q(debit__gt=0, credit=0) | models.Q(credit__gt=0, debit=0)), name="chk_journal_line_one_side")),
        migrations.AddConstraint(model_name="financesettlement", constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name="chk_settlement_amount_positive")),
        migrations.AddConstraint(model_name="financesettlement", constraint=models.UniqueConstraint(condition=~models.Q(idempotency_key=""), fields=("cafe", "idempotency_key"), name="uq_settlement_idempotency")),
    ]
