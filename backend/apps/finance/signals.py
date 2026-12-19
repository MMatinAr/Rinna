from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from apps.cafes.models import CafeInvoice, CafeInvoiceRefund, Expense, PurchaseReceipt
from .services import post_expense, post_invoice_payment, post_invoice_refund, post_purchase_receipt, reverse_source_entry


@receiver(pre_save, sender=CafeInvoice)
def capture_invoice_status(sender, instance, **kwargs):
    if instance.pk:
        instance._finance_previous_status = sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
    else:
        instance._finance_previous_status = None


@receiver(post_save, sender=CafeInvoice)
def post_paid_invoice(sender, instance, created, **kwargs):
    previous = getattr(instance, "_finance_previous_status", None)
    if instance.status == CafeInvoice.Status.PAID and previous != CafeInvoice.Status.PAID:
        post_invoice_payment(instance)
    elif previous == CafeInvoice.Status.PAID and instance.status == CafeInvoice.Status.CANCELLED:
        reverse_source_entry(cafe=instance.cafe, source_type="invoice", source_id=instance.pk, user=instance.cancelled_by, reason=instance.cancel_reason or "ابطال فاکتور")


@receiver(pre_save, sender=Expense)
def capture_expense_status(sender, instance, **kwargs):
    instance._finance_previous_status = sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first() if instance.pk else None


@receiver(post_save, sender=Expense)
def post_active_expense(sender, instance, created, **kwargs):
    previous = getattr(instance, "_finance_previous_status", None)
    if created and instance.status == Expense.Status.ACTIVE:
        post_expense(instance)
    elif previous == Expense.Status.ACTIVE and instance.status == Expense.Status.VOIDED:
        reverse_source_entry(cafe=instance.cafe, source_type="expense", source_id=instance.pk, user=instance.voided_by, reason="ابطال هزینه")


@receiver(pre_save, sender=PurchaseReceipt)
def capture_receipt_status(sender, instance, **kwargs):
    instance._finance_previous_status = sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first() if instance.pk else None


@receiver(post_save, sender=PurchaseReceipt)
def post_active_purchase(sender, instance, created, **kwargs):
    previous = getattr(instance, "_finance_previous_status", None)
    if instance.status == PurchaseReceipt.Status.ACTIVE and instance.total_amount > 0:
        post_purchase_receipt(instance)
    elif previous == PurchaseReceipt.Status.ACTIVE and instance.status == PurchaseReceipt.Status.VOIDED:
        reverse_source_entry(cafe=instance.cafe, source_type="purchase_receipt", source_id=instance.pk, user=instance.voided_by, reason=instance.void_reason or "ابطال رسید خرید")


@receiver(post_save, sender=CafeInvoiceRefund)
def post_invoice_refund_entry(sender, instance, created, **kwargs):
    if created:
        post_invoice_refund(instance)
