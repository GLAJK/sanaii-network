"""Centralized error types and DRF exception handler producing consistent error envelopes."""
import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class DomainError(Exception):
    """Base business-rule exception mapped cleanly to the standard API error envelope."""

    def __init__(
        self,
        message: str,
        code: str = "domain_error",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class InvalidStateTransitionError(DomainError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(
            message=message,
            code="invalid_state_transition",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class ConflictError(DomainError):
    def __init__(self, message: str, code: str = "conflict", details: dict | None = None):
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class ExternalServiceError(DomainError):
    def __init__(self, message: str, code: str = "ai_service_unavailable", details: dict | None = None):
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


def _error_response(code: str, message: str, details: dict | list | None, http_status: int) -> Response:
    if isinstance(details, list):
        normalized_details = {"errors": details}
    elif isinstance(details, dict):
        normalized_details = details
    elif details is None:
        normalized_details = {}
    else:
        normalized_details = {"detail": str(details)}
    return Response(
        {"error": {"code": code, "message": message, "details": normalized_details}},
        status=http_status,
    )


def custom_exception_handler(exc, context):
    """Map domain, Django, and DRF exceptions into `{"error": {"code", "message", "details"}}`."""
    if isinstance(exc, DomainError):
        return _error_response(exc.code, exc.message, exc.details, exc.status_code)

    if isinstance(exc, Http404):
        return _error_response("not_found", "Resource not found.", {}, status.HTTP_404_NOT_FOUND)

    if isinstance(exc, DjangoPermissionDenied):
        return _error_response(
            "permission_denied",
            str(exc) or "You do not have permission to perform this action.",
            {},
            status.HTTP_403_FORBIDDEN,
        )

    if isinstance(exc, DjangoValidationError):
        details = exc.message_dict if hasattr(exc, "message_dict") else {"errors": exc.messages}
        return _error_response("validation_error", "Validation failed.", details, status.HTTP_400_BAD_REQUEST)

    response = exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled API exception: %s", type(exc).__name__)
        return _error_response(
            "internal_server_error",
            "An unexpected internal error occurred.",
            {},
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = "api_error"
    message = "Request failed."
    details = {}

    if isinstance(exc, APIException):
        code = getattr(exc, "default_code", "api_error")
        if hasattr(exc, "get_codes"):
            raw_code = exc.get_codes()
            if isinstance(raw_code, str):
                code = raw_code

    data = response.data
    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            message = str(data["detail"])
        else:
            message = "Validation failed." if response.status_code == 400 else str(data.get("detail", "Request failed."))
            details = {k: v for k, v in data.items() if k != "detail"}
    elif isinstance(data, list):
        message = str(data[0]) if data else "Request failed."
        details = {"errors": data}

    return _error_response(code, message, details, response.status_code)
