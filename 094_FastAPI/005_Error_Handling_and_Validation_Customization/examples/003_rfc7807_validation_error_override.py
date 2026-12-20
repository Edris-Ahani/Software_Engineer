"""Example 003: Overriding RequestValidationError & HTTPException with RFC 7807 Problem Details.

Demonstrates:
- Replacing FastAPI's default 422 format with RFC 7807 / RFC 9457 application/problem+json.
- Overriding StarletteHTTPException (not just fastapi.HTTPException) to capture 404/405 router errors too.
- Structuring field-level invalid_params cleanly for frontend forms and API clients.
"""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_MEDIA_TYPE = "application/problem+json"

app = FastAPI(title="RFC 7807 Problem Details Error Handling Demo")


@app.exception_handler(RequestValidationError)
async def rfc7807_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Format all Pydantic / FastAPI validation failures as RFC 7807 Problem Details."""
    invalid_params = [
        {
            "location": ".".join(str(part) for part in err["loc"]),
            "reason": err["msg"],
            "code": err["type"],
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        media_type=PROBLEM_MEDIA_TYPE,
        content={
            "type": "https://api.example.com/problems/validation-error",
            "title": "Request Validation Failed",
            "status": status.HTTP_422_UNPROCESSABLE_ENTITY,
            "detail": "One or more request parameters failed validation.",
            "instance": request.url.path,
            "invalid_params": invalid_params,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def rfc7807_http_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Format both FastAPI HTTPException and Starlette router 404/405 errors as Problem Details."""
    return JSONResponse(
        status_code=exc.status_code,
        media_type=PROBLEM_MEDIA_TYPE,
        headers=exc.headers,
        content={
            "type": f"https://api.example.com/problems/http-{exc.status_code}",
            "title": "HTTP Error",
            "status": exc.status_code,
            "detail": str(exc.detail),
            "instance": request.url.path,
        },
    )


class CreateTicketRequest(BaseModel):
    """Support ticket creation payload."""

    subject: str = Field(min_length=5, max_length=120)
    priority: int = Field(ge=1, le=5)


@app.post("/tickets", status_code=status.HTTP_201_CREATED)
def create_ticket(payload: CreateTicketRequest) -> dict[str, object]:
    """Create a support ticket."""
    return {"created": True, "subject": payload.subject, "priority": payload.priority}


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int) -> dict[str, object]:
    """Simulate a missing ticket to trigger the StarletteHTTPException handler."""
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Ticket {ticket_id} does not exist",
    )


def run_self_tests() -> None:
    """Verify application/problem+json output for 422, explicit 404, and router 404/405."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    val_resp = client.post("/tickets", json={"subject": "Hi", "priority": 99})
    assert val_resp.status_code == 422
    assert val_resp.headers["content-type"] == PROBLEM_MEDIA_TYPE
    val_body = val_resp.json()
    assert val_body["title"] == "Request Validation Failed"
    assert len(val_body["invalid_params"]) == 2
    print("POST /tickets (invalid) ->", val_resp.status_code, val_resp.headers["content-type"])
    print("  invalid_params:", val_body["invalid_params"])

    missing_ticket = client.get("/tickets/404")
    assert missing_ticket.status_code == 404
    assert missing_ticket.headers["content-type"] == PROBLEM_MEDIA_TYPE
    assert missing_ticket.json()["detail"] == "Ticket 404 does not exist"
    print("GET /tickets/404 ->", missing_ticket.status_code, missing_ticket.json())

    # Starlette router-level 405 Method Not Allowed also flows through StarletteHTTPException
    method_err = client.delete("/tickets")
    assert method_err.status_code == 405
    assert method_err.headers["content-type"] == PROBLEM_MEDIA_TYPE
    print("DELETE /tickets (router 405) ->", method_err.status_code, method_err.json())

    print("All Chapter 005 Example 003 checks passed.")


if __name__ == "__main__":
    run_self_tests()
