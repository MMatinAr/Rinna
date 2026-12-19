from decimal import Decimal
from rest_framework import serializers
from .models import FinanceSettlement, FiscalPeriod, JournalEntry, JournalLine, LedgerAccount


class LedgerAccountSerializer(serializers.ModelSerializer):
    is_system = serializers.BooleanField(read_only=True)

    def validate_code(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("کد سرفصل الزامی است.")
        if len(value) > 20:
            raise serializers.ValidationError("کد سرفصل حداکثر ۲۰ کاراکتر است.")
        cafe = self.context.get("cafe")
        if cafe is not None:
            qs = LedgerAccount.objects.filter(cafe=cafe, code=value)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("این کد سرفصل قبلاً ثبت شده است.")
        return value

    def validate_name(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("نام سرفصل الزامی است.")
        if len(value) > 120:
            raise serializers.ValidationError("نام سرفصل حداکثر ۱۲۰ کاراکتر است.")
        return value
    class Meta:
        model = LedgerAccount
        fields = ["id", "code", "name", "account_type", "is_system", "is_active"]


class FiscalPeriodSerializer(serializers.ModelSerializer):
    closed_by_name = serializers.SerializerMethodField()
    reopened_by_name = serializers.SerializerMethodField()

    class Meta:
        model = FiscalPeriod
        fields = [
            "id", "name", "start_date", "end_date", "status",
            "closed_at", "closed_by", "closed_by_name",
            "reopened_at", "reopened_by", "reopened_by_name", "reopen_reason",
            "created_at",
        ]
        read_only_fields = [
            "id", "status", "closed_at", "closed_by", "reopened_at",
            "reopened_by", "reopen_reason", "created_at",
        ]

    def get_closed_by_name(self, obj):
        return obj.closed_by.get_username() if obj.closed_by_id else None

    def get_reopened_by_name(self, obj):
        return obj.reopened_by.get_username() if obj.reopened_by_id else None


class FiscalPeriodCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class FiscalPeriodReopenSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500)


class JournalLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = JournalLine
        fields = ["id", "account_code", "account_name", "description", "debit", "credit", "party_type", "party_id", "party_label"]


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True, read_only=True)

    class Meta:
        model = JournalEntry
        fields = ["id", "entry_number", "source_type", "source_id", "memo", "entry_date", "status", "reversal_of", "replaces", "lines", "created_at"]


class FinanceSettlementSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinanceSettlement
        fields = ["id", "direction", "party_type", "party_id", "party_label", "amount", "payment_method", "reference", "note", "settled_at", "journal_entry"]
        read_only_fields = ["id", "journal_entry"]


class ManualJournalLineSerializer(serializers.Serializer):
    account = serializers.CharField(max_length=20)
    description = serializers.CharField(max_length=240, required=False, allow_blank=True, default="")
    debit = serializers.DecimalField(max_digits=16, decimal_places=2, required=False, default=Decimal("0"))
    credit = serializers.DecimalField(max_digits=16, decimal_places=2, required=False, default=Decimal("0"))
    party_type = serializers.ChoiceField(choices=JournalLine.PartyType.choices, required=False, allow_blank=True, default="")
    party_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    party_label = serializers.CharField(max_length=180, required=False, allow_blank=True, default="")


class ManualJournalEntryCreateSerializer(serializers.Serializer):
    memo = serializers.CharField(max_length=240)
    entry_date = serializers.DateField(required=False)
    lines = ManualJournalLineSerializer(many=True, allow_empty=False)


class ManualJournalEntryCorrectSerializer(ManualJournalEntryCreateSerializer):
    reason = serializers.CharField(max_length=500)


class FinanceSettlementCreateSerializer(serializers.Serializer):
    direction = serializers.ChoiceField(choices=FinanceSettlement.Direction.choices)
    party_type = serializers.ChoiceField(choices=JournalLine.PartyType.choices)
    party_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    party_label = serializers.CharField(max_length=180)
    amount = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal("0.01"))
    payment_method = serializers.ChoiceField(choices=FinanceSettlement.PaymentMethod.choices)
    reference = serializers.CharField(max_length=100, required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)
