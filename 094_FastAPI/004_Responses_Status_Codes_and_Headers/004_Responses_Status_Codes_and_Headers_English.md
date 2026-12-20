# Chapter 004: Responses, Status Codes, Headers, Cookies, and Streaming

[Persian](./004_Responses_Status_Codes_and_Headers_Persian.md) | [Course Index](../README_English.md) | [← Previous: Chapter 003](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_English.md) | [Next: Chapter 005 — Error Handling and Validation Customization →](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_English.md)

---

## 1. Response Models as a Security Boundary

Never return raw database entities directly to HTTP clients without filtering. FastAPI's `response_model` parameter serves three critical roles simultaneously:

1. **Data Filtering (Security Boundary)**: Even if your handler returns a `UserInDB` containing `hashed_password` or internal audit fields, setting `response_model=UserPublic` guarantees FastAPI validates and strips every undeclared field before sending bytes over the wire.
2. **Output Serialization & Validation**: Ensures your API never accidentally breaks its response contract (catching bugs early with a `ResponseValidationError` in tests/staging).
3. **OpenAPI Documentation**: Generates the exact response JSON Schema for `200`/`201` responses in `/openapi.json`.

### `response_model` vs. Return Type Annotation

- When the internal object matches the public type, writing `def get_user() -> UserPublic:` is enough—FastAPI uses the return annotation automatically.
- When the internal object has *extra* fields you want to filter out (returning `UserInDB` while exposing `UserPublic`), explicitly set `response_model=UserPublic` on the decorator so static type checkers (`mypy`/`pyright`) and FastAPI both remain satisfied.

### Controlling Serialization Noise

- `response_model_exclude_unset=True`: Omits fields that were not explicitly set when constructing the model (ideal for sparse configuration/feature-flag responses).
- `response_model_exclude_none=True`: Drops any field whose value is `None`.
- `response_model_by_alias=True` (default): Serializes using Pydantic aliases (`camelCase` JSON keys).

---

## 2. RESTful HTTP Status Codes

Always use readable constants from `fastapi.status` instead of raw integer literals:

| Constant | Code | Typical Use |
| :--- | :--- | :--- |
| `status.HTTP_200_OK` | `200` | Standard `GET`, `PUT`, `PATCH` success with body |
| `status.HTTP_201_CREATED` | `201` | Resource created via `POST` |
| `status.HTTP_202_ACCEPTED` | `202` | Asynchronous job accepted for background processing |
| `status.HTTP_204_NO_CONTENT` | `204` | Successful `DELETE` or state mutation returning **no body** |
| `status.HTTP_307_TEMPORARY_REDIRECT` | `307` | Redirect preserving original HTTP method |

> **Important `204 No Content` Rule**: HTTP forbids a response body on `204`. In FastAPI, return `Response(status_code=status.HTTP_204_NO_CONTENT)` or annotate the return type as `-> None` alongside `status_code=status.HTTP_204_NO_CONTENT`.

---

## 3. Headers, Cookies, and Injecting `Response`

### Reading Incoming Headers and Cookies

- `Header(...)` automatically converts Python underscores into HTTP hyphens (`x_request_id` ↔ `X-Request-Id`) and matches header names case-insensitively. Pass `convert_underscores=False` if an exotic proxy sends literal underscores.
- `Cookie(...)` extracts named cookies from the `Cookie` request header with full Pydantic validation.

### Writing Outgoing Headers and Secure Cookies

Inject `response: Response` directly into your endpoint signature when you want FastAPI to keep automatic JSON serialization and `response_model` filtering *while* attaching custom headers or cookies:

```python
@app.get("/trace")
def trace(response: Response) -> dict[str, str]:
    response.headers["X-Correlation-Id"] = "req-123"
    response.set_cookie(
        key="session_id",
        value="sess-abc-123",
        httponly=True,
        secure=True,      # Enable in HTTPS production deployments
        samesite="lax",
        max_age=3600,
    )
    return {"status": "traced"}
```

Security best practices for cookies:
- Always set `httponly=True` for session/auth cookies so JavaScript cannot read them via `document.cookie` (mitigates XSS theft).
- Set `secure=True` in HTTPS production environments and `samesite="lax"` (or `"strict"`) to mitigate CSRF.

---

## 4. Custom Response Classes, Streaming, and Files

FastAPI inherits Starlette's specialized response classes for non-JSON media types:

- **`PlainTextResponse`**: `text/plain; charset=utf-8` (e.g., `/robots.txt`, Prometheus metrics).
- **`HTMLResponse`**: `text/html; charset=utf-8` (server-rendered fragments or status pages).
- **`RedirectResponse`**: `307`/`302`/`301` redirects with a `Location` header.
- **`StreamingResponse`**: Streams chunks from a Python generator (`Iterator[bytes | str]`) or async generator (`AsyncIterator[bytes | str]`) using HTTP chunked transfer encoding—essential for multi-gigabyte CSV exports, NDJSON streams, or Server-Sent Events (SSE) with **O(1) memory**.
- **`FileResponse`**: Efficiently streams a file from disk in async chunks, automatically setting `Content-Length`, `ETag`, and `Last-Modified`, plus `Content-Disposition: attachment` when `filename=` is supplied.

> **Path Traversal Defense**: Whenever serving files based on a URL parameter (`{filename}`), always resolve both the base directory and target path and assert `target_path.is_relative_to(base_dir)` before returning `FileResponse`.

---

## 5. Runnable Examples

### Example 001: Response Models, Secret Stripping, and Status Codes
- **File**: [examples/001_response_models_and_status_codes.py](./examples/001_response_models_and_status_codes.py)
- **Purpose**: Strips `hashed_password` using `response_model=UserPublic`, returns `201 Created` and `204 No Content`, and demonstrates `response_model_exclude_unset=True`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples\001_response_models_and_status_codes.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/004_Responses_Status_Codes_and_Headers/examples/001_response_models_and_status_codes.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_response_models_and_status_codes:app --app-dir 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples --reload
  ```
- **Expected Output**:
  ```text
  POST /users -> 201 {'id': 1, 'username': 'linus', 'email': 'linus@example.com', 'is_active': True}
  GET /settings/minimal -> 200 {'dark_mode': True}
  DELETE /users/1 -> 204 (empty body)
  DELETE /users/1 (again) -> 404 {'detail': 'User not found'}
  All Chapter 004 Example 001 checks passed.
  ```
- **Limitations**: Uses a placeholder string instead of real password hashing; real `bcrypt` hashing is covered in the Authentication & Security chapter.

### Example 002: Headers, Cookies, and Custom Responses
- **File**: [examples/002_headers_cookies_and_custom_responses.py](./examples/002_headers_cookies_and_custom_responses.py)
- **Purpose**: Reads `Header` and `Cookie` inputs, injects `Response` to write custom headers and `HttpOnly` cookies, and returns `PlainTextResponse`, `HTMLResponse`, and `RedirectResponse`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples\002_headers_cookies_and_custom_responses.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/004_Responses_Status_Codes_and_Headers/examples/002_headers_cookies_and_custom_responses.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_headers_cookies_and_custom_responses:app --app-dir 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /trace -> 200 {'correlation_id': 'req-custom-99', 'received_session_cookie': None} | Cookie set with HttpOnly
  GET /trace (with cookie) -> 200 {'correlation_id': 'req-generated-001', 'received_session_cookie': 'sess-abc-123'}
  GET /robots.txt -> 200 text/plain; charset=utf-8
  GET /welcome -> 200 text/html; charset=utf-8
  GET /legacy-docs -> 307 Location: /docs
  All Chapter 004 Example 002 checks passed.
  ```
- **Limitations**: Does not set `secure=True` on the demo cookie so local HTTP `TestClient` tests can send the cookie back on follow-up requests.

### Example 003: Streaming CSV & Safe File Downloads
- **File**: [examples/003_streaming_and_file_responses.py](./examples/003_streaming_and_file_responses.py)
- **Purpose**: Streams CSV rows incrementally with `StreamingResponse` and serves a report file safely via `FileResponse` with `Path.resolve().is_relative_to(...)` traversal protection.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples\003_streaming_and_file_responses.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/004_Responses_Status_Codes_and_Headers/examples/003_streaming_and_file_responses.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_streaming_and_file_responses:app --app-dir 094_FastAPI\004_Responses_Status_Codes_and_Headers\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /exports/sales.csv?rows=3 -> 200 4 CSV lines streamed
  GET /reports/summary.txt -> 200 'FastAPI Quarterly Report\nStatus: Healthy'
  GET /reports/does_not_exist.txt -> 404 {'detail': 'Report not found'}
  All Chapter 004 Example 003 checks passed.
  ```
- **Limitations**: Writes a small demo file into the system temp directory (`tempfile.gettempdir()`) during import; real applications serve from object storage (S3/GCS) or dedicated signed URLs.

---

## 6. Common Mistakes & Pitfalls

1. **Returning a Direct `JSONResponse` While Expecting `response_model` Filtering**: When you directly return a `Response` subclass (`JSONResponse`, `PlainTextResponse`), FastAPI **skips** `response_model` validation and filtering! Inject `response: Response` instead whenever you want custom headers/status codes *plus* automatic Pydantic serialization.
2. **Returning a Non-Empty Payload with `204 No Content`**: Returning `{"deleted": True}` with `status_code=204` violates RFC 9110 and causes ASGI servers like Uvicorn to raise a protocol error.
3. **Buffering Entire Streams Before Passing to `StreamingResponse`**: Passing `list(generate_rows())` loads everything into memory and defeats the purpose of streaming. Pass the generator itself.
4. **Forgetting `follow_redirects=False` When Testing Redirects**: `TestClient` follows redirects by default unless you pass `follow_redirects=False`.

---

## 7. Practice Exercises

1. **Add `Location` Header on `201 Created`**: Update `create_user` in Example 001 to inject `response: Response` and set `response.headers["Location"] = f"/users/{user.id}"`, then assert the header in `TestClient`.
2. **NDJSON Streaming Endpoint**: Add `GET /exports/sales.ndjson` to Example 003 that streams newline-delimited JSON (`application/x-ndjson`) objects one per line using `StreamingResponse`.
3. **Path Traversal Security Test**: Add a test in Example 003 verifying that requesting `/reports/..%2F..%2Fwindows%2Fwin.ini` (or any parent-directory escape) returns `404` and never leaks files outside `REPORTS_DIR`.

---

[← Previous: Chapter 003](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_English.md) | [Next: Chapter 005 — Error Handling and Validation Customization →](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_English.md)
