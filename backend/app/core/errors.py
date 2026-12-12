"""Domain errors, standard envelope formatting, and FastAPI exception handlers."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ErrorDetailSchema(BaseModel):
    """OpenAPI schema for a single field validation error detail."""

    field: str
    message: str


class ErrorBodySchema(BaseModel):
    """OpenAPI schema for the inner error object."""

    code: str
    message: str
    details: list[ErrorDetailSchema]
    request_id: str


class ErrorEnvelopeSchema(BaseModel):
    """OpenAPI schema for the standardized SRS §16.1 error envelope."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "Request validation failed.",
                        "details": [
                            {
                                "field": "tickets",
                                "message": "Input should be greater than or equal to 1",
                            }
                        ],
                        "request_id": "8f1c2e3a4b5d6e7f8a9b0c1d2e3f4a5b",
                    }
                }
            ]
        }
    )

    error: ErrorBodySchema


def error_response_spec(
    description: str,
    *,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Build a FastAPI route-level OpenAPI error response specification."""
    return {
        "model": ErrorEnvelopeSchema,
        "description": description,
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": code,
                        "message": message,
                        "details": details or [],
                        "request_id": "8f1c2e3a4b5d6e7f8a9b0c1d2e3f4a5b",
                    }
                }
            }
        },
    }


class DomainError(Exception):
    """Base exception for application domain errors mapped to HTTP responses."""

    def __init__(
        self,
        code: str,
        message: str,
        http_status: int,
        headers: dict[str, str] | None = None,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.headers = headers
        self.details = details


class EventCodeExists(DomainError):
    """Raised when creating or updating an event with a duplicate event_code."""

    def __init__(self, event_code: str) -> None:
        super().__init__(
            code="EVENT_CODE_EXISTS",
            message=f"Event code '{event_code}' already exists.",
            http_status=409,
        )


class EventNotFound(DomainError):
    """Raised when a target event does not exist."""

    def __init__(self, message: str = "Event not found.") -> None:
        super().__init__(
            code="EVENT_NOT_FOUND",
            message=message,
            http_status=404,
        )


class EventAlreadyStarted(DomainError):
    """Raised when mutating or booking an event that has already started."""

    def __init__(self, message: str = "Event has already started.") -> None:
        super().__init__(
            code="EVENT_ALREADY_STARTED",
            message=message,
            http_status=409,
        )


class EventHasBookings(DomainError):
    """Raised when deleting an event that is referenced by existing bookings."""

    def __init__(
        self, message: str = "Cannot delete an event that has existing bookings."
    ) -> None:
        super().__init__(
            code="EVENT_HAS_BOOKINGS",
            message=message,
            http_status=409,
        )


class CapacityLimitExceeded(DomainError):
    """Raised when adding seats would push event capacity past 1,000,000."""

    def __init__(
        self,
        message: str = (
            "Adding these seats would exceed the maximum capacity of 1,000,000."
        ),
    ) -> None:
        super().__init__(
            code="CAPACITY_LIMIT_EXCEEDED",
            message=message,
            http_status=409,
        )


class InsufficientSeats(DomainError):
    """Raised when requested tickets exceed the event's available seats."""

    def __init__(
        self, message: str = "Not enough seats available for this event."
    ) -> None:
        super().__init__(
            code="INSUFFICIENT_SEATS",
            message=message,
            http_status=409,
        )


class BookingNotFound(DomainError):
    """Raised when a booking does not exist or is not owned by the caller."""

    def __init__(self, message: str = "Booking not found.") -> None:
        super().__init__(
            code="BOOKING_NOT_FOUND",
            message=message,
            http_status=404,
        )


class BookingAlreadyCancelled(DomainError):
    """Raised when attempting to cancel an already-cancelled booking."""

    def __init__(self, message: str = "Booking has already been cancelled.") -> None:
        super().__init__(
            code="BOOKING_ALREADY_CANCELLED",
            message=message,
            http_status=409,
        )


class CancellationWindowClosed(DomainError):
    """Raised when attempting to cancel a booking after the event has started."""

    def __init__(
        self,
        message: str = (
            "Cancellation window has closed because the event has started."
        ),
    ) -> None:
        super().__init__(
            code="CANCELLATION_WINDOW_CLOSED",
            message=message,
            http_status=409,
        )


class ValidationDomainError(DomainError):
    """Raised when business/time validation fails after schema parsing."""

    def __init__(
        self,
        details: list[dict[str, str]],
        message: str = "Request validation failed.",
    ) -> None:
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            http_status=422,
            details=details,
        )


class EmailAlreadyRegistered(DomainError):
    """Raised when registering an email that already exists."""

    def __init__(self, message: str = "Email is already registered.") -> None:
        super().__init__(
            code="EMAIL_ALREADY_REGISTERED",
            message=message,
            http_status=409,
        )


class InvalidCredentials(DomainError):
    """Raised when login fails due to unknown email or wrong password."""

    def __init__(self, message: str = "Invalid email or password.") -> None:
        super().__init__(
            code="INVALID_CREDENTIALS",
            message=message,
            http_status=401,
        )


class Unauthenticated(DomainError):
    """Raised when authentication is missing, malformed, invalid, or expired."""

    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(
            code="UNAUTHENTICATED",
            message=message,
            http_status=401,
            headers={"WWW-Authenticate": "Bearer"},
        )


class Forbidden(DomainError):
    """Raised when an authenticated user lacks the required role."""

    def __init__(
        self, message: str = "You do not have permission to perform this action."
    ) -> None:
        super().__init__(
            code="FORBIDDEN",
            message=message,
            http_status=403,
        )


class ServiceUnavailable(DomainError):
    """Raised when a required backing service (e.g. database) is unreachable."""

    def __init__(self, message: str = "Service temporarily unavailable.") -> None:
        super().__init__(
            code="SERVICE_UNAVAILABLE",
            message=message,
            http_status=503,
        )


def build_error_payload(
    code: str,
    message: str,
    request_id: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Build the standard SRS §16.1 error response envelope."""
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details if details is not None else [],
            "request_id": request_id,
        }
    }


def _get_request_id(request: Request) -> str:
    """Read the request ID attached by middleware, or empty string if absent."""
    return str(getattr(request.state, "request_id", ""))


def _format_validation_details(exc: RequestValidationError) -> list[dict[str, str]]:
    """Convert Pydantic/FastAPI validation errors into [{field, message}] entries."""
    details: list[dict[str, str]] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        # Strip FastAPI's leading source segment (body/query/path/header/cookie).
        if loc and loc[0] in {"body", "query", "path", "header", "cookie"}:
            loc = loc[1:]
        field = ".".join(str(part) for part in loc) if loc else "request"
        message = str(err.get("msg", "Invalid value"))
        if err.get("type") == "extra_forbidden" and field == "seats_available":
            message = (
                "seats_available is server-managed and cannot be supplied; "
                "use capacity on create."
            )
        details.append({"field": field, "message": message})
    return details


def register_exception_handlers(app: FastAPI) -> None:
    """Register standard JSON error-envelope handlers on the FastAPI app."""

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        request_id = _get_request_id(request)
        return JSONResponse(
            status_code=exc.http_status,
            content=build_error_payload(
                code=exc.code,
                message=exc.message,
                request_id=request_id,
                details=exc.details,
            ),
            headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        if exc.status_code == 404:
            code, message = "NOT_FOUND", "Resource not found."
        elif exc.status_code == 405:
            code, message = "METHOD_NOT_ALLOWED", "Method not allowed."
        else:
            code, message = "INTERNAL_ERROR", "An unexpected error occurred."
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code=code, message=message, request_id=request_id
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        details = _format_validation_details(exc)
        return JSONResponse(
            status_code=422,
            content=build_error_payload(
                code="VALIDATION_ERROR",
                message="Request validation failed.",
                request_id=request_id,
                details=details,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = (
            _get_request_id(request) or request.headers.get("X-Request-ID") or ""
        )
        logger.exception("Unhandled error request_id=%s", request_id)
        return JSONResponse(
            status_code=500,
            content=build_error_payload(
                code="INTERNAL_ERROR",
                message="An unexpected error occurred.",
                request_id=request_id,
            ),
            headers={"X-Request-ID": request_id} if request_id else None,
        )
