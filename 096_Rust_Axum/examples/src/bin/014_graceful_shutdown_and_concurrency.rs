use std::{
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    sync::Arc,
};

use axum::{
    Json, Router,
    body::Body,
    extract::{Path, State},
    http::{Request, StatusCode},
    routing::get,
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tokio::{
    net::TcpListener,
    sync::{Semaphore, oneshot},
};
use tower::ServiceExt;

#[derive(Clone)]
struct ConcurrencyState {
    cpu_limiter: Arc<Semaphore>,
}

/// CPU-bound prime counting offloaded to Tokio's blocking thread pool + guarded by a Semaphore.
async fn count_primes_handler(
    State(state): State<ConcurrencyState>,
    Path(limit): Path<u32>,
) -> Result<Json<Value>, StatusCode> {
    let clamped = limit.min(50_000);
    let _permit = state
        .cpu_limiter
        .clone()
        .acquire_owned()
        .await
        .map_err(|_| StatusCode::SERVICE_UNAVAILABLE)?;

    let count = tokio::task::spawn_blocking(move || count_primes_up_to(clamped))
        .await
        .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;

    Ok(Json(json!({
        "limit": clamped,
        "primes_found": count,
        "available_permits": state.cpu_limiter.available_permits()
    })))
}

fn count_primes_up_to(limit: u32) -> u32 {
    let mut count = 0u32;
    for n in 2..=limit {
        let mut is_prime = true;
        let mut d = 2u32;
        while d * d <= n {
            if n % d == 0 {
                is_prime = false;
                break;
            }
            d += 1;
        }
        if is_prime {
            count += 1;
        }
    }
    count
}

async fn ready_handler() -> Json<Value> {
    Json(json!({ "status": "running" }))
}

pub fn build_router() -> Router {
    let state = ConcurrencyState {
        cpu_limiter: Arc::new(Semaphore::new(2)),
    };

    Router::new()
        .route("/ready", get(ready_handler))
        .route("/compute/primes/{limit}", get(count_primes_handler))
        .with_state(state)
}

async fn shutdown_signal() {
    let _ = tokio::signal::ctrl_c().await;
    println!("Shutdown signal received, draining in-flight connections...");
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 014_graceful_shutdown_and_concurrency: Self-Test ===");
    let app = build_router();

    // 1. Offloaded CPU-bound calculation with Semaphore permit control via oneshot
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/compute/primes/1000")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["primes_found"], 168);
    println!("[PASS] GET /compute/primes/1000 -> 200 OK (primes_found=168 via spawn_blocking)");

    // 2. Concurrent requests bounded by Semaphore(2)
    let mut tasks = Vec::new();
    for limit in [200u32, 300, 400, 500] {
        let router = app.clone();
        tasks.push(tokio::spawn(async move {
            let res = router
                .oneshot(
                    Request::builder()
                        .uri(format!("/compute/primes/{limit}"))
                        .body(Body::empty())
                        .expect("request"),
                )
                .await
                .expect("response");
            assert_eq!(res.status(), StatusCode::OK);
        }));
    }
    for handle in tasks {
        handle.await?;
    }
    println!("[PASS] 4 concurrent CPU tasks completed cleanly under Semaphore(2)");

    // 3. Real ephemeral axum::serve + graceful shutdown via oneshot signal
    let listener = TcpListener::bind("127.0.0.1:0").await?;
    let addr = listener.local_addr()?;
    let (shutdown_tx, shutdown_rx) = oneshot::channel::<()>();

    let server = tokio::spawn(async move {
        axum::serve(listener, build_router())
            .with_graceful_shutdown(async move {
                let _ = shutdown_rx.await;
            })
            .await
    });

    let raw_http = tokio::task::spawn_blocking(move || -> std::io::Result<String> {
        let mut stream = TcpStream::connect(addr)?;
        stream.write_all(
            format!("GET /ready HTTP/1.1\r\nHost: {addr}\r\nConnection: close\r\n\r\n").as_bytes(),
        )?;
        let mut out = String::new();
        stream.read_to_string(&mut out)?;
        Ok(out)
    })
    .await??;

    assert!(raw_http.starts_with("HTTP/1.1 200 OK"));
    assert!(raw_http.contains(r#""status":"running""#));

    // Trigger graceful shutdown and verify server task completes with Ok(())
    shutdown_tx
        .send(())
        .map_err(|_| "failed to deliver shutdown signal")?;
    server.await??;
    println!("[PASS] Ephemeral axum::serve on {addr} drained and shut down gracefully");

    println!("All 014_graceful_shutdown_and_concurrency checks passed.");
    Ok(())
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    if std::env::args().any(|arg| arg == "--serve") {
        let addr = SocketAddr::from(([127, 0, 0, 1], 3000));
        let listener = TcpListener::bind(addr).await?;
        println!("Listening on http://{addr} (press Ctrl+C for graceful shutdown)");
        axum::serve(listener, build_router())
            .with_graceful_shutdown(shutdown_signal())
            .await?;
        return Ok(());
    }

    run_self_test().await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn spawn_blocking_semaphore_and_graceful_shutdown_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
