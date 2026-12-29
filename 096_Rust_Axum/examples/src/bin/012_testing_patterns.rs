use std::{
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    sync::Arc,
};

use axum::{
    Json, Router,
    body::Body,
    extract::{Path, State},
    http::{Method, Request, StatusCode, header},
    routing::{get, post},
};
use http_body_util::BodyExt;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use tokio::{
    net::TcpListener,
    sync::{RwLock, oneshot},
};
use tower::ServiceExt;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
struct User {
    id: u64,
    name: String,
}

trait UserStore: Send + Sync {
    fn find(&self, id: u64) -> Option<User>;
    fn save(&self, name: String) -> User;
}

/// Real in-memory store used by stateful Router tests.
struct InMemoryUserStore {
    users: std::sync::RwLock<Vec<User>>,
}

impl InMemoryUserStore {
    fn new() -> Self {
        Self {
            users: std::sync::RwLock::new(Vec::new()),
        }
    }
}

impl UserStore for InMemoryUserStore {
    fn find(&self, id: u64) -> Option<User> {
        self.users
            .read()
            .expect("lock poisoned")
            .iter()
            .find(|u| u.id == id)
            .cloned()
    }

    fn save(&self, name: String) -> User {
        let mut guard = self.users.write().expect("lock poisoned");
        let user = User {
            id: (guard.len() as u64) + 1,
            name,
        };
        guard.push(user.clone());
        user
    }
}

/// Deterministic fake repository for isolated handler testing.
struct FakeUserStore {
    fixed_user: User,
}

impl UserStore for FakeUserStore {
    fn find(&self, id: u64) -> Option<User> {
        (id == self.fixed_user.id).then(|| self.fixed_user.clone())
    }

    fn save(&self, _name: String) -> User {
        self.fixed_user.clone()
    }
}

#[derive(Clone)]
struct AppState {
    store: Arc<dyn UserStore>,
    request_count: Arc<RwLock<u64>>,
}

#[derive(Deserialize)]
struct CreateUser {
    name: String,
}

async fn create_user(
    State(state): State<AppState>,
    Json(input): Json<CreateUser>,
) -> (StatusCode, Json<User>) {
    *state.request_count.write().await += 1;
    (StatusCode::CREATED, Json(state.store.save(input.name)))
}

async fn get_user(
    State(state): State<AppState>,
    Path(id): Path<u64>,
) -> Result<Json<User>, StatusCode> {
    *state.request_count.write().await += 1;
    state.store.find(id).map(Json).ok_or(StatusCode::NOT_FOUND)
}

async fn stats(State(state): State<AppState>) -> Json<Value> {
    let count = *state.request_count.read().await;
    Json(json!({ "requests": count }))
}

fn build_router_with_store(store: Arc<dyn UserStore>) -> Router {
    let state = AppState {
        store,
        request_count: Arc::new(RwLock::new(0)),
    };
    Router::new()
        .route("/users", post(create_user))
        .route("/users/{id}", get(get_user))
        .route("/stats", get(stats))
        .with_state(state)
}

pub fn build_router() -> Router {
    build_router_with_store(Arc::new(InMemoryUserStore::new()))
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 012_testing_patterns: In-Process & Ephemeral TCP Self-Test ===");

    // Pattern 1 & 2: Multi-request stateful Router via oneshot
    let app = build_router();
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/users")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"name":"Grace"}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::CREATED);
    let created: User = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(created.id, 1);

    let res = app
        .clone()
        .oneshot(Request::builder().uri("/users/1").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let fetched: User = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(fetched.name, "Grace");

    let res = app
        .oneshot(Request::builder().uri("/stats").body(Body::empty())?)
        .await?;
    let stats_body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(stats_body["requests"], 2);
    println!("[PASS] Pattern 1 & 2: Stateful multi-request oneshot (requests=2)");

    // Pattern 3: Dependency injection with FakeUserStore mock
    let fake_app = build_router_with_store(Arc::new(FakeUserStore {
        fixed_user: User {
            id: 77,
            name: "Mocked-User".to_string(),
        },
    }));
    let res = fake_app
        .oneshot(Request::builder().uri("/users/77").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let mocked: User = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(mocked.name, "Mocked-User");
    println!("[PASS] Pattern 3: FakeUserStore mock repository verified");

    // Pattern 4: Real ephemeral TCP server bound to 127.0.0.1:0
    let listener = TcpListener::bind("127.0.0.1:0").await?;
    let addr = listener.local_addr()?;
    let (shutdown_tx, shutdown_rx) = oneshot::channel::<()>();

    let server_handle = tokio::spawn(async move {
        axum::serve(listener, build_router())
            .with_graceful_shutdown(async move {
                let _ = shutdown_rx.await;
            })
            .await
            .expect("ephemeral server should exit cleanly");
    });

    let raw_response = tokio::task::spawn_blocking(move || -> std::io::Result<String> {
        let mut stream = TcpStream::connect(addr)?;
        stream.write_all(
            format!("GET /stats HTTP/1.1\r\nHost: {addr}\r\nConnection: close\r\n\r\n").as_bytes(),
        )?;
        let mut response = String::new();
        stream.read_to_string(&mut response)?;
        Ok(response)
    })
    .await??;

    assert!(raw_response.starts_with("HTTP/1.1 200 OK"));
    assert!(raw_response.contains(r#"{"requests":0}"#));
    let _ = shutdown_tx.send(());
    server_handle.await?;
    println!("[PASS] Pattern 4: Real ephemeral TCP server on {addr} returned HTTP/1.1 200 OK");

    println!("All 012_testing_patterns checks passed.");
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
    async fn all_testing_patterns_pass() {
        run_self_test().await.expect("self-test should pass");
    }
}
