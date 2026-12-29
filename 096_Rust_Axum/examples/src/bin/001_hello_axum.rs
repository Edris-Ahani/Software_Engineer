use std::net::SocketAddr;

use axum::{
    Json, Router,
    body::Body,
    http::{Request, StatusCode},
    routing::get,
};
use http_body_util::BodyExt;
use serde::{Deserialize, Serialize};
use tokio::net::TcpListener;
use tower::ServiceExt;

#[derive(Debug, Serialize, Deserialize, PartialEq, Eq)]
struct ServiceInfo {
    name: String,
    framework: String,
    version: String,
}

async fn root_handler() -> &'static str {
    "Hello from Axum 0.8!"
}

async fn health_handler() -> StatusCode {
    StatusCode::OK
}

async fn info_handler() -> Json<ServiceInfo> {
    Json(ServiceInfo {
        name: "axum-hello".to_string(),
        framework: "axum".to_string(),
        version: "0.8".to_string(),
    })
}

pub fn build_router() -> Router {
    Router::new()
        .route("/", get(root_handler))
        .route("/health", get(health_handler))
        .route("/info", get(info_handler))
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 001_hello_axum: In-Process Self-Test ===");
    let app = build_router();

    // 1. GET /
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body = String::from_utf8(res.into_body().collect().await?.to_bytes().to_vec())?;
    assert_eq!(body, "Hello from Axum 0.8!");
    println!("[PASS] GET / -> 200 OK ({body})");

    // 2. GET /health
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/health").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    println!("[PASS] GET /health -> 200 OK");

    // 3. GET /info
    let res = app
        .oneshot(Request::builder().uri("/info").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let content_type = res
        .headers()
        .get(axum::http::header::CONTENT_TYPE)
        .and_then(|v| v.to_str().ok())
        .unwrap_or("");
    assert!(content_type.starts_with("application/json"));
    let info: ServiceInfo = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(info.framework, "axum");
    assert_eq!(info.version, "0.8");
    println!("[PASS] GET /info -> 200 OK ({info:?})");

    println!("All 001_hello_axum checks passed.");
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
    async fn hello_endpoints_respond_correctly() {
        run_self_test().await.expect("self-test should pass");
    }
}
