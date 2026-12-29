# Chapter 011: Observability: Tracing, Logging, and Metrics

[Persian](011_Observability_Tracing_Logging_and_Metrics_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 010](../010_Streaming_SSE_WebSockets_and_Uploads/010_Streaming_SSE_WebSockets_and_Uploads_English.md) · [Next: Chapter 012](../012_Testing_Axum_Applications/012_Testing_Axum_Applications_English.md)

In async Rust, hundreds of requests interleave on the same OS thread. Plain `println!` or unstructured `log::info!` lines quickly turn into an unreadable soup where you cannot tell which SQL error belonged to which HTTP request. Rust's **`tracing`** ecosystem solves this with **structured, async-aware spans and events**. Combined with `tower-http`'s request ID propagation, Kubernetes-grade health probes, and Prometheus metrics, you gain complete visibility into every millisecond of production traffic.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Configure `tracing-subscriber` with `EnvFilter` to emit human-friendly logs in development and structured **JSON logs** in production.
2. Propagate a unique **`X-Request-ID`** across incoming requests, tracing spans, downstream calls, and HTTP responses using `tower-http`.
3. Use `#[tracing::instrument(skip(...))]` correctly without leaking secrets or bloating spans.
4. Distinguish **liveness (`/health/live`)** from **readiness (`/health/ready`)** probes for Kubernetes, Docker, and load balancers.
5. Instrument HTTP latency, request counters, and error rates in **Prometheus** format (`/metrics`) with bounded label cardinality, and wire **OpenTelemetry** distributed tracing.

---

## 1. Structured Logging with `tracing` and `tracing-subscriber`

Unlike traditional loggers, `tracing` separates **spans** (periods of time with structured key-value fields, like `http_request{request_id="...", method="POST"}`) from **events** (points in time emitted inside a span). Every `tracing::info!` or `tracing::error!` inside a handler or repository automatically inherits all fields of its enclosing span!

```rust
use tracing_subscriber::{EnvFilter, fmt, layer::SubscriberExt, util::SubscriberInitExt};

pub fn init_telemetry(json_output: bool) {
    let env_filter = EnvFilter::try_from_default_env()
        .unwrap_or_else(|_| EnvFilter::new("info,tower_http=debug,sqlx::query=warn"));

    let registry = tracing_subscriber::registry().with(env_filter);

    if json_output {
        // Production: machine-parsable JSON for Loki, Datadog, ELK, or CloudWatch
        registry
            .with(
                fmt::layer()
                    .json()
                    .with_current_span(true)
                    .with_span_list(true)
                    .with_target(true),
            )
            .init();
    } else {
        // Local development: readable colored output
        registry.with(fmt::layer().pretty()).init();
    }
}
```

### Safe Usage of `#[tracing::instrument]`

Annotating handlers and service functions with `#[tracing::instrument]` automatically enters a span on every `.await` poll and exits it when the future yields. **Always `skip` state, DB pools, passwords, and large payloads**:

```rust
use axum::extract::{Path, State};
use tracing::instrument;

#[instrument(
    name = "tasks.get_by_id",
    skip(state),
    fields(task_id = %id)
)]
pub async fn get_task(
    State(state): State<AppState>,
    Path(id): Path<uuid::Uuid>,
) -> Result<String, axum::http::StatusCode> {
    tracing::info!("loading task from repository");
    // Every nested async call inherits `task_id` AND the outer `request_id`!
    let _ = state;
    Ok(format!("task:{id}"))
}
```

---

## 2. `X-Request-ID` Correlation + `TraceLayer`

When a user reports a `500 Internal Server Error`, returning an `X-Request-ID` response header lets support or the frontend hand you one UUID that instantly retrieves every log line for that exact request.

Remember Tower's layer order (Chapter 007): **`SetRequestIdLayer` must wrap `TraceLayer`** so the ID already exists in request headers when `TraceLayer` constructs the span!

```rust
use axum::{
    Router,
    extract::MatchedPath,
    http::{HeaderName, Request},
};
use tower::ServiceBuilder;
use tower_http::{
    request_id::{MakeRequestUuid, PropagateRequestIdLayer, SetRequestIdLayer},
    trace::{DefaultOnResponse, TraceLayer},
};
use tracing::Level;

pub fn add_observability_layers(router: Router) -> Router {
    let request_id_header = HeaderName::from_static("x-request-id");

    let layers = ServiceBuilder::new()
        // 1. Generate UUID v4 if client did not already supply X-Request-ID
        .layer(SetRequestIdLayer::new(
            request_id_header.clone(),
            MakeRequestUuid,
        ))
        // 2. Open a structured tracing span containing method, matched route template, and request_id
        .layer(
            TraceLayer::new_for_http()
                .make_span_with(|req: &Request<_>| {
                    let matched_path = req
                        .extensions()
                        .get::<MatchedPath>()
                        .map(MatchedPath::as_str)
                        .unwrap_or("unmatched");
                    let request_id = req
                        .headers()
                        .get("x-request-id")
                        .and_then(|v| v.to_str().ok())
                        .unwrap_or("missing");

                    tracing::info_span!(
                        "http_request",
                        method = %req.method(),
                        matched_path = %matched_path,
                        request_id = %request_id,
                    )
                })
                .on_response(DefaultOnResponse::new().level(Level::INFO)),
        )
        // 3. Copy X-Request-ID onto the outgoing HTTP response
        .layer(PropagateRequestIdLayer::new(request_id_header));

    router.layer(layers)
}
```

> **Why log `MatchedPath` (`/api/v1/users/{id}`) instead of raw URI?** Raw URIs may contain sensitive query tokens (`?token=...`) and cause unbounded cardinality in metrics systems. Logging the matched route pattern protects both privacy and metric storage.

---

## 3. Liveness vs. Readiness Health Probes

Orchestrators (Kubernetes, Docker Compose, ECS, Coolify) rely on two distinct health checks—mixing them causes cascading outages!

| Probe | Endpoint | What It Checks | Failure Action |
| :--- | :--- | :--- | :--- |
| **Liveness** | `GET /health/live` | Process event loop is responsive (zero external I/O!) | Container is **killed and restarted** |
| **Readiness** | `GET /health/ready` | Critical dependencies (PostgreSQL `SELECT 1`, Redis `PING`) succeed within a short timeout (e.g., 1s), and server is not draining | Pod is **removed from load balancer** without restarting |

If `/health/live` checked PostgreSQL and PostgreSQL had a 5-second failover, Kubernetes would kill-loop every healthy API pod simultaneously! Keep `/health/live` purely in-process and put dependency checks in `/health/ready`:

```rust
use axum::{Json, extract::State, http::StatusCode, response::IntoResponse};
use serde_json::json;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

#[derive(Clone)]
pub struct HealthState {
    pub is_ready: Arc<AtomicBool>,
}

pub async fn liveness() -> impl IntoResponse {
    (StatusCode::OK, Json(json!({ "status": "alive" })))
}

pub async fn readiness(State(health): State<HealthState>) -> impl IntoResponse {
    if health.is_ready.load(Ordering::Acquire) {
        (StatusCode::OK, Json(json!({ "status": "ready" })))
    } else {
        (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(json!({ "status": "not_ready" })),
        )
    }
}
```

---

## 4. Prometheus Metrics & OpenTelemetry

### Prometheus Metrics Middleware

Use the `metrics` + `metrics-exporter-prometheus` crates (or lightweight `AtomicU64` counters for minimal setups) to track the **RED** golden signals: **Rate** (requests/sec), **Errors** (5xx count), and **Duration** (latency histogram).

```rust
use axum::{
    extract::{MatchedPath, Request},
    middleware::Next,
    response::Response,
};
use std::time::Instant;

pub async fn track_http_metrics(req: Request, next: Next) -> Response {
    let start = Instant::now();
    let method = req.method().as_str().to_owned();
    let path = req
        .extensions()
        .get::<MatchedPath>()
        .map(|p| p.as_str().to_owned())
        .unwrap_or_else(|| "unmatched".to_owned());

    let response = next.run(req).await;
    let status = response.status().as_u16().to_string();
    let elapsed_secs = start.elapsed().as_secs_f64();

    // Example with `metrics` facade crate:
    // metrics::counter!("http_requests_total", "method" => method.clone(), "path" => path.clone(), "status" => status).increment(1);
    // metrics::histogram!("http_request_duration_seconds", "method" => method, "path" => path).record(elapsed_secs);

    tracing::debug!(%method, %path, %status, elapsed_secs, "recorded http metrics");
    response
}
```

> **Security Tip:** Expose `/metrics` only on an internal admin port (e.g. `127.0.0.1:9090` or private VPC interface), never directly to the public internet, because Prometheus metrics reveal internal route topology and error spikes.

### Distributed Tracing with OpenTelemetry

Because `tracing` uses a layered subscriber architecture, adding distributed tracing (Jaeger, Tempo, Honeycomb, Datadog) requires zero changes to your handlers: simply attach `tracing_opentelemetry::layer().with_tracer(otel_tracer)` to `tracing_subscriber::registry()` and propagate W3C `traceparent` headers across outbound `reqwest` calls.

---

## Runnable Example

Inspect and run the chapter's executable example: [011_tracing_health_and_metrics.rs](../examples/src/bin/011_tracing_health_and_metrics.rs).

This example demonstrates:
- Structured `tracing` spans with `X-Request-ID` generation and response propagation.
- Distinct `/health/live` and `/health/ready` probe endpoints.
- Live Prometheus-compatible text exposition at `/metrics` tracking total requests, status buckets, and in-flight requests.

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics
cmd /c cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics -- --serve
```

### Linux / macOS

```bash
cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics
cargo run --package axum-handbook-examples --bin 011_tracing_health_and_metrics -- --serve
```

---

## Common Mistakes & Pitfalls

1. **High-Cardinality Metric Labels:** Putting raw URL paths (`/users/550e8400-e29b-...`), `user_id`, or `request_id` into Prometheus labels explodes time-series memory and crashes Prometheus. Always label metrics with `MatchedPath` (`/users/{id}`), HTTP method, and status code class.
2. **Putting `TraceLayer` outside `SetRequestIdLayer`:** If `TraceLayer` runs before `SetRequestIdLayer`, `req.headers().get("x-request-id")` is always `None` inside `make_span_with`.
3. **Logging Secrets via `#[instrument]`:** Forgetting `skip(payload)` on a login handler logs the plaintext password in `Debug` format! Always `skip` sensitive parameters and wrap secrets in a custom type whose `Debug` impl prints `"[REDACTED]"`.
4. **Blocking Health Checks on `/health/live`:** Querying external services from liveness probes turns a transient downstream hiccup into a full cluster restart storm.
5. **Forgetting to Initialize a Subscriber:** Calling `tracing::info!` without initializing `tracing_subscriber` silently drops every log event.

---

## Mini Practice Exercises

1. **Slow-Request Warning Middleware:** Write an Axum `middleware::from_fn` layer that measures handler latency and emits `tracing::warn!` (with `elapsed_ms`, `method`, and `matched_path`) whenever a request takes longer than 250 ms.
2. **Readiness Drain Toggle:** Add an internal state flag `draining: Arc<AtomicBool>` that flips to `true` when shutdown starts so `/health/ready` immediately returns `503 Service Unavailable` while `/health/live` keeps returning `200 OK` during graceful drain.
3. **Custom JSON Field Enrichment:** Extend `make_span_with` to capture the `User-Agent` header (truncated to 64 bytes) and `x-forwarded-for` into the `http_request` span.
