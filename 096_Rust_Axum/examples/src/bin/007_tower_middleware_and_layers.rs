use std::{net::SocketAddr, time::Instant};

use axum::{
    Json, Router,
    body::Body,
    extract::Request as AxumRequest,
    http::{HeaderName, HeaderValue, Method, Request, StatusCode, header},
    middleware::{self, Next},
    response::Response,
    routing::{get, post},
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tower::{ServiceBuilder, ServiceExt};
use tower_http::{
    cors::{Any, CorsLayer},
    limit::RequestBodyLimitLayer,
    set_header::SetResponseHeaderLayer,
};

/// Middleware measuring handler latency and appending `x-response-time-ms`.
async fn timing_middleware(req: AxumRequest, next: Next) -> Response {
    let start = Instant::now();
    let mut response = next.run(req).await;
    let elapsed_ms = start.elapsed().as_millis();
    if let Ok(value) = HeaderValue::from_str(&elapsed_ms.to_string()) {
        response.headers_mut().insert("x-response-time-ms", value);
    }
    response
}

/// Route-only middleware demonstrating `route_layer` (runs only for matched routes, not 404).
async fn matched_route_marker(req: AxumRequest, next: Next) -> Response {
    let mut response = next.run(req).await;
    response
        .headers_mut()
        .insert("x-route-matched", HeaderValue::from_static("true"));
    response
}

/// Records execution order of outer vs inner layers inside response headers.
async fn trace_order_outer(mut req: AxumRequest, next: Next) -> Response {
    req.headers_mut()
        .insert("x-order", HeaderValue::from_static("outer"));
    let mut response = next.run(req).await;
    response
        .headers_mut()
        .insert("x-outer-ran", HeaderValue::from_static("1"));
    response
}

async fn trace_order_inner(mut req: AxumRequest, next: Next) -> Response {
    let previous = req
        .headers()
        .get("x-order")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("")
        .to_string();
    let combined = format!("{previous}->inner");
    if let Ok(val) = HeaderValue::from_str(&combined) {
        req.headers_mut().insert("x-order", val);
    }
    next.run(req).await
}

async fn inspect_order(req: AxumRequest) -> Json<Value> {
    let order = req
        .headers()
        .get("x-order")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("none");
    Json(json!({ "request_order": order }))
}

async fn upload_handler(body: String) -> Json<Value> {
    Json(json!({ "received_bytes": body.len() }))
}

pub fn build_router() -> Router {
    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods([Method::GET, Method::POST]);

    // ServiceBuilder runs layers top-to-bottom on requests, bottom-to-top on responses.
    let shared_layers = ServiceBuilder::new()
        .layer(SetResponseHeaderLayer::if_not_present(
            HeaderName::from_static("x-powered-by"),
            HeaderValue::from_static("axum-0.8"),
        ))
        .layer(cors)
        .layer(middleware::from_fn(timing_middleware))
        .layer(middleware::from_fn(trace_order_outer))
        .layer(middleware::from_fn(trace_order_inner))
        .layer(RequestBodyLimitLayer::new(64));

    Router::new()
        .route("/order", get(inspect_order))
        .route("/upload", post(upload_handler))
        // route_layer runs ONLY when a route matches (not on 404 fallback)
        .route_layer(middleware::from_fn(matched_route_marker))
        // layer wraps the entire router including 404 responses
        .layer(shared_layers)
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 007_tower_middleware_and_layers: In-Process Self-Test ===");
    let app = build_router();

    // 1. Verify ServiceBuilder layer order + route_layer + timing + CORS + static header
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/order")
                .header(header::ORIGIN, "https://example.com")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert_eq!(res.headers().get("x-powered-by").unwrap(), "axum-0.8");
    assert_eq!(res.headers().get("x-route-matched").unwrap(), "true");
    assert_eq!(res.headers().get("x-outer-ran").unwrap(), "1");
    assert!(res.headers().contains_key("x-response-time-ms"));
    assert_eq!(
        res.headers()
            .get(header::ACCESS_CONTROL_ALLOW_ORIGIN)
            .unwrap(),
        "*"
    );
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["request_order"], "outer->inner");
    println!("[PASS] GET /order -> 200 OK, order=outer->inner, timing & CORS present");

    // 2. Verify route_layer does NOT run on 404, while outer layer DOES run
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/missing").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::NOT_FOUND);
    assert!(!res.headers().contains_key("x-route-matched"));
    assert_eq!(res.headers().get("x-powered-by").unwrap(), "axum-0.8");
    println!("[PASS] GET /missing -> 404 (layer ran, route_layer skipped)");

    // 3. Verify RequestBodyLimitLayer enforces 64-byte payload cap -> 413
    let oversized = "x".repeat(128);
    let res = app
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/upload")
                .body(Body::from(oversized))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::PAYLOAD_TOO_LARGE);
    println!("[PASS] POST /upload (128 bytes > 64 limit) -> 413 Payload Too Large");

    println!("All 007_tower_middleware_and_layers checks passed.");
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
    async fn tower_middleware_and_layer_order_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
