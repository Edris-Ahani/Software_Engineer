use std::net::SocketAddr;

use axum::{
    Json, Router,
    body::Body,
    extract::{FromRequestParts, OptionalFromRequestParts, Path, Query, rejection::JsonRejection},
    http::{HeaderMap, Method, Request, StatusCode, request::Parts},
    routing::{get, post},
};
use http_body_util::BodyExt;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tower::ServiceExt;

/// Custom FromRequestParts extractor requiring a non-empty `x-client-id` header.
#[derive(Debug, Clone)]
struct ClientId(String);

impl<S> FromRequestParts<S> for ClientId
where
    S: Send + Sync,
{
    type Rejection = (StatusCode, Json<Value>);

    async fn from_request_parts(parts: &mut Parts, _state: &S) -> Result<Self, Self::Rejection> {
        let header_value = parts
            .headers
            .get("x-client-id")
            .and_then(|v| v.to_str().ok())
            .map(str::trim)
            .filter(|v| !v.is_empty());

        match header_value {
            Some(id) => Ok(Self(id.to_string())),
            None => Err((
                StatusCode::BAD_REQUEST,
                Json(json!({
                    "error": "missing_header",
                    "message": "The 'x-client-id' header is required"
                })),
            )),
        }
    }
}

/// Axum 0.8 requires `OptionalFromRequestParts` to extract `Option<ClientId>`.
impl<S> OptionalFromRequestParts<S> for ClientId
where
    S: Send + Sync,
{
    type Rejection = std::convert::Infallible;

    async fn from_request_parts(
        parts: &mut Parts,
        _state: &S,
    ) -> Result<Option<Self>, Self::Rejection> {
        let header_value = parts
            .headers
            .get("x-client-id")
            .and_then(|v| v.to_str().ok())
            .map(str::trim)
            .filter(|v| !v.is_empty())
            .map(|id| Self(id.to_string()));
        Ok(header_value)
    }
}

fn default_page() -> u32 {
    1
}

fn default_limit() -> u32 {
    20
}

#[derive(Debug, Deserialize)]
struct Pagination {
    #[serde(default = "default_page")]
    page: u32,
    #[serde(default = "default_limit")]
    limit: u32,
    tag: Option<String>,
}

#[derive(Debug, Deserialize, Serialize)]
struct OrderBody {
    sku: String,
    quantity: u32,
}

/// Demonstrates Path + Query (with defaults) + HeaderMap + custom ClientId + Json last.
async fn create_order(
    ClientId(client_id): ClientId,
    Path(tenant): Path<String>,
    Query(pagination): Query<Pagination>,
    headers: HeaderMap,
    Json(order): Json<OrderBody>,
) -> (StatusCode, Json<Value>) {
    let user_agent = headers
        .get(axum::http::header::USER_AGENT)
        .and_then(|v| v.to_str().ok())
        .unwrap_or("unknown");

    (
        StatusCode::CREATED,
        Json(json!({
            "client_id": client_id,
            "tenant": tenant,
            "page": pagination.page,
            "limit": pagination.limit,
            "tag": pagination.tag,
            "user_agent": user_agent,
            "order": order
        })),
    )
}

/// Demonstrates Option<T> and Result<T, E> wrappers around extractors.
async fn inspect_optional(
    maybe_client: Option<ClientId>,
    payload: Result<Json<OrderBody>, JsonRejection>,
) -> (StatusCode, Json<Value>) {
    let client = maybe_client.map(|c| c.0).unwrap_or_else(|| "anonymous".to_string());
    match payload {
        Ok(Json(order)) => (
            StatusCode::OK,
            Json(json!({ "client": client, "parsed": true, "sku": order.sku })),
        ),
        Err(rejection) => (
            StatusCode::UNPROCESSABLE_ENTITY,
            Json(json!({
                "client": client,
                "parsed": false,
                "reason": rejection.body_text()
            })),
        ),
    }
}

pub fn build_router() -> Router {
    Router::new()
        .route("/tenants/{tenant}/orders", post(create_order))
        .route("/inspect", post(inspect_optional))
        .route("/ping", get(|| async { "ok" }))
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 003_extractors_and_custom: In-Process Self-Test ===");
    let app = build_router();

    // 1. Valid request with custom extractor, Path, Query defaults, HeaderMap, Json
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/tenants/acme/orders?tag=priority")
                .header("x-client-id", "cli-9001")
                .header("user-agent", "axum-self-test/1.0")
                .header("content-type", "application/json")
                .body(Body::from(r#"{"sku":"BOOK-01","quantity":3}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::CREATED);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["client_id"], "cli-9001");
    assert_eq!(body["tenant"], "acme");
    assert_eq!(body["page"], 1);
    assert_eq!(body["limit"], 20);
    assert_eq!(body["tag"], "priority");
    assert_eq!(body["order"]["sku"], "BOOK-01");
    println!("[PASS] POST /tenants/acme/orders -> 201 Created ({body})");

    // 2. Missing custom ClientId header -> 400 Bad Request
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/tenants/acme/orders")
                .header("content-type", "application/json")
                .body(Body::from(r#"{"sku":"BOOK-01","quantity":1}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::BAD_REQUEST);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["error"], "missing_header");
    println!("[PASS] Missing x-client-id -> 400 Bad Request ({body})");

    // 3. Option<ClientId> (absent) + Result<Json<_>, JsonRejection> (invalid JSON) -> 422
    let res = app
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/inspect")
                .header("content-type", "application/json")
                .body(Body::from(r#"{"sku": 123}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::UNPROCESSABLE_ENTITY);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["client"], "anonymous");
    assert_eq!(body["parsed"], false);
    println!("[PASS] Option<ClientId> + Result<Json, JsonRejection> -> 422 ({body})");

    println!("All 003_extractors_and_custom checks passed.");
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
    async fn extractors_and_custom_from_request_parts_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
