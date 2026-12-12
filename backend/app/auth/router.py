"""HTTP routes for authentication."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    LoginUserResponse,
    RegisterRequest,
    UserResponse,
)
from app.auth.service import login_user, register_user
from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.database import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserResponse,
)
def register(
    payload: RegisterRequest,
    session: Session = Depends(get_session),
) -> UserResponse:
    """Register a new user account with role 'user'."""
    user = register_user(session, payload)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=LoginResponse,
)
def login(
    payload: LoginRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    clock: Clock = Depends(get_clock),
) -> LoginResponse:
    """Authenticate a user and return a bearer JWT access token."""
    token, expires_in, user = login_user(
        session,
        payload,
        settings=settings,
        clock=clock,
    )
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        user=LoginUserResponse.model_validate(user),
    )
