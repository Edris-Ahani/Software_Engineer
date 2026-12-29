use std::{
    net::SocketAddr,
    sync::{
        Arc,
        atomic::{AtomicBool, AtomicU64, Ordering},
    },
};

use axum::{
    Json, Router,
    body::Body,
    extract::{Request as AxumRequest, State},
    http::{HeaderName, HeaderValue, Request, StatusCode, header},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::get,
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tower::{ServiceBuilder, ServiceExt};
use tower_http::{
    request_id::{MakeRequestUuid, PropagateRequestIdLayer, SetRequestIdLayer},
    trace::TraceLayer,
};
use tracing_subscriber::{EnvFilter, fmt};

#[derive(Clone)]
struct MetricsState {
    http_requests_total: Arc<AtomicU64>,
    ready: Arc<AtomicBool>,
}

impl MetricsState {
    fn new() -> Self {
        Self {
            http_requests_total: Arc::new(AtomicU64::new(0)),
            ready: Arc::new(AtomicBool::new(true)),
        }
    }
}

async fn count_requests(
    State(state): State<MetricsState>,
    req: AxumRequest,
    next: Next,
) -> Response {
    state.http_requests_total.fetch_add(1, Ordering::Relaxed);
    next.run(req).await
}

async fn liveness() -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({ "status": "alive" })))
}

async fn readiness(State(state): State<MetricsState>) -> (StatusCode, Json<Value>) {
    if state.ready.load(Ordering::Acquire) {
        (StatusCode::OK, Json(json!({ "status": "ready" })))
    } else {
        (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(json!({ "status": "not_ready" })),
        )
    }
}

async fn metrics(State(state): State<MetricsState>) -> Response {
    let total = state.http_requests_total.load(Ordering::Relaxed);
    let body = format!(
        "# HELP http_requests_total Total number of HTTP requests processed.\n\
         # TYPE http_requests_total counter\n\
         http_requests_total {total}\n"
    );
    let mut res = (StatusCode::OK, body).into_response();
    res.headers_mut().insert(
        header::CONTENT_TYPE,
        HeaderValue::from_static("text/plain; version=0.0.4; charset=utf-8"),
    );
    res
}

async fn hello_traced() -> Json<Value> {
    tracing::info!("handling /api/hello request");
    Json(json!({ "ok": true }))
}

fn init_tracing() {
    let _ = fmt()
        .with_env_filter(EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info")))
        .json()
        .try_init();
}

pub fn build_router() -> Router {
    let state = MetricsState::new();
    let request_id_header = HeaderName::from_static("x-request-id");

    let layers = ServiceBuilder::new()
        .layer(SetRequestIdLayer::new(
            request_id_header.clone(),
            MakeRequestUuid,
        ))
        .layer(TraceLayer::new_for_http())
        .layer(PropagateRequestIdLayer::new(request_id_header));

    Router::new()
        .route("/health/live", get(liveness))
        .route("/health/ready", get(readiness))
        .route("/metrics", get(metrics))
        .route("/api/hello", get(hello_traced))
        .layer(middleware::from_fn_with_state(state.clone(), count_requests))
        .layer(layers)
        .with_state(state)
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    init_tracing();
    println!("=== 011_tracing_health_and_metrics: In-Process Self-Test ===");
    let app = build_router();

    // 1. Liveness probe generates and propagates x-request-id
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/health/live").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let generated_id = res
        .headers()
        .get("x-request-id")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("")
        .to_string();
    assert!(!generated_id.is_empty());
    println!("[PASS] GET /health/live -> 200 OK (x-request-id={generated_id})");

    // 2. Readiness probe preserves caller-supplied x-request-id
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/health/ready")
                .header("x-request-id", "trace-caller-123")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert_eq!(res.headers().get("x-request-id").unwrap(), "trace-caller-123");
    println!("[PASS] GET /health/ready -> 200 OK (propagated x-request-id=trace-caller-123)");

    // 3. Call /api/hello
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/api/hello").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    println!("[PASS] GET /api/hello -> 200 OK");

    // 4. Prometheus /metrics exposition shows counter >= 4 (including /metrics itself)
    let res = app
        .oneshot(Request::builder().uri("/metrics").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let text = String::from_utf8(res.into_body().collect().await?.to_bytes().to_vec())?;
    assert!(text.contains("# TYPE http_requests_total counter"));
    assert!(text.contains("http_requests_total 4"));
    println!("[PASS] GET /metrics -> 200 OK (http_requests_total=4)");

    println!("All 011_tracing_health_and_metrics checks passed.");
    Ok(())
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args().any(|arg| arg == "--serve") {
        init_tracing();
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
    async fn tracing_health_and_metrics_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
