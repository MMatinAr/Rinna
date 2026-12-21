import logging

from .models import SmsMessage

logger = logging.getLogger("rinna.sms")


def queue_sms(*, phone, body, purpose, metadata=None):
    """Store an outbox message; the provider adapter is plugged in here later."""
    message = SmsMessage.objects.create(
        phone=phone,
        body=body,
        purpose=purpose,
        metadata=metadata or {},
    )
    logger.info(
        "SMS queued: id=%s phone=%s purpose=%s", message.pk, phone, purpose
    )
    return message
