"""Integration tests verifying generated OpenAPI schema and examples (Step 9d)."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def _get_openapi() -> dict[str, object]:
    """Fetch the generated OpenAPI JSON document from the FastAPI app."""
    client = TestClient(create_app())
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def test_openapi_contains_all_expected_endpoints() -> None:
    """Verify every SRS §16.3 endpoint and /api/health appear in OpenAPI paths."""
    spec = _get_openapi()
    paths = spec["paths"]
    expected = {
        ("/api/auth/register", "post"),
        ("/api/auth/login", "post"),
        ("/api/events", "post"),
        ("/api/events", "get"),
        ("/api/events/search", "get"),
        ("/api/events/{event_id}", "put"),
        ("/api/events/{event_id}", "delete"),
        ("/api/events/{event_id}/add-seats", "post"),
        ("/api/events/{event_id}/book", "post"),
        ("/api/bookings/me", "get"),
        ("/api/bookings/{booking_id}/cancel", "post"),
        ("/api/health", "get"),
    }
    for path, method in expected:
        assert path in paths, f"Missing path {path}"
        assert method in paths[path], f"Missing method {method} on {path}"


@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/api/auth/register", "post"),
        ("/api/auth/login", "post"),
        ("/api/events", "post"),
        ("/api/events/{event_id}", "put"),
        ("/api/events/{event_id}/add-seats", "post"),
        ("/api/events/{event_id}/book", "post"),
    ],
)
def test_openapi_request_body_schemas_have_examples(path: str, method: str) -> None:
    """Verify every endpoint with a JSON request body includes an OpenAPI example."""
    spec = _get_openapi()
    operation = spec["paths"][path][method]
    schema_ref = operation["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ]
    schema_name = schema_ref.rsplit("/", 1)[-1]
    schema = spec["components"]["schemas"][schema_name]
    assert "examples" in schema and len(schema["examples"]) >= 1

    example = schema["examples"][0]
    if schema_name == "CreateEventRequest":
        assert "capacity" in example
        assert "seats_available" not in example
    if schema_name == "UpdateEventRequest":
        assert "capacity" not in example
        assert "seats_available" not in example


def test_openapi_documents_success_and_error_envelopes() -> None:
    """Verify response schemas and standardized error examples appear in OpenAPI."""
    spec = _get_openapi()
    schemas = spec["components"]["schemas"]
    for response_schema in (
        "UserResponse",
        "LoginResponse",
        "EventResponse",
        "EventListResponse",
        "BookingResponse",
        "BookingListResponse",
        "ErrorEnvelopeSchema",
    ):
        assert "examples" in schemas[response_schema]

    book_409 = spec["paths"]["/api/events/{event_id}/book"]["post"]["responses"]["409"]
    example = book_409["content"]["application/json"]["example"]
    assert set(example.keys()) == {"error"}
    assert set(example["error"].keys()) == {"code", "message", "details", "request_id"}
