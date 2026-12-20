"""Example 001: Minimal FastAPI application and OpenAPI inspection.

Demonstrates:
- Creating a typed FastAPI application instance with OpenAPI metadata.
- Defining JSON endpoints with type-annotated return values.
- Inspecting auto-generated OpenAPI 3.1 schema (/openapi.json) and Swagger UI (/docs).
- Self-testing endpoints synchronously with FastAPI's TestClient.
"""

from fastapi import FastAPI

app = FastAPI(
    title="FastAPI Foundations Demo",
    version="1.0.0",
    description="Minimal FastAPI service illustrating routing and automatic OpenAPI generation.",
)


@app.get("/", tags=["meta"])
def read_root() -> dict[str, str]:
    """Return a welcome payload for the service root."""
    return {
        "service": "fastapi-foundations",
        "message": "Welcome to FastAPI",
    }


@app.get("/health", tags=["meta"])
def health_check() -> dict[str, str]:
    """Return a lightweight liveness probe payload."""
    return {"status": "ok"}


def run_self_tests() -> None:
    """Verify endpoints and auto-generated OpenAPI docs without starting a server."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    root_response = client.get("/")
    assert root_response.status_code == 200
    assert root_response.json() == {
        "service": "fastapi-foundations",
        "message": "Welcome to FastAPI",
    }
    print("GET / ->", root_response.status_code, root_response.json())

    health_response = client.get("/health")
    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok"}
    print("GET /health ->", health_response.status_code, health_response.json())

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    schema = openapi_response.json()
    assert schema["info"]["title"] == "FastAPI Foundations Demo"
    assert "/" in schema["paths"]
    assert "/health" in schema["paths"]
    print(
        "GET /openapi.json ->",
        openapi_response.status_code,
        "openapi:",
        schema["openapi"],
        "paths:",
        sorted(schema["paths"].keys()),
    )

    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "swagger-ui" in docs_response.text.lower()
    print("GET /docs ->", docs_response.status_code, "Swagger UI HTML loaded")

    print("All Chapter 001 Example 001 checks passed.")


if __name__ == "__main__":
    run_self_tests()
