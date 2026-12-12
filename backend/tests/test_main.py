"""Integration tests for GET /api/health with PostgreSQL connectivity check."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.main import create_app


class _FailingSession:
    """Test double simulating an unreachable database during SELECT 1."""

    def execute(self, *_args: object, **_kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("database unreachable"))


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Build a TestClient wired to the real PostgreSQL test session."""
    application = create_app()
    application.dependency_overrides[get_session] = lambda: db_session
    with TestClient(application) as test_client:
        yield test_client


def test_health_check_returns_200_when_db_is_reachable(client: TestClient) -> None:
    """Verify GET /api/health returns 200 {'status': 'ok'} when SELECT 1 succeeds.

    Covers: NFR-OBS-02, TC-SEC-008, SRS §16.4 (Health).
    """
    response = client.get("/api/health", headers={"X-Request-ID": "health-ok-1"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers.get("X-Request-ID") == "health-ok-1"


def test_health_check_returns_503_when_db_is_unreachable() -> None:
    """Verify GET /api/health returns 503 SERVICE_UNAVAILABLE envelope on DB failure.

    Covers: NFR-OBS-02, TC-SEC-008, SRS §16.4 (Health), §18.1.
    """
    application = create_app()
    application.dependency_overrides[get_session] = lambda: _FailingSession()

    with TestClient(application) as test_client:
        response = test_client.get(
            "/api/health", headers={"X-Request-ID": "health-down-1"}
        )

    assert response.status_code == 503
    assert response.headers.get("X-Request-ID") == "health-down-1"
    body = response.json()
    assert set(body.keys()) == {"error"}
    error = body["error"]
    assert error["code"] == "SERVICE_UNAVAILABLE"
    assert isinstance(error["message"], str) and error["message"]
    assert error["details"] == []
    assert error["request_id"] == "health-down-1"
