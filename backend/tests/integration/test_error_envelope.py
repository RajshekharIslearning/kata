"""Integration tests for standard error envelopes and X-Request-ID handling."""

from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.main import app


class _SamplePayload(BaseModel):
    tickets: int


@app.post("/_test/validate")
def _validate_endpoint(payload: _SamplePayload) -> dict[str, int]:
    return {"tickets": payload.tickets}


client = TestClient(app)


def test_health_includes_request_id(db_session: Session) -> None:
    """Verify /api/health returns 200 and includes an X-Request-ID header.

    Covers: §16.1 Global conventions.
    """
    app.dependency_overrides[get_session] = lambda: db_session
    try:
        response = client.get("/api/health")
    finally:
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers.get("X-Request-ID")


def test_unknown_route_returns_not_found_envelope() -> None:
    """Verify unknown routes return the standard 404 NOT_FOUND error envelope.

    Covers: TC-SEC-005, §16.1 Global conventions, §18 Error handling.
    """
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert set(body.keys()) == {"error"}
    error = body["error"]
    assert error["code"] == "NOT_FOUND"
    assert isinstance(error["message"], str) and error["message"]
    assert error["details"] == []
    assert error["request_id"] == response.headers.get("X-Request-ID")
    assert error["request_id"]


def test_wrong_method_returns_method_not_allowed_envelope() -> None:
    """Verify wrong HTTP method returns the 405 METHOD_NOT_ALLOWED error envelope.

    Covers: TC-SEC-005, §16.1 Global conventions, §18 Error handling.
    """
    response = client.post("/api/health")

    assert response.status_code == 405
    body = response.json()
    assert set(body.keys()) == {"error"}
    error = body["error"]
    assert error["code"] == "METHOD_NOT_ALLOWED"
    assert isinstance(error["message"], str) and error["message"]
    assert error["details"] == []
    assert error["request_id"] == response.headers.get("X-Request-ID")
    assert error["request_id"]


def test_validation_error_returns_standard_envelope_with_details() -> None:
    """Verify validation failure returns 422 VALIDATION_ERROR with field details.

    Covers: TC-SEC-005, §16.1 Global conventions, §18 Error handling.
    """
    response = client.post("/_test/validate", json={"tickets": "not-a-number"})

    assert response.status_code == 422
    body = response.json()
    assert set(body.keys()) == {"error"}
    error = body["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert isinstance(error["message"], str) and error["message"]
    assert error["request_id"] == response.headers.get("X-Request-ID")
    assert isinstance(error["details"], list) and len(error["details"]) >= 1
    assert any(
        d.get("field") == "tickets"
        and isinstance(d.get("message"), str)
        and d["message"]
        for d in error["details"]
    )


def test_x_request_id_is_echoed_in_header_and_error_body() -> None:
    """Verify client-supplied X-Request-ID is echoed in headers and error body.

    Covers: TC-SEC-005, §16.1 Global conventions.
    """
    custom_id = "req-trace-12345"
    response = client.get("/api/does-not-exist", headers={"X-Request-ID": custom_id})

    assert response.status_code == 404
    assert response.headers.get("X-Request-ID") == custom_id
    assert response.json()["error"]["request_id"] == custom_id
