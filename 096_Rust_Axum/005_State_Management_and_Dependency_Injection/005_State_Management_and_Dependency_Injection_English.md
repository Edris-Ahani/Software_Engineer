# Chapter 005: State Management and Dependency Injection

[Persian](005_State_Management_and_Dependency_Injection_Persian.md) · [Handbook Index](../README_English.md) · [← Chapter 004: Responses, Status Codes, and IntoResponse](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_English.md) · [Next: Chapter 006 — Error Handling and Validation →](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Understand how `Router<S>` tracks missing state in the type system and why **`State<S>`** is strictly superior to **`Extension<T>`** for application dependencies.
2. Share state efficiently across concurrent tasks using **`Clone` + `Arc`**, atomic counters, and **`RwLock`** (`std::sync` vs `tokio::sync`).
3. Decouple feature handlers from the global `AppState` using **`axum::extract::FromRef`** (Interface Segregation Principle).
4. Apply **trait-based Dependency Injection** (`Arc<dyn Repository>`) to make handlers unit-testable with zero external infrastructure.

---

## 1. `State<S>` vs. `Extension<T>`

Axum provides two mechanisms for sharing data with handlers, but they serve **very different purposes**:

| Feature | **`State<S>`** (`.with_state(state)`) | **`Extension<T>`** (`.layer(Extension(val))`) |
| :--- | :--- | :--- |
| **Type Safety** | **Compile-time verified!** Missing state will NOT compile. | **Runtime lookup!** Missing extension returns `500 Internal Server Error` at runtime. |
| **Performance** | Direct typed clone (`Arc::clone`), zero `TypeId` hash lookup | Dynamic `TypeMap` lookup per request |
| **Ideal Use Case** | App-wide dependencies: DB pools, config, HTTP clients, repositories | Per-request middleware data: authenticated user, trace ID, request start time |

### How `Router<S>` Tracks State in the Type System

A subtle but crucial mental model in Axum:
- **`Router<S>` means "a router that still NEEDS state `S` before it can be served."**
- When you call `.with_state(app_state)` on a `Router<AppState>`, Axum supplies the state and returns a **`Router<()>`** (a router needing *no* more state), which is what `axum::serve` accepts.
- Therefore, if you forget `.with_state(app_state)`, the Rust compiler refuses to compile `axum::serve(listener, app)`!

---

## 2. Structuring Shared `AppState` Cleanly

Every type passed to `.with_state(...)` must implement `Clone + Send + Sync + 'static`. Notice that `Clone` is called **on every incoming request**, so cloning your state must be **O(1) and heap-allocation-free** (incrementing reference counts on `Arc`s or connection pools).

There are two idiomatic designs:

### Pattern A: Cheaply Cloneable Struct (Recommended with `FromRef`)

Wrap non-`Clone` or mutable fields individually in `Arc`, and derive `Clone` on `AppState` directly:

```rust
use std::sync::{
    Arc,
    atomic::{AtomicU64, Ordering},
};
use axum::{Json, Router, extract::State, routing::get};
use serde_json::{Value, json};
use tokio::sync::RwLock;

#[derive(Clone)]
pub struct AppConfig {
    pub service_name: Arc<str>,
    pub environment: Arc<str>,
}

#[derive(Clone)]
pub struct AppState {
    pub config: AppConfig,
    pub request_counter: Arc<AtomicU64>,
    pub feature_flags: Arc<RwLock<Vec<String>>>,
}

async fn status_handler(State(state): State<AppState>) -> Json<Value> {
    let count = state.request_counter.fetch_add(1, Ordering::Relaxed) + 1;
    let flags = state.feature_flags.read().await.clone();

    Json(json!({
        "service": state.config.service_name.as_ref(),
        "environment": state.config.environment.as_ref(),
        "requests_served": count,
        "feature_flags": flags,
    }))
}

pub fn build_app(state: AppState) -> Router {
    Router::new()
        .route("/status", get(status_handler))
        .with_state(state)
}
```

### `std::sync::RwLock` vs. `tokio::sync::RwLock`

- **Use `std::sync::Mutex` / `std::sync::RwLock`** when the critical section is tiny (e.g., reading/updating an in-memory `HashMap`) and **never crosses an `.await` point**. Drop the guard explicitly before awaiting. It is significantly faster than Tokio's async lock.
- **Use `tokio::sync::RwLock` / `tokio::sync::Mutex`** *only* when you genuinely must hold the lock across an `.await` point (e.g., coordinating an async I/O resource refresh).
- **Use `std::sync::atomic::AtomicU64`** for lock-free counters, gauges, and flags.

---

## 3. Decoupling Handlers with `FromRef` (Sub-States)

In a large application, `AppState` might hold a database pool, Redis client, JWT keys, S3 client, and email service. If a simple `/health` or `/config` handler takes `State<AppState>`, it becomes tightly coupled to the entire application's dependency graph — violating the **Interface Segregation Principle (ISP)**.

**`axum::extract::FromRef`** solves this cleanly! Derive `FromRef` on `AppState` (requires `axum` with feature `macros`, or implement the 3-line trait manually):

```rust
use std::sync::Arc;
use axum::{
    Json, Router,
    extract::{FromRef, State},
    routing::get,
};
use serde_json::{Value, json};

#[derive(Clone)]
pub struct DbPool {
    pub dsn: Arc<str>,
}

#[derive(Clone)]
pub struct JwtKeys {
    pub issuer: Arc<str>,
}

#[derive(Clone, FromRef)]
pub struct AppState {
    pub db: DbPool,
    pub jwt: JwtKeys,
}

// This handler ONLY depends on `JwtKeys`, NOT the entire `AppState`!
async fn auth_metadata(State(jwt): State<JwtKeys>) -> Json<Value> {
    Json(json!({ "issuer": jwt.issuer.as_ref() }))
}

// This handler ONLY depends on `DbPool`!
async fn db_info(State(db): State<DbPool>) -> Json<Value> {
    Json(json!({ "dsn": db.dsn.as_ref() }))
}

pub fn build_substate_router(state: AppState) -> Router {
    Router::new()
        .route("/auth/meta", get(auth_metadata))
        .route("/db/info", get(db_info))
        .with_state(state)
}
```

### Why `FromRef` Matters for Clean Architecture

1. **Reusable feature crates/modules:** A `users` sub-router can declare `Router<S>` with `where DbPool: FromRef<S>` — completely unaware of the root `AppState`.
2. **Faster, isolated unit tests:** You can test `auth_metadata` by passing a standalone `JwtKeys` via `.with_state(JwtKeys { ... })` without instantiating a database pool!
3. **Zero runtime cost:** `FromRef::from_ref` is statically dispatched and inlined by LLVM.

---

## 4. Trait-Based Dependency Injection (`Arc<dyn Trait>`)

To isolate business logic from PostgreSQL, HTTP gateways, or external APIs (Dependency Inversion Principle), inject repositories or services behind async traits:

```rust
use std::{future::Future, pin::Pin, sync::Arc};
use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::get,
};
use serde::Serialize;

#[derive(Clone, Serialize)]
pub struct User {
    pub id: u64,
    pub username: String,
}

pub type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

/// Dyn-compatible repository trait for Dependency Injection.
pub trait UserRepository: Send + Sync {
    fn find_by_id(&self, id: u64) -> BoxFuture<'_, Option<User>>;
}

pub struct InMemoryUserRepo;

impl UserRepository for InMemoryUserRepo {
    fn find_by_id(&self, id: u64) -> BoxFuture<'_, Option<User>> {
        Box::pin(async move {
            (id == 1).then(|| User {
                id: 1,
                username: "ada_lovelace".to_owned(),
            })
        })
    }
}

#[derive(Clone)]
pub struct UsersState {
    pub repo: Arc<dyn UserRepository>,
}

async fn get_user(
    State(state): State<UsersState>,
    Path(id): Path<u64>,
) -> Result<Json<User>, StatusCode> {
    state
        .repo
        .find_by_id(id)
        .await
        .map(Json)
        .ok_or(StatusCode::NOT_FOUND)
}

pub fn users_router(repo: Arc<dyn UserRepository>) -> Router {
    Router::new()
        .route("/users/{id}", get(get_user))
        .with_state(UsersState { repo })
}
```

> **Note on Dynamic vs. Static Dispatch:**
> - `Arc<dyn UserRepository>` (dynamic dispatch) avoids viral generic type parameters `<R: UserRepository>` across your `AppState`, `Router`, and middleware, and costs ~1 nanosecond per vtable call — completely negligible compared to a millisecond database query.
> - Static generics (`struct AppState<R: UserRepository>`) work well in tiny services, but `Arc<dyn Trait>` scales far better in multi-module enterprise backends.

---

## 5. Runnable Example

The companion example demonstrates `AppState`, `#[derive(FromRef)]` sub-state extraction, lock-free `AtomicU64` request counting, `tokio::sync::RwLock` feature flags, and trait-based `Arc<dyn UserRepository>` Dependency Injection.

- **Source File:** [005_state_and_from_ref.rs](../examples/src/bin/005_state_and_from_ref.rs)
- **Working Directory:** `096_Rust_Axum/`

### Run in Default Self-Test Mode

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 005_state_and_from_ref
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 005_state_and_from_ref
```

### Run in Live Server Mode (`--serve`)

**Windows (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 005_state_and_from_ref -- --serve
```

**Linux / macOS:**

```bash
cargo run --package axum-handbook-examples --bin 005_state_and_from_ref -- --serve
```

### Expected Output (Default Self-Test Mode)

```text
=== Chapter 005: State Management, FromRef & DI ===
GET  /config        -> 200 OK
GET  /metrics       -> 200 OK (counter incremented)
GET  /users/1       -> 200 OK
GET  /users/999     -> 404 Not Found
All Chapter 005 self-tests passed!
```

---

## 6. Common Mistakes & Pitfalls

1. **Holding a `std::sync::MutexGuard` across an `.await` point:**
   - **Symptom:** Compile error: `future cannot be sent between threads safely` (`std::sync::MutexGuard is not Send`).
   - **Fix:** Scope the lock inside `{ let mut guard = map.lock().unwrap(); ... }` so it drops *before* `.await`, or switch to `tokio::sync::Mutex` if holding across `.await` is unavoidable.
2. **Putting large `String` / `Vec` directly inside `AppState` without `Arc`:**
   - **Symptom:** Hidden O(N) heap allocations on *every single HTTP request* because Axum clones `S` per request!
   - **Fix:** Wrap immutable configuration or large data in `Arc<T>` (or `Arc<str>`) so cloning `AppState` only bumps atomic refcounts.
3. **Using `Extension<DbPool>` instead of `State<DbPool>`:**
   - **Symptom:** Code compiles even if you forgot `.layer(Extension(pool))`, then fails with `500 Internal Server Error` in production.
   - **Fix:** Always use `State<S>` + `.with_state(state)` for application dependencies.
4. **Two fields of the exact same type in `#[derive(FromRef)]`:**
   - **Symptom:** Compiler error: conflicting `FromRef<AppState>` implementations for `String` (or `Arc<str>`).
   - **Fix:** Wrap distinct values in semantic newtype structs (e.g., `struct PrimaryDb(PgPool);` and `struct ReplicaDb(PgPool);`).

---

## 7. Practice Exercises

1. **Newtype Sub-States:** Create an `AppState` with two distinct pools/clients (`PrimaryUrl(Arc<str>)` and `ReadReplicaUrl(Arc<str>)`), derive `FromRef`, and write two handlers that each extract only their own newtype.
2. **In-Memory CRUD Store with `RwLock`:** Build a `NotesStore` backed by `Arc<RwLock<HashMap<u64, String>>>` with `POST /notes`, `GET /notes/{id}`, and `DELETE /notes/{id}`, ensuring no lock guard is ever held across an `.await`.
3. **Swappable Repository Test:** Implement a `MockUserRepo` returning a deterministic test user and verify `users_router(Arc::new(MockUserRepo))` using `oneshot` without touching `InMemoryUserRepo`.

---

[← Chapter 004](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_English.md) · [Handbook Index](../README_English.md) · [Next: Chapter 006 — Error Handling and Validation →](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_English.md)
