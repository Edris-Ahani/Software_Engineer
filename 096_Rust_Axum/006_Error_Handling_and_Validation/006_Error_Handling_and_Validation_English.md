# Chapter 006: Error Handling and Validation

[Persian](006_Error_Handling_and_Validation_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 005: State Management and Dependency Injection](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_English.md) · [Next: Chapter 007 — Tower Middleware and Layers →](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Design a centralized **`AppError`** enum with **`thiserror`** that cleanly maps domain, validation, and infrastructure errors into HTTP responses via **`IntoResponse`**.
2. Implement **RFC 7807 / RFC 9457 (`application/problem+json`)** error payloads with field-level validation details while keeping internal errors strictly sanitized.
3. Wrap Axum's built-in `Json<T>` into a custom **`AppJson<T>`** / **`ValidatedJson<T>`** extractor so even JSON syntax/type rejections return consistent `application/problem+json` responses.
4. Combine **Parse, Don't Validate** domain newtypes with declarative payload validation to prevent invalid states from ever reaching your business logic.

---

## 1. Why Default Axum Rejections Are Not Enough for Production

Out of the box, Axum's built-in extractors (`Json<T>`, `Path<T>`, `Query<T>`) return **`text/plain`** error bodies when deserialization fails (for example, `Failed to deserialize the JSON body into the target type: missing field 'email'`).

In a production API consumed by mobile apps, SPAs, or partner services:
- Every error — whether a malformed JSON body, a missing field, a domain conflict (`409`), or an internal database failure (`500`) — must follow **one predictable JSON contract**.
- Internal infrastructure errors (`sqlx::Error`, I/O errors, panics) must **never** leak SQL table names, stack traces, or credentials to clients, while still logging full structured diagnostics on the server.

---

## 2. RFC 7807 (`application/problem+json`) Error Contract

**RFC 7807** (updated by RFC 9457) is the industry standard for HTTP API error payloads:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation Failed",
  "status": 422,
  "detail": "One or more request fields failed validation.",
  "errors": [
    { "field": "email", "message": "must be a valid email address" },
    { "field": "age", "message": "must be between 13 and 120" }
  ]
}
```

With response header: `Content-Type: application/problem+json`.

---

## 3. Centralized `AppError` with `thiserror` and `IntoResponse`

Define one authoritative error enum for your HTTP boundary layer using `thiserror::Error`:

```rust
use axum::{
    Json,
    extract::rejection::JsonRejection,
    http::{HeaderValue, StatusCode, header},
    response::{IntoResponse, Response},
};
use serde::Serialize;
use thiserror::Error;

#[derive(Debug, Clone, Serialize)]
pub struct FieldViolation {
    pub field: String,
    pub message: String,
}

#[derive(Debug, Serialize)]
pub struct ProblemDetails {
    #[serde(rename = "type")]
    pub problem_type: &'static str,
    pub title: &'static str,
    pub status: u16,
    pub detail: String,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub errors: Vec<FieldViolation>,
}

#[derive(Debug, Error)]
pub enum AppError {
    #[error("resource not found: {0}")]
    NotFound(String),

    #[error("conflict: {0}")]
    Conflict(String),

    #[error("invalid JSON payload")]
    InvalidJson(#[from] JsonRejection),

    #[error("validation failed")]
    Validation(Vec<FieldViolation>),

    #[error("unauthorized")]
    Unauthorized,

    /// Internal unexpected failure: logged server-side, NEVER leaked to client.
    #[error("internal server error")]
    Internal(#[source] Box<dyn std::error::Error + Send + Sync>),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, problem_type, title, detail, errors) = match self {
            Self::NotFound(msg) => (
                StatusCode::NOT_FOUND,
                "https://api.example.com/problems/not-found",
                "Resource Not Found",
                msg,
                vec![],
            ),
            Self::Conflict(msg) => (
                StatusCode::CONFLICT,
                "https://api.example.com/problems/conflict",
                "Resource Conflict",
                msg,
                vec![],
            ),
            Self::InvalidJson(rejection) => (
                rejection.status(),
                "https://api.example.com/problems/invalid-json",
                "Invalid JSON Payload",
                rejection.body_text(),
                vec![],
            ),
            Self::Validation(violations) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                "https://api.example.com/problems/validation-error",
                "Validation Failed",
                "One or more fields failed validation.".to_owned(),
                violations,
            ),
            Self::Unauthorized => (
                StatusCode::UNAUTHORIZED,
                "https://api.example.com/problems/unauthorized",
                "Unauthorized",
                "Authentication credentials are missing or invalid.".to_owned(),
                vec![],
            ),
            Self::Internal(err) => {
                // In production, emit with `tracing::error!(error = %err, "unhandled internal error")`
                eprintln!("[INTERNAL ERROR] {err}");
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    "https://api.example.com/problems/internal-error",
                    "Internal Server Error",
                    "An unexpected internal error occurred.".to_owned(),
                    vec![],
                )
            }
        };

        let body = ProblemDetails {
            problem_type,
            title,
            status: status.as_u16(),
            detail,
            errors,
        };

        let mut response = (status, Json(body)).into_response();
        response.headers_mut().insert(
            header::CONTENT_TYPE,
            HeaderValue::from_static("application/problem+json"),
        );
        response
    }
}
```

With `AppError` implementing `IntoResponse`, handlers can use the idiomatic `?` operator everywhere:

```rust
async fn get_invoice(id: u64) -> Result<Json<serde_json::Value>, AppError> {
    if id == 0 {
        return Err(AppError::NotFound(format!("Invoice {id} does not exist")));
    }
    Ok(Json(serde_json::json!({ "id": id, "status": "paid" })))
}
```

---

## 4. Custom `ValidatedJson<T>` Extractor (Intercepting JSON Rejections + Running Validation)

Instead of calling `.validate()` manually at the top of every handler and letting raw `axum::Json` emit plain-text rejections, combine both into a single **Axum 0.8 `FromRequest` extractor**:

```rust
use axum::{
    Json,
    extract::{FromRequest, Request},
};
use serde::de::DeserializeOwned;

pub trait Validatable {
    fn validate(&self) -> Result<(), Vec<FieldViolation>>;
}

pub struct ValidatedJson<T>(pub T);

impl<T, S> FromRequest<S> for ValidatedJson<T>
where
    T: DeserializeOwned + Validatable,
    S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request(req: Request, state: &S) -> Result<Self, Self::Rejection> {
        // 1. Delegate JSON parsing to Axum's Json<T>; map JsonRejection -> AppError::InvalidJson
        let Json(value) = Json::<T>::from_request(req, state).await?;

        // 2. Run domain/input validation; map violations -> AppError::Validation (422)
        value.validate().map_err(AppError::Validation)?;

        Ok(Self(value))
    }
}
```

Now look how clean your handler becomes:

```rust
use serde::Deserialize;

#[derive(Deserialize)]
pub struct RegisterUserRequest {
    pub email: String,
    pub password: String,
    pub age: u8,
}

impl Validatable for RegisterUserRequest {
    fn validate(&self) -> Result<(), Vec<FieldViolation>> {
        let mut violations = Vec::new();

        if !self.email.contains('@') || self.email.trim().len() < 5 {
            violations.push(FieldViolation {
                field: "email".to_owned(),
                message: "must be a valid email address".to_owned(),
            });
        }
        if self.password.len() < 12 {
            violations.push(FieldViolation {
                field: "password".to_owned(),
                message: "must be at least 12 characters long".to_owned(),
            });
        }
        if !(13..=120).contains(&self.age) {
            violations.push(FieldViolation {
                field: "age".to_owned(),
                message: "must be between 13 and 120".to_owned(),
            });
        }

        if violations.is_empty() {
            Ok(())
        } else {
            Err(violations)
        }
    }
}

pub async fn register_user(
    ValidatedJson(payload): ValidatedJson<RegisterUserRequest>,
) -> Result<(StatusCode, Json<serde_json::Value>), AppError> {
    // Guaranteed valid JSON AND valid business constraints before line 1 executes!
    Ok((
        StatusCode::CREATED,
        Json(serde_json::json!({ "registered_email": payload.email })),
    ))
}
```

> **Production Crates:** For large DTO surfaces, you can pair `ValidatedJson<T>` with the [`validator`](https://crates.io/crates/validator) or [`garde`](https://crates.io/crates/garde) crate so structs simply declare `#[derive(Validate)]` with `#[validate(email)]`, `#[validate(length(min = 12))]`, and `#[validate(range(min = 13, max = 120))]`.

---

## 5. "Parse, Don't Validate" with Domain Newtypes

Validation on raw `String`s checks constraints at the boundary, but once inside your domain layer, a `String` could still be passed in the wrong position (`send_email(user_id, email)` swapped by mistake). Combine boundary validation with **validated newtypes**:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EmailAddress(String);

impl EmailAddress {
    pub fn parse(raw: &str) -> Result<Self, FieldViolation> {
        let normalized = raw.trim().to_ascii_lowercase();
        let is_valid = normalized.len() >= 5
            && normalized.contains('@')
            && !normalized.starts_with('@')
            && !normalized.ends_with('@');

        if is_valid {
            Ok(Self(normalized))
        } else {
            Err(FieldViolation {
                field: "email".to_owned(),
                message: "must be a valid email address".to_owned(),
            })
        }
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}
```

Any service method accepting `email: EmailAddress` is **guaranteed by the compiler** to receive a trimmed, lowercased, validated email address!

---

## 6. Runnable Example

The companion example demonstrates `AppError` emitting RFC 7807 `application/problem+json`, custom `ValidatedJson<T>` intercepting both malformed JSON (`400`/`422`) and field-level validation failures (`422`), `404`/`409` domain errors, and sanitized `500` internal errors.

- **Source File:** [006_error_handling_and_validation.rs](../examples/src/bin/006_error_handling_and_validation.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 006: Error Handling (RFC 7807) & Validation ===
POST /users (valid)             -> 201 Created
POST /users (malformed json)    -> 400 Bad Request | content-type: application/problem+json
POST /users (validation errors) -> 422 Unprocessable Entity | content-type: application/problem+json
GET  /users/999                 -> 404 Not Found | content-type: application/problem+json
GET  /boom                      -> 500 Internal Server Error (sanitized, no leak)
All Chapter 006 self-tests passed!
```

---

## 7. Common Mistakes & Pitfalls

1. **Using `anyhow::Error` directly as your HTTP error type without separating 4xx vs 5xx:**
   - **Symptom:** Everything turns into a `500 Internal Server Error`, breaking REST semantics and client retry logic.
   - **Fix:** Use a typed `AppError` enum (with `thiserror`) for known 4xx domain/client errors, and wrap unexpected 5xx causes in `AppError::Internal(#[source] ...)`.
2. **Returning `400 Bad Request` vs `422 Unprocessable Entity` inconsistently:**
   - **Fix:** Use `400` for syntactically broken JSON/headers, `415` for wrong `Content-Type`, and `422` for syntactically valid JSON that fails semantic/business validation rules.
3. **Leaving `axum::Json` directly in handlers alongside `AppError`:**
   - **Symptom:** Business errors return `application/problem+json`, while bad JSON syntax still returns plain text!
   - **Fix:** Standardize all handlers on `AppJson<T>` or `ValidatedJson<T>`.
4. **Calling `.unwrap()` or `.expect()` on user input inside handlers:**
   - **Symptom:** Panics abort the task (and without `CatchPanicLayer`, drop the TCP connection abruptly without a proper HTTP response).
   - **Fix:** Never unwrap user-controlled inputs; propagate errors with `?` into `AppError`.

---

## 8. Practice Exercises

1. **`AppPath<T>` Wrapper:** Build a custom `FromRequestParts` extractor `AppPath<T>` that wraps `axum::extract::Path<T>` and converts `PathRejection` into an RFC 7807 `400 Bad Request` `AppError`.
2. **Custom `AppQuery<T>` with Validation:** Create `ValidatedQuery<T>` that parses `Query<T>`, runs `Validatable::validate`, and returns RFC 7807 `422` errors when `page == 0` or `limit > 100`.
3. **Correlation ID in Problem Details:** Extend `ProblemDetails` with an `instance: Option<String>` field populated from the incoming `X-Request-ID` header (or request path) so support teams can correlate user-reported errors directly with server logs.

---

[← Chapter 005](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 007 — Tower Middleware and Layers →](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_English.md)
