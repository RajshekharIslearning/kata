"""FastAPI application factory, middleware, and base routes."""

from collections.abc import Awaitable, Callable
import uuid

from fastapi import FastAPI, Request, Response

from app.core.errors import register_exception_handlers


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI()

    @application.middleware("http")
    async def attach_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(application)

    @application.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
