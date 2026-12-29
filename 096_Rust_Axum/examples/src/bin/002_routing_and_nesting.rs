use std::net::SocketAddr;

use axum::{
    Json, Router,
    body::Body,
    extract::Path,
    http::{Method, Request, StatusCode, Uri},
    routing::{get, post},
};
use http_body_util::BodyExt;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tower::ServiceExt;

#[derive(Debug, Serialize, Deserialize)]
struct ItemPayload {
    title: String,
}

async fn list_items() -> Json<Value> {
    Json(json!({ "action": "list", "items": ["alpha", "beta"] }))
}

async fn create_item(Json(payload): Json<ItemPayload>) -> (StatusCode, Json<Value>) {
    (
        StatusCode::CREATED,
        Json(json!({ "action": "create", "title": payload.title })),
    )
}

async fn get_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "action": "get", "id": id }))
}

async fn update_item(Path(id): Path<u64>, Json(payload): Json<ItemPayload>) -> Json<Value> {
    Json(json!({ "action": "update", "id": id, "title": payload.title }))
}

async fn delete_item(Path(id): Path<u64>) -> StatusCode {
    let _ = id;
    StatusCode::NO_CONTENT
}

async fn serve_file_path(Path(path): Path<String>) -> Json<Value> {
    Json(json!({ "wildcard_path": path }))
}

async fn status_ping() -> &'static str {
    "pong"
}

async fn json_not_found(uri: Uri) -> (StatusCode, Json<Value>) {
    (
        StatusCode::NOT_FOUND,
        Json(json!({
            "error": "not_found",
            "message": format!("No route registered for {}", uri.path())
        })),
    )
}

fn items_router() -> Router {
    Router::new()
        .route("/items", get(list_items).post(create_item))
        .route(
            "/items/{id}",
            get(get_item).put(update_item).delete(delete_item),
        )
}

fn ops_router() -> Router {
    Router::new()
        .route("/ping", get(status_ping))
        .route("/files/{*path}", get(serve_file_path))
}

pub fn build_router() -> Router {
    Router::new()
        .nest("/api/v1", items_router())
        .merge(ops_router())
        .route("/echo-post", post(|| async { "posted" }))
        .fallback(json_not_found)
}

async fn read_json(res: axum::response::Response) -> Value {
    let bytes = res
        .into_body()
        .collect()
        .await
        .expect("collect body")
        .to_bytes();
    serde_json::from_slice(&bytes).expect("valid json")
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 002_routing_and_nesting: In-Process Self-Test ===");
    let app = build_router();

    // 1. Nested GET /api/v1/items
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/api/v1/items").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body = read_json(res).await;
    assert_eq!(body["action"], "list");
    println!("[PASS] GET /api/v1/items -> 200 OK ({body})");

    // 2. Nested POST /api/v1/items
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/items")
                .header("content-type", "application/json")
                .body(Body::from(r#"{"title":"New Task"}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::CREATED);
    let body = read_json(res).await;
    assert_eq!(body["title"], "New Task");
    println!("[PASS] POST /api/v1/items -> 201 Created ({body})");

    // 3. Axum 0.8 path param GET / PUT / DELETE /api/v1/items/{id}
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/v1/items/42")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert_eq!(read_json(res).await["id"], 42);
    println!("[PASS] GET /api/v1/items/42 -> 200 OK");

    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::PUT)
                .uri("/api/v1/items/42")
                .header("content-type", "application/json")
                .body(Body::from(r#"{"title":"Updated"}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert_eq!(read_json(res).await["title"], "Updated");
    println!("[PASS] PUT /api/v1/items/42 -> 200 OK");

    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::DELETE)
                .uri("/api/v1/items/42")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::NO_CONTENT);
    println!("[PASS] DELETE /api/v1/items/42 -> 204 No Content");

    // 4. Merged router + Axum 0.8 wildcard /{*path}
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/ping").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    println!("[PASS] GET /ping (merged) -> 200 OK");

    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/files/docs/rust/axum.md")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body = read_json(res).await;
    assert_eq!(body["wildcard_path"], "docs/rust/axum.md");
    println!("[PASS] GET /files/docs/rust/axum.md -> 200 OK ({body})");

    // 5. Fallback returning JSON 404
    let res = app
        .oneshot(
            Request::builder()
                .uri("/does/not/exist")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::NOT_FOUND);
    let body = read_json(res).await;
    assert_eq!(body["error"], "not_found");
    println!("[PASS] GET /does/not/exist -> 404 Not Found ({body})");

    println!("All 002_routing_and_nesting checks passed.");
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
    async fn routing_nesting_wildcards_and_fallback_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
