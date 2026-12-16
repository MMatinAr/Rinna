from rest_framework import serializers
from .models import FinanceSettlement, JournalEntry, JournalLine, LedgerAccount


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
        fields = ["id", "entry_number", "source_type", "source_id", "memo", "entry_date", "status", "reversal_of", "lines", "created_at"]


class FinanceSettlementSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinanceSettlement
        fields = ["id", "direction", "party_type", "party_id", "party_label", "amount", "payment_method", "reference", "note", "settled_at", "journal_entry"]
        read_only_fields = ["id", "journal_entry"]


class FinanceSettlementCreateSerializer(serializers.Serializer):
    direction = serializers.ChoiceField(choices=FinanceSettlement.Direction.choices)
    party_type = serializers.ChoiceField(choices=JournalLine.PartyType.choices)
    party_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    party_label = serializers.CharField(max_length=180)
    amount = serializers.DecimalField(max_digits=16, decimal_places=2, min_value=0.01)
    payment_method = serializers.ChoiceField(choices=FinanceSettlement.PaymentMethod.choices)
    reference = serializers.CharField(max_length=100, required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)
