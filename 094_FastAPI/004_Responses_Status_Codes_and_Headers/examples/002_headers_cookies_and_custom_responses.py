"""Example 002: Headers, Cookies, Response injection, and Custom Response classes.

Demonstrates:
- Reading request headers with Header(...) (automatic underscore-to-hyphen conversion).
- Reading cookies with Cookie(...).
- Injecting FastAPI Response to attach custom headers and HttpOnly cookies.
- Returning PlainTextResponse, HTMLResponse, and RedirectResponse.
"""

from typing import Annotated

from fastapi import Cookie, FastAPI, Header, Response, status
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse

app = FastAPI(title="Headers, Cookies & Custom Responses Demo")


@app.get("/trace")
def trace_request(
    response: Response,
    x_request_id: Annotated[str | None, Header()] = None,
    session_id: Annotated[str | None, Cookie()] = None,
) -> dict[str, str | None]:
    """Echo incoming header/cookie metadata and set outgoing headers + HttpOnly cookie."""
    correlation_id = x_request_id or "req-generated-001"
    response.headers["X-Correlation-Id"] = correlation_id
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        key="session_id",
        value=session_id or "sess-abc-123",
        httponly=True,
        samesite="lax",
        max_age=3600,
    )
    return {
        "correlation_id": correlation_id,
        "received_session_cookie": session_id,
    }


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt() -> str:
    """Serve plain text content with text/plain media type."""
    return "User-agent: *\nDisallow: /admin/\n"


@app.get("/welcome", response_class=HTMLResponse)
def welcome_page() -> str:
    """Serve a minimal HTML document."""
    return "<html><body><h1>FastAPI HTML Response</h1></body></html>"


@app.get("/legacy-docs")
def redirect_to_docs() -> RedirectResponse:
    """Issue a 307 Temporary Redirect to /docs."""
    return RedirectResponse(url="/docs", status_code=status.HTTP_307_TEMPORARY_REDIRECT)


def run_self_tests() -> None:
    """Verify headers, HttpOnly cookies, PlainTextResponse, HTMLResponse, and redirects."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    trace_resp = client.get("/trace", headers={"X-Request-Id": "req-custom-99"})
    assert trace_resp.status_code == 200
    assert trace_resp.headers["x-correlation-id"] == "req-custom-99"
    assert trace_resp.headers["cache-control"] == "no-store"
    set_cookie_header = trace_resp.headers.get("set-cookie", "")
    assert "session_id=sess-abc-123" in set_cookie_header
    assert "HttpOnly" in set_cookie_header
    print("GET /trace ->", trace_resp.status_code, trace_resp.json(), "| Cookie set with HttpOnly")

    # Follow-up request carries the cookie back automatically in TestClient session
    trace_resp_2 = client.get("/trace")
    assert trace_resp_2.json()["received_session_cookie"] == "sess-abc-123"
    print("GET /trace (with cookie) ->", trace_resp_2.status_code, trace_resp_2.json())

    robots_resp = client.get("/robots.txt")
    assert robots_resp.status_code == 200
    assert robots_resp.headers["content-type"].startswith("text/plain")
    assert "Disallow: /admin/" in robots_resp.text
    print("GET /robots.txt ->", robots_resp.status_code, robots_resp.headers["content-type"])

    html_resp = client.get("/welcome")
    assert html_resp.status_code == 200
    assert html_resp.headers["content-type"].startswith("text/html")
    assert "<h1>FastAPI HTML Response</h1>" in html_resp.text
    print("GET /welcome ->", html_resp.status_code, html_resp.headers["content-type"])

    redirect_resp = client.get("/legacy-docs", follow_redirects=False)
    assert redirect_resp.status_code == 307
    assert redirect_resp.headers["location"] == "/docs"
    print("GET /legacy-docs ->", redirect_resp.status_code, "Location:", redirect_resp.headers["location"])

    print("All Chapter 004 Example 002 checks passed.")


if __name__ == "__main__":
    run_self_tests()
