"""Format d'erreur uniforme de l'API : {"code", "message", "details"}."""

from rest_framework import exceptions
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        code = "validation_error"
        message = str(exceptions.ValidationError.default_detail)
        details = response.data
    elif isinstance(exc, exceptions.APIException):
        detail = exc.detail
        code = getattr(detail, "code", None) or exc.default_code
        message = str(detail) if not isinstance(detail, dict | list) else str(exc.default_detail)
        details = detail if isinstance(detail, dict | list) else None
    else:
        code, message, details = "error", str(exc), None

    response.data = {"code": code, "message": message, "details": details}
    return response
