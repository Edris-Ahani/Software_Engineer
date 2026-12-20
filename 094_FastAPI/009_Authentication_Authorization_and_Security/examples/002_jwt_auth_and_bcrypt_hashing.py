"""
Example 002: JWT Authentication (Access + Refresh Tokens) and Bcrypt Password Hashing.

Demonstrates:
1. Hashing passwords with `bcrypt.hashpw` and verifying with `bcrypt.checkpw`.
2. Issuing signed HS256 JWT access and refresh tokens via PyJWT with standard
   claims (`sub`, `iat`, `exp`, `type`, `role`).
3. Rejecting refresh tokens on access-protected routes, rejecting expired or
   tampered tokens with 401 Unauthorized, and exchanging a valid refresh token
   for a fresh access token.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

# In production, load a strong random secret (>= 256 bits) from environment/Vault.
JWT_SECRET_KEY = "demo-only-replace-with-32-byte-secret-key-in-prod"
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TTL_MINUTES = 15
REFRESH_TOKEN_TTL_DAYS = 7

# In-memory user store for self-contained demonstration.
USERS_DB: dict[str, dict[str, str]] = {}

app = FastAPI(title="JWT Auth and Bcrypt Hashing Demo")
bearer_scheme = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=8, max_length=72)
    role: str = Field(default="member", pattern="^(member|editor|admin)$")


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


def hash_password(plain_password: str) -> str:
    """Hash a password with a per-user random bcrypt salt (10-12 rounds in production)."""
    salt = bcrypt.gensalt(rounds=10)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify plaintext password against stored bcrypt hash in constant time."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def create_jwt_token(
    subject: str,
    role: str,
    token_type: str,
    expires_delta: timedelta,
) -> str:
    """Sign a JWT with explicit subject, role, token type, issued-at, and expiration."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_jwt_token(token: str, expected_type: str) -> dict[str, Any]:
    """Decode and strictly verify signature, expiration, and token type."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != expected_type or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Expected '{expected_type}' token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def get_current_user_claims(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> dict[str, Any]:
    """Dependency requiring a valid JWT access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_jwt_token(credentials.credentials, expected_type="access")


@app.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest) -> dict[str, str]:
    """Register a user and store only the salted bcrypt password hash."""
    if payload.username in USERS_DB:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")

    USERS_DB[payload.username] = {
        "username": payload.username,
        "password_hash": hash_password(payload.password),
        "role": payload.role,
    }
    return {"username": payload.username, "role": payload.role}


@app.post("/auth/login", response_model=TokenPairResponse)
def login(payload: LoginRequest) -> TokenPairResponse:
    """Authenticate via JSON body and issue an access + refresh JWT pair."""
    user = USERS_DB.get(payload.username)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    access_token = create_jwt_token(
        subject=user["username"],
        role=user["role"],
        token_type="access",
        expires_delta=timedelta(minutes=ACCESS_TOKEN_TTL_MINUTES),
    )
    refresh_token = create_jwt_token(
        subject=user["username"],
        role=user["role"],
        token_type="refresh",
        expires_delta=timedelta(days=REFRESH_TOKEN_TTL_DAYS),
    )
    return TokenPairResponse(access_token=access_token, refresh_token=refresh_token)


@app.post("/auth/refresh", response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshRequest) -> TokenPairResponse:
    """Exchange a valid refresh token for a new access + refresh token pair."""
    claims = decode_jwt_token(payload.refresh_token, expected_type="refresh")
    username = str(claims["sub"])
    user = USERS_DB.get(username)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists")

    new_access = create_jwt_token(
        subject=user["username"],
        role=user["role"],
        token_type="access",
        expires_delta=timedelta(minutes=ACCESS_TOKEN_TTL_MINUTES),
    )
    new_refresh = create_jwt_token(
        subject=user["username"],
        role=user["role"],
        token_type="refresh",
        expires_delta=timedelta(days=REFRESH_TOKEN_TTL_DAYS),
    )
    return TokenPairResponse(access_token=new_access, refresh_token=new_refresh)


@app.get("/auth/me")
def read_me(claims: dict[str, Any] = Depends(get_current_user_claims)) -> dict[str, Any]:
    """Return authenticated user claims extracted from the verified access JWT."""
    return {
        "username": claims["sub"],
        "role": claims["role"],
        "token_type": claims["type"],
    }


if __name__ == "__main__":
    USERS_DB.clear()

    with TestClient(app) as client:
        # 1. Register user
        reg = client.post(
            "/auth/register",
            json={"username": "mina", "password": "StrongPassword!2026", "role": "editor"},
        )
        assert reg.status_code == 201
        assert USERS_DB["mina"]["password_hash"].startswith("$2b$")
        print("POST /auth/register ->", reg.json())

        # 2. Wrong password rejected with 401
        bad_login = client.post(
            "/auth/login",
            json={"username": "mina", "password": "WrongPassword!"},
        )
        assert bad_login.status_code == 401

        # 3. Valid login issues access + refresh tokens
        login_resp = client.post(
            "/auth/login",
            json={"username": "mina", "password": "StrongPassword!2026"},
        )
        assert login_resp.status_code == 200
        tokens = login_resp.json()
        print("POST /auth/login -> token_type:", tokens["token_type"])

        # 4. Access /auth/me with access token succeeds
        me_resp = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert me_resp.status_code == 200
        print("GET /auth/me ->", me_resp.json())
        assert me_resp.json()["username"] == "mina"
        assert me_resp.json()["role"] == "editor"

        # 5. Using refresh token on /auth/me MUST fail with 401
        wrong_type = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {tokens['refresh_token']}"},
        )
        assert wrong_type.status_code == 401

        # 6. Expired token MUST fail with 401
        expired_token = create_jwt_token(
            subject="mina",
            role="editor",
            token_type="access",
            expires_delta=timedelta(seconds=-10),
        )
        expired_resp = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert expired_resp.status_code == 401
        assert expired_resp.json()["detail"] == "Token has expired"

        # 7. Tampered token MUST fail with 401
        tampered_resp = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}tampered"},
        )
        assert tampered_resp.status_code == 401

        # 8. Refresh flow issues a usable new access token
        refresh_resp = client.post(
            "/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert refresh_resp.status_code == 200
        refreshed = refresh_resp.json()
        me_after_refresh = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {refreshed['access_token']}"},
        )
        assert me_after_refresh.status_code == 200

    print("All JWT and bcrypt assertions passed.")
