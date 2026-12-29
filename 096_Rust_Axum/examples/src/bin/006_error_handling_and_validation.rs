use std::net::SocketAddr;

use axum::{
    Json, Router,
    body::Body,
    extract::{FromRequest, Path, Request as AxumRequest, rejection::JsonRejection},
    http::{HeaderValue, Method, Request, StatusCode, header},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use http_body_util::BodyExt;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use thiserror::Error;
use tokio::net::TcpListener;
use tower::ServiceExt;

/// Central application error serialized as RFC 7807 Problem Details.
#[derive(Debug, Error)]
enum AppError {
    #[error("resource not found: {0}")]
    NotFound(String),
    #[error("invalid JSON payload: {0}")]
    BadJson(String),
    #[error("validation failed")]
    Validation(Vec<FieldError>),
    #[error("internal server error")]
    Internal(String),
}

#[derive(Debug, Serialize)]
struct FieldError {
    field: String,
    message: String,
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, error_type, title, detail, errors) = match self {
            Self::NotFound(msg) => (
                StatusCode::NOT_FOUND,
                "https://example.com/probs/not-found",
                "Resource Not Found",
                msg,
                None,
            ),
            Self::BadJson(msg) => (
                StatusCode::BAD_REQUEST,
                "https://example.com/probs/invalid-json",
                "Invalid JSON Request",
                msg,
                None,
            ),
            Self::Validation(fields) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                "https://example.com/probs/validation-failed",
                "Validation Failed",
                "One or more fields failed validation".to_string(),
                Some(fields),
            ),
            Self::Internal(internal_msg) => {
                // Never expose internal details to clients; log them server-side instead.
                let _ = internal_msg;
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    "https://example.com/probs/internal",
                    "Internal Server Error",
                    "An unexpected error occurred".to_string(),
                    None,
                )
            }
        };

        let mut payload = json!({
            "type": error_type,
            "title": title,
            "status": status.as_u16(),
            "detail": detail,
        });

        if let Some(field_errors) = errors {
            payload["errors"] = json!(field_errors);
        }

        let mut response = (status, Json(payload)).into_response();
        response.headers_mut().insert(
            header::CONTENT_TYPE,
            HeaderValue::from_static("application/problem+json"),
        );
        response
    }
}

/// Custom Json extractor that converts Axum's JsonRejection into AppError (RFC 7807).
struct AppJson<T>(T);

impl<S, T> FromRequest<S> for AppJson<T>
where
    Json<T>: FromRequest<S, Rejection = JsonRejection>,
    S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request(req: AxumRequest, state: &S) -> Result<Self, Self::Rejection> {
        match Json::<T>::from_request(req, state).await {
            Ok(Json(value)) => Ok(Self(value)),
            Err(JsonRejection::JsonDataError(err)) => Err(AppError::Validation(vec![FieldError {
                field: "body".to_string(),
                message: err.body_text(),
            }])),
            Err(other) => Err(AppError::BadJson(other.body_text())),
        }
    }
}

#[derive(Debug, Deserialize)]
struct CreateUserRequest {
    username: String,
    age: u8,
}

impl CreateUserRequest {
    fn validate(&self) -> Result<(), AppError> {
        let mut errors = Vec::new();
        if self.username.trim().len() < 3 {
            errors.push(FieldError {
                field: "username".to_string(),
                message: "must be at least 3 characters".to_string(),
            });
        }
        if self.age < 13 {
            errors.push(FieldError {
                field: "age".to_string(),
                message: "must be at least 13".to_string(),
            });
        }
        if errors.is_empty() {
            Ok(())
        } else {
            Err(AppError::Validation(errors))
        }
    }
}

async fn create_user(
    AppJson(input): AppJson<CreateUserRequest>,
) -> Result<(StatusCode, Json<Value>), AppError> {
    input.validate()?;
    Ok((
        StatusCode::CREATED,
        Json(json!({ "username": input.username.trim(), "age": input.age })),
    ))
}

async fn get_user(Path(id): Path<u64>) -> Result<Json<Value>, AppError> {
    match id {
        1 => Ok(Json(json!({ "id": 1, "username": "alice" }))),
        999 => Err(AppError::Internal("simulated db socket dropped".to_string())),
        other => Err(AppError::NotFound(format!("User {other} does not exist"))),
    }
}

pub fn build_router() -> Router {
    Router::new()
        .route("/users", post(create_user))
        .route("/users/{id}", get(get_user))
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 006_error_handling_and_validation: In-Process Self-Test ===");
    let app = build_router();

    // 1. Valid user creation
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/users")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"username":"alice","age":28}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::CREATED);
    println!("[PASS] POST /users (valid) -> 201 Created");

    // 2. Domain validation error -> 422 application/problem+json
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/users")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"username":"a","age":10}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::UNPROCESSABLE_ENTITY);
    assert_eq!(
        res.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/problem+json"
    );
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["errors"].as_array().unwrap().len(), 2);
    println!("[PASS] POST /users (validation failed) -> 422 problem+json ({body})");

    // 3. Malformed JSON syntax -> 400 application/problem+json via AppJson
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/users")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from("{not-valid-json"))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::BAD_REQUEST);
    assert_eq!(
        res.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/problem+json"
    );
    println!("[PASS] POST /users (malformed JSON) -> 400 problem+json");

    // 4. Not found -> 404 problem+json
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/users/42").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::NOT_FOUND);
    assert_eq!(
        res.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/problem+json"
    );
    println!("[PASS] GET /users/42 -> 404 problem+json");

    // 5. Internal error masks sensitive server detail -> 500 problem+json
    let res = app
        .oneshot(Request::builder().uri("/users/999").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::INTERNAL_SERVER_ERROR);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert!(!body["detail"].as_str().unwrap().contains("socket"));
    println!("[PASS] GET /users/999 -> 500 problem+json (internal detail sanitized)");

    println!("All 006_error_handling_and_validation checks passed.");
    Ok(())
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args().any(|arg| arg == "--serve") {
        let addr = SocketAddr::from(([127, 0, 0, 1], 3000));
        let listener = TcpListener::bind(addr).await?;
        println!("Listening on http://{addr}");
        axum::serve(listener, build_router()).await?;
        return Ok(());
    }

    run_self_test().await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn rfc7807_errors_and_app_json_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
