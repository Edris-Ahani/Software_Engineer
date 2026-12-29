use std::net::SocketAddr;

use axum::{
    Json, Router,
    body::Body,
    debug_handler,
    http::{HeaderMap, HeaderValue, Request, StatusCode, header},
    response::{Html, IntoResponse, Redirect, Response},
    routing::get,
};
use http_body_util::BodyExt;
use serde::Serialize;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tower::ServiceExt;

/// Standard JSON envelope implementing IntoResponse with an explicit status code.
struct ApiResponse<T: Serialize> {
    status: StatusCode,
    data: T,
}

impl<T: Serialize> ApiResponse<T> {
    fn ok(data: T) -> Self {
        Self {
            status: StatusCode::OK,
            data,
        }
    }

    fn created(data: T) -> Self {
        Self {
            status: StatusCode::CREATED,
            data,
        }
    }
}

impl<T: Serialize> IntoResponse for ApiResponse<T> {
    fn into_response(self) -> Response {
        let envelope = json!({
            "status": self.status.as_u16(),
            "data": self.data,
        });
        (
            self.status,
            [(header::CACHE_CONTROL, "no-store")],
            Json(envelope),
        )
            .into_response()
    }
}

#[debug_handler]
async fn tuple_response() -> (StatusCode, HeaderMap, Json<Value>) {
    let mut headers = HeaderMap::new();
    headers.insert("x-custom-version", HeaderValue::from_static("v2"));
    (
        StatusCode::ACCEPTED,
        headers,
        Json(json!({ "queued": true })),
    )
}

#[debug_handler]
async fn html_page() -> Html<&'static str> {
    Html("<!doctype html><h1>Axum 0.8 Responses</h1>")
}

#[debug_handler]
async fn legacy_redirect() -> Redirect {
    Redirect::permanent("/html")
}

#[debug_handler]
async fn envelope_ok() -> ApiResponse<Value> {
    ApiResponse::ok(json!({ "message": "all good" }))
}

#[debug_handler]
async fn envelope_created() -> ApiResponse<Value> {
    ApiResponse::created(json!({ "id": 101 }))
}

pub fn build_router() -> Router {
    Router::new()
        .route("/tuple", get(tuple_response))
        .route("/html", get(html_page))
        .route("/legacy", get(legacy_redirect))
        .route("/api/ok", get(envelope_ok))
        .route("/api/created", get(envelope_created))
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 004_responses_and_into_response: In-Process Self-Test ===");
    let app = build_router();

    // 1. Response tuple (StatusCode, HeaderMap, Json<T>)
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/tuple").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::ACCEPTED);
    assert_eq!(res.headers().get("x-custom-version").unwrap(), "v2");
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["queued"], true);
    println!("[PASS] GET /tuple -> 202 Accepted with custom header ({body})");

    // 2. Html response
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/html").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert!(
        res.headers()
            .get(header::CONTENT_TYPE)
            .unwrap()
            .to_str()?
            .starts_with("text/html")
    );
    let html = String::from_utf8(res.into_body().collect().await?.to_bytes().to_vec())?;
    assert!(html.contains("Axum 0.8 Responses"));
    println!("[PASS] GET /html -> 200 OK text/html");

    // 3. Redirect::permanent -> 308
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/legacy").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::PERMANENT_REDIRECT);
    assert_eq!(res.headers().get(header::LOCATION).unwrap(), "/html");
    println!("[PASS] GET /legacy -> 308 Permanent Redirect -> /html");

    // 4. Custom ApiResponse<T>
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/api/ok").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert_eq!(res.headers().get(header::CACHE_CONTROL).unwrap(), "no-store");
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["data"]["message"], "all good");
    println!("[PASS] GET /api/ok -> 200 OK ({body})");

    let res = app
        .oneshot(Request::builder().uri("/api/created").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::CREATED);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["status"], 201);
    assert_eq!(body["data"]["id"], 101);
    println!("[PASS] GET /api/created -> 201 Created ({body})");

    println!("All 004_responses_and_into_response checks passed.");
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
    async fn response_types_and_custom_into_response_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
