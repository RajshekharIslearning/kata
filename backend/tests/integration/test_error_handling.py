"""Integration tests for unhandled exception handling and logging (TC-SEC-002)."""

import logging

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def test_unhandled_exception_returns_500_envelope_and_logs_with_request_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify unhandled errors return 500 INTERNAL_ERROR without leaking details and log request_id.

    Covers: TC-SEC-002, NFR-REL-02, SEC-11, SRS §18.2.
    """
    application = create_app()

    @application.get("/_test/boom")
    def _boom() -> None:
        raise RuntimeError("secret internal db detail: /var/app/secret.py")

    client = TestClient(application, raise_server_exceptions=False)
    trace_id = "err-trace-500"

    with caplog.at_level(logging.ERROR):
        response = client.get("/_test/boom", headers={"X-Request-ID": trace_id})

    assert response.status_code == 500
    assert response.headers.get("X-Request-ID") == trace_id

    body = response.json()
    assert set(body.keys()) == {"error"}
    error = body["error"]
    assert error["code"] == "INTERNAL_ERROR"
    assert isinstance(error["message"], str) and error["message"]
    assert error["details"] == []
    assert error["request_id"] == trace_id

    # Ensure no stack trace, file paths, or exception details leak to client.
    assert "RuntimeError" not in response.text
    assert "secret internal db detail" not in response.text
    assert "/var/app/secret.py" not in response.text
    assert "Traceback" not in response.text

    # Ensure the unhandled exception was logged with stack trace and request_id.
    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert error_records
    assert any(trace_id in r.getMessage() for r in error_records)
    assert any(r.exc_info is not None for r in error_records)
