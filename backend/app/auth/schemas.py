"""Pydantic schemas for authentication requests and responses."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_and_validate_email(value: object) -> object:
    """Trim, lowercase, and validate basic email format."""
    if not isinstance(value, str):
        return value
    normalized = value.strip().lower()
    if not _EMAIL_RE.match(normalized):
        raise ValueError("Invalid email address.")
    return normalized


class RegisterRequest(BaseModel):
    """Request payload for POST /api/auth/register."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "name": "Alice Example",
                    "email": "alice@example.com",
                    "password": "SecurePass123",
                }
            ]
        },
    )

    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        """Trim surrounding whitespace before length validation."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> object:
        """Normalize and validate email."""
        return _normalize_and_validate_email(value)


class UserResponse(BaseModel):
    """Public user representation returned by registration."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 1,
                    "name": "Alice Example",
                    "email": "alice@example.com",
                    "role": "user",
                    "created_at": "2026-12-12T10:00:00Z",
                }
            ]
        },
    )

    id: int
    name: str
    email: str
    role: str
    created_at: datetime


class LoginRequest(BaseModel):
    """Request payload for POST /api/auth/login."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "email": "alice@example.com",
                    "password": "SecurePass123",
                }
            ]
        },
    )

    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> object:
        """Normalize and validate email."""
        return _normalize_and_validate_email(value)


class LoginUserResponse(BaseModel):
    """Public user summary embedded in login responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str


class LoginResponse(BaseModel):
    """Response payload for POST /api/auth/login."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                    "token_type": "bearer",
                    "expires_in": 3600,
                    "user": {
                        "id": 1,
                        "name": "Alice Example",
                        "email": "alice@example.com",
                        "role": "user",
                    },
                }
            ]
        }
    )

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: LoginUserResponse
