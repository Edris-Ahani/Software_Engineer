# Chapter 014: Performance, Graceful Shutdown, and Production Deployment

[Persian](014_Performance_Graceful_Shutdown_and_Deployment_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 013](../013_OpenAPI_Swagger_and_Clean_Architecture/013_OpenAPI_Swagger_and_Clean_Architecture_English.md) · [Next: Chapter 015](../015_Capstone_Project_Production_Task_API/015_Capstone_Project_Production_Task_API_English.md)

Rust and Axum give you extraordinary raw throughput out of the box—tens of thousands of requests per second with single-digit millisecond P99 latency and ~15–40 MB RAM footprints. Yet shipping an Axum service reliably to production requires mastering four operational disciplines: **async concurrency discipline** (never stalling Tokio workers), **zero-downtime graceful shutdown** (`SIGINT` + `SIGTERM`), **optimized release binaries & `cargo-chef` multi-stage Docker images**, and **battle-tested reverse proxy deployment** behind **Nginx, Traefik, or Coolify**.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Avoid the #1 async Rust performance killer: blocking Tokio worker threads or holding lock guards across `.await` points.
2. Implement cross-platform **Graceful Shutdown** (`SIGINT` + `SIGTERM`) using `axum::serve(...).with_graceful_shutdown(...)` alongside readiness draining and DB pool teardown.
3. Configure an optimal **`[profile.release]`** (`lto = "thin"`, `codegen-units = 1`, `strip = true`) and understand size vs. compile-time trade-offs.
4. Build fast, minimal, non-root **multi-stage Docker images** using **`cargo-chef`** so dependency layers stay cached across builds.
5. Deploy an Axum 0.8 API securely behind **Nginx**, **Traefik**, and **Coolify** with zero-downtime healthchecks, TLS, WebSockets, and SSE support.

---

## 1. Async Concurrency & Performance Discipline

### Rule 1: Never Hold Lock Guards Across `.await`

Holding a `std::sync::MutexGuard` across an `.await` will not even compile if the future must be `Send` (which Axum handlers require!). Even with `tokio::sync::RwLock`, holding a write guard while executing a network/DB `.await` serializes every concurrent request behind that I/O call:

```rust
use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;

// GOOD: minimize critical section — clone needed value and drop guard BEFORE `.await`
pub async fn lookup_and_fetch(
    cache: &Arc<RwLock<HashMap<String, String>>>,
    key: &str,
) -> Option<String> {
    let cached_url = {
        let guard = cache.read().await;
        guard.get(key).cloned()
    }; // <-- RwLockReadGuard is dropped immediately here!

    if let Some(url) = cached_url {
        tokio::time::sleep(std::time::Duration::from_millis(5)).await; // simulated I/O
        return Some(url);
    }
    None
}
```

### Rule 2: Offload CPU-Bound Work to `spawn_blocking` (or Rayon)

As a rule of thumb in Tokio, **never execute more than ~100 microseconds of synchronous CPU work** without yielding or offloading. Argon2id hashing, image resizing, PDF rendering, Brotli compression of large buffers, and heavy JSON/CSV parsing belong inside `tokio::task::spawn_blocking` (or a dedicated `rayon` thread pool for parallel data crunching).

### Rule 3: Bound Concurrency & Connections

Protect downstream databases from traffic spikes with Tower's `ConcurrencyLimitLayer` / `BufferLayer` (or `tokio::sync::Semaphore`) and match your `PgPool` `max_connections` to your Postgres server budget (typically `10–30` per API replica, never `500` per pod!).

### Rule 4: Allocator & Socket Tuning

- On Linux containers using `glibc` or `musl`, switching the global allocator to **`mimalloc`** or **`tikv-jemallocator`** often reduces tail latency and heap fragmentation by 15–35% under concurrent JSON workloads (especially critical on `musl`, whose default allocator has global lock contention!).
- Keep HTTP/1.1 keep-alive enabled and avoid creating a new `reqwest::Client` per request—construct one shared `reqwest::Client` in `AppState` so TLS sessions and connection pools are reused.

---

## 2. Production Graceful Shutdown (`SIGINT` + `SIGTERM`)

During a rolling deployment (Kubernetes, Docker, Coolify), the orchestrator sends **`SIGTERM`** (and locally you press `Ctrl+C` -> **`SIGINT`**). If your process exits immediately, in-flight HTTP requests and DB transactions abort mid-flight, causing 502 Bad Gateway errors for users.

With `axum::serve(...).with_graceful_shutdown(...)`, Axum stops accepting new TCP connections, marks readiness as `503` (so load balancers stop routing traffic), waits for all active requests to finish, and then cleanly closes DB pools and flushes telemetry:

```rust
use axum::Router;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;
use tokio::net::TcpListener;
use tokio::signal;

pub async fn serve_with_graceful_shutdown(
    listener: TcpListener,
    app: Router,
    is_ready: Arc<AtomicBool>,
) -> std::io::Result<()> {
    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal(is_ready))
        .await
}

async fn shutdown_signal(is_ready: Arc<AtomicBool>) {
    let ctrl_c = async {
        signal::ctrl_c()
            .await
            .expect("failed to install Ctrl+C signal handler");
    };

    #[cfg(unix)]
    let terminate = async {
        signal::unix::signal(signal::unix::SignalKind::terminate())
            .expect("failed to install SIGTERM signal handler")
            .recv()
            .await;
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => tracing::info!("received SIGINT (Ctrl+C); initiating graceful shutdown"),
        _ = terminate => tracing::info!("received SIGTERM; initiating graceful shutdown"),
    }

    // Flip readiness probe to 503 immediately so upstream proxies stop routing new traffic
    is_ready.store(false, Ordering::Release);

    // Optional short grace delay in Kubernetes so kube-proxy/ingress endpoints propagate
    tokio::time::sleep(Duration::from_millis(500)).await;
}
```

After `axum::serve(...).await` returns, close database pools (`pool.close().await`) and flush OpenTelemetry spans before `main()` exits!

---

## 3. Production Release Profile (`Cargo.toml`)

Always compile production binaries with `cargo build --release` and tune `[profile.release]` in the workspace root `Cargo.toml`:

```toml
[profile.release]
opt-level = 3          # Maximum runtime speed
lto = "thin"           # Cross-crate Link-Time Optimization with much faster builds than "fat"
codegen-units = 1      # Maximize LLVM inlining and optimization across the binary
strip = true           # Strip debug symbols to shrink container image size dramatically
panic = "abort"        # Smaller binary & zero unwinding overhead (note: disables CatchPanicLayer unwinding!)
```

> **Important Trade-off (`panic = "abort"` vs. `CatchPanicLayer`):** If you use `tower_http::catch_panic::CatchPanicLayer` to convert accidental handler panics into HTTP `500` responses without crashing the whole server process, **keep the default `panic = "unwind"`** instead of `panic = "abort"`. Use `lto = "thin"`, `codegen-units = 1`, and `strip = true` in all cases.

---

## 4. Multi-Stage Dockerfile with `cargo-chef`

A naive Rust Dockerfile recompiles all 250 crates from scratch every time you edit a single line of `src/main.rs` (taking 5–10 minutes per deploy!). **`cargo-chef`** solves Docker layer caching by generating a dependency recipe (`recipe.json`) first, compiling dependencies in a cached layer, and only recompiling your own code on subsequent deploys (often < 20 seconds):

```dockerfile
# syntax=docker/dockerfile:1

# --- Stage 1: Compute dependency recipe ---
FROM lukemathwalker/cargo-chef:latest-rust-1.85-bookworm AS chef
WORKDIR /app

FROM chef AS planner
COPY . .
RUN cargo chef prepare --recipe-path recipe.json

# --- Stage 2: Build and cache third-party dependencies, then compile app ---
FROM chef AS builder
COPY --from=planner /app/recipe.json recipe.json
# Cached unless Cargo.toml / Cargo.lock changes!
RUN cargo chef cook --release --recipe-path recipe.json

COPY . .
RUN cargo build --release --bin task-api

# --- Stage 3: Minimal, hardened non-root runtime image (~80 MB) ---
FROM debian:bookworm-slim AS runtime
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --no-create-home appuser

COPY --from=builder /app/target/release/task-api /usr/local/bin/task-api

USER appuser
ENV RUST_LOG=info,tower_http=info
ENV BIND_ADDR=0.0.0.0:8080
EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8080/health/ready || exit 1

ENTRYPOINT ["/usr/local/bin/task-api"]
```

> **Note on `ca-certificates`:** Always install `ca-certificates` in your runtime stage if your Axum backend makes outbound HTTPS calls (OAuth, Stripe, S3, webhooks) using `rustls-native-certs` or `native-tls`.

---

## 5. Deploying Behind Nginx, Traefik, and Coolify

Never expose raw HTTP directly to the public internet without TLS termination. In production, terminate TLS at a reverse proxy and forward traffic over loopback or a private Docker network to Axum (`0.0.0.0:8080`).

### Option A: Nginx Reverse Proxy (HTTP + WebSockets + SSE)

```nginx
upstream axum_backend {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    ssl_certificate     /etc/letsencrypt/live/api.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.example.com/privkey.pem;

    client_max_body_size 10m;

    location / {
        proxy_pass http://axum_backend;
        proxy_http_version 1.1;

        # Preserve client metadata for logging & rate limiting
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Enable WebSocket upgrades
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";

        # Critical for SSE real-time streaming (disable proxy buffering)
        proxy_buffering off;
        proxy_read_timeout 300s;
    }
}
```

### Option B: Traefik (Docker Compose Labels with Automatic Let's Encrypt)

```yaml
services:
  api:
    build: .
    restart: unless-stopped
    stop_grace_period: 30s
    environment:
      BIND_ADDR: "0.0.0.0:8080"
      RUST_LOG: "info,tower_http=info"
      DATABASE_URL: "${DATABASE_URL}"
      JWT_SECRET: "${JWT_SECRET}"
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.task-api.rule=Host(`api.example.com`)"
      - "traefik.http.routers.task-api.entrypoints=websecure"
      - "traefik.http.routers.task-api.tls.certresolver=letsencrypt"
      - "traefik.http.services.task-api.loadbalancer.server.port=8080"
      - "traefik.http.services.task-api.loadbalancer.healthcheck.path=/health/ready"
      - "traefik.http.services.task-api.loadbalancer.healthcheck.interval=10s"
      # Flush immediately for SSE streaming
      - "traefik.http.services.task-api.loadbalancer.responseforwarding.flushinterval=1ms"
```

### Option C: Coolify Zero-Downtime Deployment Checklist

Coolify natively uses Traefik under the hood and builds directly from your `Dockerfile`:
1. Select **Build Pack: Dockerfile** and point to your multi-stage `cargo-chef` `Dockerfile`.
2. Set **Ports Exposes** to `8080` and bind Axum to `0.0.0.0:8080` (never `127.0.0.1:8080` inside Docker, or Traefik cannot reach the container!).
3. Configure **Healthcheck**: Path `/health/ready`, Port `8080`, Interval `10s`, Return Code `200`. When enabled, Coolify spins up the new container, waits until `/health/ready` returns `200 OK`, switches Traefik routing atomically, and sends `SIGTERM` to the old container so your graceful shutdown drains in-flight requests cleanly!
4. Inject `DATABASE_URL`, `JWT_SECRET`, and `RUST_LOG` via Coolify's **Environment Variables** UI (mark secrets as runtime-only so they are never baked into image layers).

---

## Runnable Example

Inspect and run the chapter's executable example: [014_graceful_shutdown_and_concurrency.rs](../examples/src/bin/014_graceful_shutdown_and_concurrency.rs).

This example demonstrates:
- Offloading CPU-bound computation with `tokio::task::spawn_blocking`.
- Concurrency limiting (`tower::limit::ConcurrencyLimitLayer` / `Semaphore`) and lock-free atomic counters.
- Live `axum::serve(...).with_graceful_shutdown(...)` firing cleanly on a programmatic shutdown trigger (and `SIGINT`/`SIGTERM` in `--serve` mode) while finishing in-flight requests.

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency
cmd /c cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency -- --serve
```

### Linux / macOS

```bash
cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency
cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency -- --serve
```

---

## Common Mistakes & Pitfalls

1. **Binding to `127.0.0.1:8080` inside Docker:** Loopback inside a container is unreachable from Traefik/Nginx/host port publishing! Always bind `0.0.0.0:8080` in containers (controlled via `BIND_ADDR` env var).
2. **Running in `debug` mode in production:** Debug builds omit optimizations and can be **10x–30x slower** than `--release` builds. Always build with `cargo build --release`.
3. **Using `panic = "abort"` together with `CatchPanicLayer`:** `CatchPanicLayer` relies on `std::panic::catch_unwind`, which cannot catch aborts. If you rely on `CatchPanicLayer`, leave `panic = "unwind"`.
4. **Ignoring `SIGTERM` in Docker/Kubernetes:** Only listening to `tokio::signal::ctrl_c()` handles `SIGINT`, NOT Docker's `SIGTERM`! Containers wait 10 seconds and then receive `SIGKILL` (`137`). Always handle both `ctrl_c` and `SignalKind::terminate()` on Unix.
5. **Running your container as `root`:** Always create an unprivileged `appuser` in the runtime Docker stage.

---

## Mini Practice Exercises

1. **Graceful Drain Timeout Guard:** Wrap `axum::serve(...).with_graceful_shutdown(...)` so that after receiving a shutdown signal, if a slow WebSocket/SSE client refuses to disconnect within 15 seconds, your server logs a warning and exits cleanly instead of hanging until `SIGKILL`.
2. **Blocking Task Benchmark:** Add an endpoint `GET /api/v1/compute/{n}` that computes a CPU-heavy hash loop inside `tokio::task::spawn_blocking`, and verify via concurrent requests that `/health/live` still responds in < 2 ms while `/api/v1/compute` is running.
3. **Release Binary Inspection:** Run `cmd /c cargo build --release --package task-api` (Windows) or `cargo build --release --package task-api` (Linux/macOS) and compare the binary size before and after adding `lto = "thin"`, `codegen-units = 1`, and `strip = true`.
