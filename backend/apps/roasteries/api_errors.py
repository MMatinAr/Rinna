from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError


def run_service(service, **kwargs):
    """Run a service and turn its Django validation errors into DRF 400 responses."""
    try:
        return service(**kwargs)
    except DjangoValidationError as error:
        details = error.message_dict if hasattr(error, "error_dict") else error.messages
        raise ValidationError(details) from error
