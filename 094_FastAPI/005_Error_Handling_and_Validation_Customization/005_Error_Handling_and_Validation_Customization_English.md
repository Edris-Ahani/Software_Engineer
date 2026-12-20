# Chapter 005: Error Handling and Validation Customization

[Persian](./005_Error_Handling_and_Validation_Customization_Persian.md) | [Course Index](../README_English.md) | [← Previous: Chapter 004](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_English.md) | [Next: Chapter 006 — Dependency Injection Deep Dive →](../006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_English.md)

---

## 1. Consistent Error Contracts in Production APIs

An API's error responses are part of its public contract just as much as its `200 OK` payloads. Poorly handled errors leak stack traces, mix inconsistent JSON shapes across endpoints, and tightly couple business logic to HTTP status codes.

FastAPI gives you three progressively cleaner layers of error management:
1. **`HTTPException`**: Quick, explicit HTTP errors inside the web adapter layer, supporting structured JSON `detail` and custom headers (e.g., `WWW-Authenticate`, `Retry-After`, `X-Error-Code`).
2. **Domain Exception Handlers (`@app.exception_handler`)**: Clean Architecture separation where domain/service classes raise pure Python exceptions (`EntityNotFoundError`, `InsufficientBalanceError`) and FastAPI maps them centrally to HTTP responses.
3. **Framework Handler Overrides**: Overriding `RequestValidationError` and `StarletteHTTPException` to enforce an organization-wide standard like **RFC 7807 / RFC 9457 Problem Details (`application/problem+json`)**.

---

## 2. `HTTPException` and Documenting Errors in OpenAPI

Unlike `starlette.exceptions.HTTPException`, `fastapi.HTTPException` accepts any JSON-serializable object in `detail` (strings, dicts, lists) and optional `headers`.

FastAPI does *not* automatically inspect `raise HTTPException(...)` inside function bodies when building `/openapi.json`. To expose `404`, `409`, or `403` error shapes in Swagger UI and generated SDKs, pass `responses={...}` on the route decorator:

```python
@app.get(
    "/documents/{slug}",
    responses={
        404: {"model": ErrorDetail, "description": "Document slug does not exist"},
    },
)
def get_document(slug: str) -> dict[str, str]:
    ...
```

---

## 3. Clean Architecture: Pure Domain Exceptions

If your `WalletService` imports `from fastapi import HTTPException`, you cannot reuse that service cleanly inside CLI tools, Celery/Kafka workers, or gRPC handlers.

Instead:
1. Define small, semantic domain exceptions inheriting from a `DomainError(Exception)` base class.
2. Raise them in services/repositories without mentioning HTTP status codes.
3. Register `@app.exception_handler(EntityNotFoundError)` and `@app.exception_handler(InsufficientBalanceError)` at the FastAPI application boundary to translate them into `404` / `409` JSON responses.

---

## 4. Overriding `RequestValidationError` and `StarletteHTTPException` (RFC 7807)

**RFC 7807** (updated by **RFC 9457**) defines a standard machine-readable error envelope with media type `application/problem+json`:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request Validation Failed",
  "status": 422,
  "detail": "One or more request parameters failed validation.",
  "instance": "/tickets",
  "invalid_params": [
    {
      "location": "body.priority",
      "reason": "Input should be less than or equal to 5",
      "code": "less_than_equal"
    }
  ]
}
```

### Critical Subtlety: Override `StarletteHTTPException`, Not `fastapi.HTTPException`

`fastapi.HTTPException` inherits from `starlette.exceptions.HTTPException`. Router-level errors (such as `404 Not Found` on an unknown URL or `405 Method Not Allowed`) are raised by Starlette as `StarletteHTTPException`.

- If you register `@app.exception_handler(fastapi.HTTPException)`, Starlette's router `404`/`405` errors will **bypass** your handler!
- Registering `@app.exception_handler(StarletteHTTPException)` catches **both** your explicit `fastapi.HTTPException` raises and Starlette's built-in `404`/`405` responses.

### Never Leak Internals on Unhandled `500` Errors

In production, unhandled exceptions (`Exception`) should be logged with full stack traces and correlation IDs server-side, while returning a generic `500 Internal Server Error` Problem Details payload without exposing SQL queries, file paths, or secret configuration values.

---

## 5. Runnable Examples

### Example 001: `HTTPException` & OpenAPI Error Contracts
- **File**: [examples/001_http_exceptions_and_error_contracts.py](./examples/001_http_exceptions_and_error_contracts.py)
- **Purpose**: Raises `404` and `409` `HTTPException`s with structured `detail` and `X-Error-Code` headers, documents them with `responses={...}`, and verifies they appear in `/openapi.json`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples\001_http_exceptions_and_error_contracts.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/005_Error_Handling_and_Validation_Customization/examples/001_http_exceptions_and_error_contracts.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_http_exceptions_and_error_contracts:app --app-dir 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /documents/architecture-v1 -> 200 {'slug': 'architecture-v1', 'title': 'System Architecture v1'}
  GET /documents/missing-doc -> 404 {'detail': {'code': 'DOCUMENT_NOT_FOUND', 'message': "Document 'missing-doc' not found"}}
  POST /documents (conflict) -> 409 {'detail': {'code': 'SLUG_CONFLICT', 'message': "Slug 'architecture-v1' already exists"}}
  OpenAPI check -> 404 and 409 contracts present in /openapi.json
  All Chapter 005 Example 001 checks passed.
  ```
- **Limitations**: Uses in-memory storage; concurrent duplicate inserts in real databases should catch unique-constraint integrity errors and map them to `409 Conflict`.

### Example 002: Clean Domain Exception Handlers
- **File**: [examples/002_custom_domain_exception_handlers.py](./examples/002_custom_domain_exception_handlers.py)
- **Purpose**: Decouples `WalletService` from HTTP by raising `EntityNotFoundError` and `InsufficientBalanceError` and translating them centrally via `@app.exception_handler`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples\002_custom_domain_exception_handlers.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/005_Error_Handling_and_Validation_Customization/examples/002_custom_domain_exception_handlers.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_custom_domain_exception_handlers:app --app-dir 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples --reload
  ```
- **Expected Output**:
  ```text
  POST /accounts/acc-100/withdraw (1500) -> 200 {'account_id': 'acc-100', 'remaining_balance_cents': 3500}
  POST /accounts/acc-100/withdraw (9000) -> 409 {'error': 'INSUFFICIENT_BALANCE', 'account_id': 'acc-100', 'available_cents': 3500, 'requested_cents': 9000, 'path': '/accounts/acc-100/withdraw'}
  POST /accounts/acc-999/withdraw (100) -> 404 {'error': 'ENTITY_NOT_FOUND', 'entity': 'Account', 'identifier': 'acc-999', 'path': '/accounts/acc-999/withdraw'}
  All Chapter 005 Example 002 checks passed.
  ```
- **Limitations**: Non-transactional in-memory balance update; production ledgers require atomic row-level locks (`SELECT ... FOR UPDATE`) or optimistic concurrency control.

### Example 003: RFC 7807 `RequestValidationError` & `StarletteHTTPException` Overrides
- **File**: [examples/003_rfc7807_validation_error_override.py](./examples/003_rfc7807_validation_error_override.py)
- **Purpose**: Overrides both `RequestValidationError` and `StarletteHTTPException` to emit uniform RFC 7807 `application/problem+json` payloads across `422`, explicit `404`, and router `405` errors.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples\003_rfc7807_validation_error_override.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/005_Error_Handling_and_Validation_Customization/examples/003_rfc7807_validation_error_override.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_rfc7807_validation_error_override:app --app-dir 094_FastAPI\005_Error_Handling_and_Validation_Customization\examples --reload
  ```
- **Expected Output**:
  ```text
  POST /tickets (invalid) -> 422 application/problem+json
    invalid_params: [{'location': 'body.subject', 'reason': 'String should have at least 5 characters', 'code': 'string_too_short'}, {'location': 'body.priority', 'reason': 'Input should be less than or equal to 5', 'code': 'less_than_equal'}]
  GET /tickets/404 -> 404 {'type': 'https://api.example.com/problems/http-404', 'title': 'HTTP Error', 'status': 404, 'detail': 'Ticket 404 does not exist', 'instance': '/tickets/404'}
  DELETE /tickets (router 405) -> 405 {'type': 'https://api.example.com/problems/http-405', 'title': 'HTTP Error', 'status': 405, 'detail': 'Method Not Allowed', 'instance': '/tickets'}
  All Chapter 005 Example 003 checks passed.
  ```
- **Limitations**: Overriding `RequestValidationError` changes runtime responses; if you also want `/openapi.json`'s `422` schema to reflect RFC 7807, customize `app.openapi` or specify `responses={422: {"model": ProblemDetails}}`.

---

## 6. Common Mistakes & Pitfalls

1. **Catching `fastapi.HTTPException` Instead of `StarletteHTTPException`**: Causes router-level `404` and `405` responses to bypass your unified error format.
2. **Returning `HTTPException(...)` Instead of `raise HTTPException(...)`**: Returning an exception instance without `raise` tries to serialize it as a `200 OK` response (and fails)! Always `raise` it.
3. **Echoing Raw `exc.body` or Sensitive Inputs in `RequestValidationError` Responses**: Never echo raw passwords or tokens from `exc.errors()` (`input` field) back into logs or client error responses.
4. **Testing `500` Handlers Without `raise_server_exceptions=False`**: By default `TestClient(app)` re-raises unhandled server exceptions directly in Python; pass `TestClient(app, raise_server_exceptions=False)` when testing custom `500` handlers.

---

## 7. Practice Exercises

1. **Add a Global `500` Fallback Handler**: Add an `@app.exception_handler(Exception)` handler to Example 003 that logs a generated error ID and returns an RFC 7807 `500` response without leaking the exception message, and test it using `TestClient(app, raise_server_exceptions=False)`.
2. **Add a `RateLimitExceededError` Domain Exception**: Extend Example 002 with a new domain exception carrying `retry_after_seconds: int` that maps to `429 Too Many Requests` with a `Retry-After` HTTP header.
3. **Align OpenAPI `422` Schema**: Add a Pydantic `ProblemDetails` model to Example 003 and attach `responses={422: {"model": ProblemDetails}}` on `/tickets`, then assert it appears in `/openapi.json`.

---

[← Previous: Chapter 004](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_English.md) | [Next: Chapter 006 — Dependency Injection Deep Dive →](../006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_English.md)
