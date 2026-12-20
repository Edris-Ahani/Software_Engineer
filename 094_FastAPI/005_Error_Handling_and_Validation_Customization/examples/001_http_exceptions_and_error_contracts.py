"""Example 001: HTTPException, custom headers, and OpenAPI error response contracts.

Demonstrates:
- Raising HTTPException with structured detail payloads and custom HTTP headers.
- Documenting 404 and 409 error schemas explicitly in OpenAPI via responses={...}.
- Verifying documented error schemas inside /openapi.json.
"""

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="HTTPException & OpenAPI Error Contracts Demo")


class ErrorDetail(BaseModel):
    """Reusable error response schema for OpenAPI documentation."""

    code: str
    message: str


class CreateDocumentRequest(BaseModel):
    """Inbound payload for creating a uniquely slugged document."""

    model_config = ConfigDict(extra="forbid")

    slug: str = Field(pattern=r"^[a-z0-9-]+$", min_length=3, max_length=40)
    title: str = Field(min_length=2, max_length=100)


DOCUMENTS: dict[str, dict[str, str]] = {
    "architecture-v1": {"slug": "architecture-v1", "title": "System Architecture v1"},
}


@app.get(
    "/documents/{slug}",
    responses={
        404: {"model": ErrorDetail, "description": "Document slug does not exist"},
    },
)
def get_document(slug: str) -> dict[str, str]:
    """Retrieve a document by slug or return 404 with a diagnostic header."""
    document = DOCUMENTS.get(slug)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DOCUMENT_NOT_FOUND", "message": f"Document '{slug}' not found"},
            headers={"X-Error-Code": "DOCUMENT_NOT_FOUND"},
        )
    return document


@app.post(
    "/documents",
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ErrorDetail, "description": "Document slug already exists"},
    },
)
def create_document(payload: CreateDocumentRequest) -> dict[str, str]:
    """Create a document or fail with 409 Conflict if slug already exists."""
    if payload.slug in DOCUMENTS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "SLUG_CONFLICT", "message": f"Slug '{payload.slug}' already exists"},
            headers={"X-Error-Code": "SLUG_CONFLICT"},
        )
    record = {"slug": payload.slug, "title": payload.title}
    DOCUMENTS[payload.slug] = record
    return record


def run_self_tests() -> None:
    """Verify 404, 409, custom error headers, and OpenAPI response contracts."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    ok_resp = client.get("/documents/architecture-v1")
    assert ok_resp.status_code == 200
    print("GET /documents/architecture-v1 ->", ok_resp.status_code, ok_resp.json())

    not_found_resp = client.get("/documents/missing-doc")
    assert not_found_resp.status_code == 404
    assert not_found_resp.headers["x-error-code"] == "DOCUMENT_NOT_FOUND"
    assert not_found_resp.json()["detail"]["code"] == "DOCUMENT_NOT_FOUND"
    print("GET /documents/missing-doc ->", not_found_resp.status_code, not_found_resp.json())

    conflict_resp = client.post(
        "/documents",
        json={"slug": "architecture-v1", "title": "Duplicate"},
    )
    assert conflict_resp.status_code == 409
    assert conflict_resp.headers["x-error-code"] == "SLUG_CONFLICT"
    print("POST /documents (conflict) ->", conflict_resp.status_code, conflict_resp.json())

    schema = client.get("/openapi.json").json()
    assert "404" in schema["paths"]["/documents/{slug}"]["get"]["responses"]
    assert "409" in schema["paths"]["/documents"]["post"]["responses"]
    print("OpenAPI check -> 404 and 409 contracts present in /openapi.json")

    print("All Chapter 005 Example 001 checks passed.")


if __name__ == "__main__":
    run_self_tests()
