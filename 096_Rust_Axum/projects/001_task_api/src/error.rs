use axum::{
    Json,
    extract::{FromRequest, Request, rejection::JsonRejection},
    http::{HeaderValue, StatusCode, header},
    response::{IntoResponse, Response},
};
use serde::Serialize;
use serde_json::json;
use thiserror::Error;

/// Individual field-level validation failure included in RFC 7807 `errors` arrays.
#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct FieldError {
    pub field: String,
    pub message: String,
}

impl FieldError {
    pub fn new(field: impl Into<String>, message: impl Into<String>) -> Self {
        Self {
            field: field.into(),
            message: message.into(),
        }
    }
}

/// Central application error type rendered as RFC 7807 `application/problem+json`.
#[derive(Debug, Error)]
pub enum AppError {
    #[error("authentication required: {0}")]
    Unauthorized(String),
    #[error("access forbidden: {0}")]
    Forbidden(String),
    #[error("resource not found: {0}")]
    NotFound(String),
    #[error("invalid JSON request: {0}")]
    BadJson(String),
    #[error("validation failed")]
    Validation(Vec<FieldError>),
    #[error("internal server error: {0}")]
    Internal(String),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, error_type, title, detail, errors) = match self {
            Self::Unauthorized(msg) => (
                StatusCode::UNAUTHORIZED,
                "https://task-api.example.com/probs/unauthorized",
                "Unauthorized",
                msg,
                None,
            ),
            Self::Forbidden(msg) => (
                StatusCode::FORBIDDEN,
                "https://task-api.example.com/probs/forbidden",
                "Forbidden",
                msg,
                None,
            ),
            Self::NotFound(msg) => (
                StatusCode::NOT_FOUND,
                "https://task-api.example.com/probs/not-found",
                "Not Found",
                msg,
                None,
            ),
            Self::BadJson(msg) => (
                StatusCode::BAD_REQUEST,
                "https://task-api.example.com/probs/bad-json",
                "Invalid JSON Request",
                msg,
                None,
            ),
            Self::Validation(fields) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                "https://task-api.example.com/probs/validation-failed",
                "Validation Failed",
                "One or more input fields are invalid".to_string(),
                Some(fields),
            ),
            Self::Internal(internal_msg) => {
                tracing::error!(error = %internal_msg, "internal application error");
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    "https://task-api.example.com/probs/internal",
                    "Internal Server Error",
                    "An unexpected internal error occurred".to_string(),
                    None,
                )
            }
        };

        let mut body = json!({
            "type": error_type,
            "title": title,
            "status": status.as_u16(),
            "detail": detail,
        });

        if let Some(field_errors) = errors {
            body["errors"] = json!(field_errors);
        }

        let mut response = (status, Json(body)).into_response();
        response.headers_mut().insert(
            header::CONTENT_TYPE,
            HeaderValue::from_static("application/problem+json"),
        );
        response
    }
}

/// Custom JSON extractor converting Axum `JsonRejection` variants into RFC 7807 `AppError`.
pub struct AppJson<T>(pub T);

impl<S, T> FromRequest<S> for AppJson<T>
where
    Json<T>: FromRequest<S, Rejection = JsonRejection>,
    S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request(req: Request, state: &S) -> Result<Self, Self::Rejection> {
        match Json::<T>::from_request(req, state).await {
            Ok(Json(value)) => Ok(Self(value)),
            Err(JsonRejection::JsonDataError(err)) => {
                Err(AppError::Validation(vec![FieldError::new(
                    "body",
                    err.body_text(),
                )]))
            }
            Err(other) => Err(AppError::BadJson(other.body_text())),
        }
    }
}
