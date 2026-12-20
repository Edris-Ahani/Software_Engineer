"""Example 001: Response models, secret stripping, status codes, and exclude_unset.

Demonstrates:
- Using response_model to strip sensitive internal fields (hashed_password).
- Returning explicit REST status codes: 201 Created and 204 No Content.
- Using response_model_exclude_unset=True to keep sparse payloads minimal.
"""

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Response Models & Status Codes Demo")


class UserCreate(BaseModel):
    """Inbound registration schema containing a raw password."""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=30)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8)


class UserInDB(BaseModel):
    """Internal persistence model holding sensitive credential hashes."""

    id: int
    username: str
    email: str
    hashed_password: str
    is_active: bool = True


class UserPublic(BaseModel):
    """Public response contract that strictly omits hashed_password."""

    id: int
    username: str
    email: str
    is_active: bool = True


class FeatureFlags(BaseModel):
    """Sparse settings model where unset defaults can be omitted on serialization."""

    dark_mode: bool = False
    beta_search: bool = False
    max_uploads: int = 5


USERS_STORE: dict[int, UserInDB] = {}
NEXT_ID = 1


@app.post(
    "/users",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_user(payload: UserCreate) -> UserInDB:
    """Create a user internally; FastAPI filters UserInDB down to UserPublic."""
    global NEXT_ID
    user = UserInDB(
        id=NEXT_ID,
        username=payload.username,
        email=payload.email,
        hashed_password=f"bcrypt_hash_of_{payload.password}",
    )
    USERS_STORE[NEXT_ID] = user
    NEXT_ID += 1
    return user


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int) -> Response:
    """Delete a user and return 204 No Content with an empty body."""
    if user_id not in USERS_STORE:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    del USERS_STORE[user_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/settings/minimal",
    response_model=FeatureFlags,
    response_model_exclude_unset=True,
)
def get_minimal_flags() -> FeatureFlags:
    """Return only explicitly populated fields (omits default beta_search and max_uploads)."""
    return FeatureFlags(dark_mode=True)


def run_self_tests() -> None:
    """Verify secret stripping, 201/204 status codes, and exclude_unset output."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    create_resp = client.post(
        "/users",
        json={
            "username": "linus",
            "email": "linus@example.com",
            "password": "super-secret-password",
        },
    )
    assert create_resp.status_code == 201
    body = create_resp.json()
    assert "hashed_password" not in body
    assert body == {
        "id": 1,
        "username": "linus",
        "email": "linus@example.com",
        "is_active": True,
    }
    print("POST /users ->", create_resp.status_code, body)

    flags_resp = client.get("/settings/minimal")
    assert flags_resp.status_code == 200
    assert flags_resp.json() == {"dark_mode": True}
    print("GET /settings/minimal ->", flags_resp.status_code, flags_resp.json())

    del_resp = client.delete("/users/1")
    assert del_resp.status_code == 204
    assert del_resp.content == b""
    print("DELETE /users/1 ->", del_resp.status_code, "(empty body)")

    missing_del = client.delete("/users/1")
    assert missing_del.status_code == 404
    print("DELETE /users/1 (again) ->", missing_del.status_code, missing_del.json())

    print("All Chapter 004 Example 001 checks passed.")


if __name__ == "__main__":
    run_self_tests()
