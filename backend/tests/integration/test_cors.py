"""Integration tests for CORS configuration from CORS_ALLOWED_ORIGINS (TC-SEC-003)."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def test_cors_allows_configured_origin_and_never_uses_wildcard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify configured origins receive exact Access-Control-Allow-Origin (never '*').

    Covers: TC-SEC-003, SEC-10, SRS §13.4.
    """
    monkeypatch.setenv(
        "CORS_ALLOWED_ORIGINS",
        "https://app.example.com, http://localhost:5173",
    )
    client = TestClient(create_app())

    response = client.get(
        "/api/does-not-exist",
        headers={"Origin": "https://app.example.com"},
    )

    allow_origin = response.headers.get("Access-Control-Allow-Origin")
    assert allow_origin == "https://app.example.com"
    assert allow_origin != "*"


def test_cors_preflight_allows_required_methods_and_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify preflight OPTIONS allows GET, POST, PUT, DELETE, OPTIONS and Auth/Content-Type.

    Covers: TC-SEC-003, SEC-10.
    """
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
    client = TestClient(create_app())

    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )

    assert response.status_code in {200, 204}
    assert (
        response.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
    )

    allowed_methods = {
        m.strip().upper()
        for m in response.headers.get("Access-Control-Allow-Methods", "").split(",")
        if m.strip()
    }
    assert {"GET", "POST", "PUT", "DELETE", "OPTIONS"}.issubset(allowed_methods)

    allowed_headers = {
        h.strip().lower()
        for h in response.headers.get("Access-Control-Allow-Headers", "").split(",")
        if h.strip()
    }
    assert {"authorization", "content-type"}.issubset(allowed_headers)


def test_cors_blocks_unapproved_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify CORS grants access to the allowed origin while blocking unapproved ones.

    Covers: TC-SEC-003, SEC-10.
    """
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
    client = TestClient(create_app())

    allowed_resp = client.get(
        "/api/does-not-exist",
        headers={"Origin": "http://localhost:5173"},
    )
    assert (
        allowed_resp.headers.get("Access-Control-Allow-Origin")
        == "http://localhost:5173"
    )

    blocked_get = client.get(
        "/api/does-not-exist",
        headers={"Origin": "https://unapproved.example.com"},
    )
    assert "Access-Control-Allow-Origin" not in blocked_get.headers

    blocked_preflight = client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://unapproved.example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert "Access-Control-Allow-Origin" not in blocked_preflight.headers
