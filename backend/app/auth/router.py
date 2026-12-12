"""HTTP routes for authentication."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.schemas import RegisterRequest, UserResponse
from app.auth.service import register_user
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
