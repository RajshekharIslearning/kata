"""FastAPI application factory, middleware, and base routes."""

from collections.abc import Awaitable, Callable
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.bookings.router import router as bookings_router
from app.core.config import Settings
from app.core.errors import register_exception_handlers
from app.events.router import router as events_router
from app.health.router import router as health_router


def _parse_cors_origins(raw_origins: str) -> list[str]:
    """Parse comma-separated CORS origins, excluding wildcards."""
    return [
        origin.strip()
        for origin in raw_origins.split(",")
        if origin.strip() and origin.strip() != "*"
    ]


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI()
    settings = Settings()

    @application.middleware("http")
    async def attach_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_parse_cors_origins(settings.CORS_ALLOWED_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_exception_handlers(application)
    application.include_router(auth_router)
    application.include_router(bookings_router)
    application.include_router(events_router)
    application.include_router(health_router)

    return application


app = create_app()
