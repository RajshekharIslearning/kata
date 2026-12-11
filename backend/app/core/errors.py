"""Standard error envelope formatting and FastAPI exception handlers."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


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
        details.append({"field": field, "message": str(err.get("msg", "Invalid value"))})
    return details


def register_exception_handlers(app: FastAPI) -> None:
    """Register standard JSON error-envelope handlers on the FastAPI app."""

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
            content=build_error_payload(code=code, message=message, request_id=request_id),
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
        request_id = _get_request_id(request)
        return JSONResponse(
            status_code=500,
            content=build_error_payload(
                code="INTERNAL_ERROR",
                message="An unexpected error occurred.",
                request_id=request_id,
            ),
        )
