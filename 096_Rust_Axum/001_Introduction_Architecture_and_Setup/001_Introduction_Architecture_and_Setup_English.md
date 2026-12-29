# Chapter 001: Introduction, Architecture, and Setup

[Persian](001_Introduction_Architecture_and_Setup_Persian.md) · [Handbook Index](../README_English.md) · [Next: Chapter 002 — Routing, Methods, and Nesting →](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Explain how **Axum 0.8** fits into the Rust async networking stack (**Tokio**, **Hyper**, **Tower**, and **`http`**).
2. Evaluate when to choose **Axum** versus **Actix Web**, **Rocket**, and **Loco** for production backends.
3. Understand the key breaking changes and ergonomic upgrades introduced in **Axum 0.8** and **Rust Edition 2024**.
4. Install and configure the Rust toolchain on Windows, macOS, and Linux, bootstrap an Axum 0.8 Cargo project, and run a minimal HTTP service using `axum::serve`.

---

## 1. What Is Axum and Why Does It Exist?

**Axum** is an ergonomic, modular web application framework maintained by the **Tokio** team. Rather than inventing a custom HTTP parser, custom async runtime, or proprietary middleware trait, Axum is built directly on the standard Rust networking ecosystem:

```text
+-------------------------------------------------------------------+
|                      Your Axum Application                        |
|   Handlers (async fn)  ·  Extractors  ·  IntoResponse  ·  State   |
+-------------------------------------------------------------------+
|                            axum 0.8                               |
|        matchit 0.8 Router · Type-Safe Extractors · WebSockets     |
+-------------------------------------------------------------------+
|                       tower & tower-http                          |
|  Service<Request> trait · Layer · Tracing · CORS · Timeout · Auth |
+-------------------------------------------------------------------+
|                           hyper 1.x                               |
|             HTTP/1.1 & HTTP/2 Protocol Engine (zero-copy)         |
+-------------------------------------------------------------------+
|                       tokio (async runtime)                       |
|      Multi-threaded work-stealing executor · TCP/UDP · Timers     |
+-------------------------------------------------------------------+
```

### Core Architectural Philosophy

1. **Zero Macro-Magic Routing:** Routes are plain Rust functions combined with `Router::new().route(...)`. You get full IDE autocompletion, refactoring support, and predictable compiler diagnostics without custom proc-macro DSLs.
2. **Ecosystem Reuse via `tower::Service`:** Axum does not have its own middleware system. Any Tower middleware (`tower::limit`, `tower::timeout`, `tower_http::trace`, `tower_http::cors`, `tower_http::compression`, and even Tonic gRPC services) composes directly with an Axum `Router`.
3. **Compile-Time Safety Without Runtime Reflection:** Extractors parse path parameters, query strings, headers, JSON bodies, and shared state using Rust's trait system (`FromRequestParts` and `FromRequest`). Invalid handler signatures fail at compile time rather than crashing in production.
4. **Predictable Performance:** Because Axum sits directly on `hyper` 1.x and `tokio` with static dispatch and zero-allocation routing (`matchit`), it delivers microsecond-level latency and low memory overhead under high concurrency.

---

## 2. Comparing Rust Web Frameworks

Choosing the right backend framework depends on team ergonomics, ecosystem alignment, and project scope:

| Dimension | **Axum 0.8** | **Actix Web 4** | **Rocket 0.5** | **Loco** |
| :--- | :--- | :--- | :--- | :--- |
| **Maintainer / Ecosystem** | Tokio team (`tower` native) | Actix community (`actix-rt`) | Rocket community | Rails-inspired framework built **on top of Axum** |
| **Async Runtime** | Tokio (standard multi-threaded) | Single-threaded per-core workers on Tokio | Tokio | Tokio (via Axum) |
| **Routing Style** | Pure Rust builder (`Router::route`) | Proc-macros (`#[get("/...")]`) or builder | Heavy proc-macro DSL (`#[get("/<id>")]`) | Axum routers + CLI generators |
| **Middleware Model** | `tower::Service` / `tower::Layer` | Custom `Transform` / `Service` | Custom `Fairing` | Tower / Axum layers |
| **gRPC / Protocol Sharing** | Seamless with `tonic` (same `tower` stack) | Separate middleware stack | Separate stack | Shares Axum/Tower stack |
| **Best Fit** | Production APIs, microservices, high-concurrency services | Raw throughput benchmarks, existing Actix codebases | Rapid prototyping with macro ergonomics | Full-stack CRUD apps wanting Rails conventions |

**Senior Takeaway:** If you are building a modern Rust backend service, microservice, API gateway, or hybrid HTTP + gRPC server, **Axum 0.8** is the industry default because it aligns 1:1 with Tokio, Hyper 1.x, Tower, and Tonic.

---

## 3. What Is New in Axum 0.8 & Rust Edition 2024?

If you encounter older blog posts written for Axum 0.6 or 0.7, watch carefully for these critical changes in **Axum 0.8**:

1. **New `matchit 0.8` Path Syntax (Breaking Change):**
   - Axum 0.7 used `/:id` and `/*rest`.
   - **Axum 0.8 uses `/{id}` and `/{*rest}`** (aligned with OpenAPI / RFC 6570 URI templates).
   - Literal braces are escaped as `{{` and `}}`.
2. **Native Async Traits (No `#[async_trait]` Needed):**
   - `FromRequest`, `FromRequestParts`, `OptionalFromRequest`, and `OptionalFromRequestParts` use native Rust Return Position `impl Trait` in Traits (RPITIT). Custom extractors no longer need the `async-trait` crate or heap-allocated boxed futures.
3. **`OptionalFromRequest` & `OptionalFromRequestParts`:**
   - Wrapping an extractor in `Option<T>` now cleanly distinguishes *absent* inputs (returns `Ok(None)`) from *malformed* inputs (returns an HTTP `4xx` rejection), preventing subtle bugs where invalid JSON or bad auth tokens silently became `None`.
4. **`axum::serve` + `tokio::net::TcpListener`:**
   - Replaced the legacy `axum::Server::bind(...)` API (from Axum 0.6) with explicit listener creation and `axum::serve(listener, app).await`.
5. **Stricter `Router::nest`:**
   - Nesting at `"/"` now panics in Axum 0.8 because it caused ambiguous path stripping; use `Router::merge` or `Router::fallback_service` instead.
6. **Rust Edition 2024 (`rustc 1.85+`):**
   - Improved lifetime capture rules (`use<..>`), `gen` keyword reservation, safer `unsafe` blocks, and modern Cargo resolver (`resolver = "3"`).

---

## 4. Installing Rust & Setting Up Your Environment

Always consult the official documentation for current installation steps and toolchain updates:

- **Rust Toolchain Installer (`rustup`):** [https://rustup.rs/](https://rustup.rs/)
- **Axum API Documentation:** [https://docs.rs/axum/latest/axum/](https://docs.rs/axum/latest/axum/)
- **Tokio Async Runtime Guide:** [https://tokio.rs/](https://tokio.rs/)

### Windows

1. Install **Visual Studio Build Tools** with the **"Desktop development with C++"** workload (required for the MSVC linker `link.exe`).
2. Download and run `rustup-init.exe` from [https://rustup.rs/](https://rustup.rs/), or install via `winget`:

```bat
cmd /c winget install --id Rustlang.Rustup -e
```

3. Open a new terminal and verify your toolchain is **1.85.0 or newer** (required for Rust Edition 2024):

```bat
cmd /c rustc --version
cmd /c cargo --version
```

### Linux (Ubuntu / Debian / Fedora / Arch)

Install a C linker (`build-essential` on Ubuntu/Debian or `gcc` on Fedora) and run the official `rustup` installer:

```bash
sudo apt-get update && sudo apt-get install -y build-essential pkg-config libssl-dev
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

### macOS

Install Xcode Command Line Tools and `rustup`:

```bash
xcode-select --install
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

### Recommended Developer Tools

- **Editor:** VS Code with `rust-analyzer`, `Even Better TOML`, and `Error Lens` (or RustRover).
- **HTTP Client:** `curl`, `httpie`, or Bruno/Insomnia.
- **Fast Live Reload (optional):** `cargo install cargo-watch` (run `cargo watch -x run`).

---

## 5. Anatomy of a Minimal Axum 0.8 Application

### `Cargo.toml`

```toml
[package]
name = "hello-axum"
version = "0.1.0"
edition = "2024"

[dependencies]
axum = "0.8"
tokio = { version = "1", features = ["full"] }
serde = { version = "1", features = ["derive"] }
```

> **Production Tip:** In production crates, prefer minimal Tokio features such as `features = ["rt-multi-thread", "macros", "net", "signal", "time"]` instead of `"full"` to reduce compile times and dependency surface area.

### `src/main.rs`

```rust
use axum::{Json, Router, routing::get};
use serde::Serialize;
use tokio::net::TcpListener;

#[derive(Serialize)]
struct HealthResponse {
    status: &'static str,
    service: &'static str,
}

/// Separate router construction from network binding so integration tests
/// can invoke `build_router()` in-process without opening a TCP port.
pub fn build_router() -> Router {
    Router::new()
        .route("/", get(root_handler))
        .route("/health", get(health_handler))
}

async fn root_handler() -> &'static str {
    "Hello from Axum 0.8!"
}

async fn health_handler() -> Json<HealthResponse> {
    Json(HealthResponse {
        status: "ok",
        service: "hello-axum",
    })
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let app = build_router();
    let listener = TcpListener::bind("127.0.0.1:3000").await?;
    println!("Listening on http://{}", listener.local_addr()?);

    axum::serve(listener, app).await?;
    Ok(())
}
```

### Architectural Best Practice From Day One

Notice how `build_router() -> Router` is decoupled from `main()`. This single habit gives you huge architectural leverage:
- **Fast unit/integration tests:** Call `app.oneshot(Request::builder()...)` in milliseconds with zero port conflicts.
- **Clean composition:** Multiple feature modules can return sub-routers and assemble them cleanly in `main()`.
- **Graceful shutdown & TLS separation:** Network transport concerns stay isolated in `main()` while business routing remains pure.

---

## 6. Request Lifecycle Inside Axum

When a client sends `GET /health HTTP/1.1`:

1. **Tokio `TcpListener`** accepts the TCP socket and hands it to `axum::serve`.
2. **Hyper** parses the raw TCP bytes into an `http::Request<axum::body::Body>` on a spawned Tokio task.
3. **Outer Tower Layers** (logging, timeouts, CORS, rate limiting) inspect or transform the request.
4. **Axum's `Router` (`matchit 0.8` radix tree)** resolves `/health` + method `GET` in $O(k)$ time (where $k$ is path length, independent of total route count).
5. **Extractors** run in parameter order (`FromRequestParts` first, then at most one `FromRequest`).
6. **Handler `async fn`** executes your domain logic and returns any type implementing `IntoResponse`.
7. **Response Unwinding:** Outer Tower layers inspect/decorate the `http::Response`, and Hyper streams the bytes back over the socket.

---

## 7. Runnable Example

The companion example demonstrates building a decoupled Axum 0.8 router, verifying `/` and `/health` in-process via `tower::ServiceExt::oneshot`, and optionally starting a live server.

- **Source File:** [001_hello_axum.rs](../examples/src/bin/001_hello_axum.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode (Fast, Non-Blocking)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 001_hello_axum
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 001_hello_axum -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 001: Hello Axum 0.8 ===
GET /       -> 200 OK | body: Hello from Axum 0.8!
GET /health -> 200 OK | body: {"status":"ok","service":"hello-axum"}
GET /nope   -> 404 Not Found
All Chapter 001 self-tests passed!
```

---

## 8. Common Mistakes & Pitfalls

1. **Using Axum 0.7 path syntax (`/:id`) in Axum 0.8:**
   - **Symptom:** Runtime panic at startup: `Path segments must not start with ':'`.
   - **Fix:** Always use `/{id}` and `/{*rest}` in Axum 0.8.
2. **Blocking the Tokio runtime inside handlers:**
   - **Symptom:** Calling `std::thread::sleep`, synchronous file I/O, or CPU-heavy password hashing directly inside `async fn` starves worker threads and causes tail-latency spikes across all concurrent requests.
   - **Fix:** Use `tokio::time::sleep`, async I/O (`tokio::fs`, async DB drivers), or offload CPU work to `tokio::task::spawn_blocking`.
3. **Forgetting `#[tokio::main]` or Tokio features:**
   - **Symptom:** Compiler error `cannot find attribute macro main in tokio`.
   - **Fix:** Enable `macros` and `rt-multi-thread` (or `full`) on `tokio` in `Cargo.toml`.
4. **Hardcoding `127.0.0.1` inside Docker containers:**
   - **Symptom:** Server runs inside the container, but host requests get `Connection refused`.
   - **Fix:** Bind `0.0.0.0:3000` in containerized environments and `127.0.0.1:3000` for local-only development (configured via environment variables).

---

## 9. Practice Exercises

1. **Version Metadata Endpoint:** Extend the minimal router with a `GET /version` endpoint returning JSON containing `name`, `version` (via `env!("CARGO_PKG_VERSION")`), and `rust_edition: "2024"`.
2. **Configurable Bind Address:** Refactor `main()` to read `HOST` (default `127.0.0.1`) and `PORT` (default `3000`) from environment variables (`std::env::var`), returning a clear error if `PORT` is not a valid `u16`.
3. **In-Process Verification:** Write a `#[tokio::test]` function that calls `build_router()` and asserts that `POST /health` returns HTTP `405 Method Not Allowed` while `GET /health` returns `200 OK`.

---

[Handbook Index](../README_English.md) · [Next: Chapter 002 — Routing, Methods, and Nesting →](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_English.md)
