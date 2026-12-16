from django.contrib import admin
from .models import FinanceSettlement, JournalEntry, JournalLine, LedgerAccount

admin.site.register(LedgerAccount)
admin.site.register(JournalEntry)
admin.site.register(JournalLine)
admin.site.register(FinanceSettlement)
