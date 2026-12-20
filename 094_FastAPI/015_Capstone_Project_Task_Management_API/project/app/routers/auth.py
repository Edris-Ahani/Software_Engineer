"""Authentication endpoints: register, login, and current profile."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.config import AppSettings
from app.database import get_db
from app.models import User
from app.schemas import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.security import get_current_user, get_settings
from app.services import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def get_auth_service(
    db: Session = Depends(get_db),
    settings: AppSettings = Depends(get_settings),
) -> AuthService:
    return AuthService(db=db, settings=settings)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserRegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> User:
    """Register a new account with a bcrypt-hashed password."""
    return service.register(payload)


@router.post("/login", response_model=TokenResponse)
def login_user(
    payload: UserLoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """Verify credentials and issue a signed JWT bearer token."""
    return service.login(payload)


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated caller's profile."""
    return current_user
