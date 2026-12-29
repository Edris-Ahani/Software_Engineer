use std::{net::SocketAddr, sync::Arc};

use axum::{
    Json, Router,
    body::Body,
    extract::{FromRef, Path, State},
    http::{Method, Request, StatusCode},
    routing::get,
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tokio::{net::TcpListener, sync::RwLock};
use tower::ServiceExt;

/// Trait-object dependency injected via shared application state.
trait GreetingService: Send + Sync {
    fn greet(&self, name: &str) -> String;
}

struct FormalGreetingService {
    prefix: String,
}

impl GreetingService for FormalGreetingService {
    fn greet(&self, name: &str) -> String {
        format!("{}, {name}!", self.prefix)
    }
}

#[derive(Clone)]
struct AppConfig {
    service_name: String,
    environment: String,
}

#[derive(Clone)]
struct CounterStore {
    hits: Arc<RwLock<u64>>,
}

impl CounterStore {
    fn new() -> Self {
        Self {
            hits: Arc::new(RwLock::new(0)),
        }
    }

    async fn increment(&self) -> u64 {
        let mut guard = self.hits.write().await;
        *guard += 1;
        *guard
    }

    async fn current(&self) -> u64 {
        *self.hits.read().await
    }
}

/// Root application state deriving FromRef for sub-state extraction.
#[derive(Clone, FromRef)]
struct AppState {
    config: AppConfig,
    counter: CounterStore,
    greeter: Arc<dyn GreetingService>,
}

/// Extracts only AppConfig via FromRef.
async fn config_handler(State(config): State<AppConfig>) -> Json<Value> {
    Json(json!({
        "service": config.service_name,
        "environment": config.environment
    }))
}

/// Extracts only CounterStore via FromRef.
async fn increment_handler(State(counter): State<CounterStore>) -> Json<Value> {
    let count = counter.increment().await;
    Json(json!({ "hits": count }))
}

async fn read_counter_handler(State(counter): State<CounterStore>) -> Json<Value> {
    Json(json!({ "hits": counter.current().await }))
}

/// Extracts the full AppState including the trait-object greeter.
async fn greet_handler(
    State(state): State<AppState>,
    Path(name): Path<String>,
) -> Json<Value> {
    let hits = state.counter.increment().await;
    let greeting = state.greeter.greet(&name);
    Json(json!({
        "greeting": greeting,
        "service": state.config.service_name,
        "total_hits": hits
    }))
}

pub fn build_router() -> Router {
    let state = AppState {
        config: AppConfig {
            service_name: "state-demo".to_string(),
            environment: "development".to_string(),
        },
        counter: CounterStore::new(),
        greeter: Arc::new(FormalGreetingService {
            prefix: "Welcome".to_string(),
        }),
    };

    Router::new()
        .route("/config", get(config_handler))
        .route("/counter", get(read_counter_handler).post(increment_handler))
        .route("/greet/{name}", get(greet_handler))
        .with_state(state)
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 005_state_and_from_ref: In-Process Self-Test ===");
    let app = build_router();

    // 1. Sub-state AppConfig
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/config").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["service"], "state-demo");
    println!("[PASS] GET /config (FromRef<AppConfig>) -> 200 OK ({body})");

    // 2. Sub-state CounterStore mutation across requests
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/counter")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["hits"], 1);
    println!("[PASS] POST /counter -> hits=1");

    // 3. Trait-object DI + shared counter increment
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/greet/Ada").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["greeting"], "Welcome, Ada!");
    assert_eq!(body["total_hits"], 2);
    println!("[PASS] GET /greet/Ada -> 200 OK ({body})");

    // 4. Verify persisted counter value
    let res = app
        .oneshot(Request::builder().uri("/counter").body(Body::empty())?)
        .await?;
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["hits"], 2);
    println!("[PASS] GET /counter -> hits=2");

    println!("All 005_state_and_from_ref checks passed.");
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
    async fn shared_state_from_ref_and_di_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
