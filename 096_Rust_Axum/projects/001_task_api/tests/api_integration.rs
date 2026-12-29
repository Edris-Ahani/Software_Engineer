use axum::{
    Router,
    body::Body,
    http::{Method, Request, StatusCode, header},
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tower::ServiceExt;

use task_api::{build_app, config::AppConfig, state::AppState};

fn test_app() -> Router {
    let state = AppState::in_memory(AppConfig::default());
    build_app(state)
}

async fn json_body(res: axum::response::Response) -> Value {
    let bytes = res
        .into_body()
        .collect()
        .await
        .expect("collect response body")
        .to_bytes();
    serde_json::from_slice(&bytes).expect("response body should be valid JSON")
}

async fn login_as(app: &Router, username: &str, password: &str) -> String {
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/auth/login")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(
                    json!({ "username": username, "password": password }).to_string(),
                ))
                .expect("build login request"),
        )
        .await
        .expect("send login request");
    assert_eq!(res.status(), StatusCode::OK);
    let payload = json_body(res).await;
    payload["access_token"]
        .as_str()
        .expect("access_token string")
        .to_string()
}

#[tokio::test]
async fn health_probes_and_request_id_propagation_work() {
    let app = test_app();

    let live = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/health/live")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(live.status(), StatusCode::OK);
    assert!(live.headers().contains_key("x-request-id"));
    assert_eq!(json_body(live).await["status"], "alive");

    let ready = app
        .oneshot(
            Request::builder()
                .uri("/health/ready")
                .header("x-request-id", "integration-trace-001")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(ready.status(), StatusCode::OK);
    assert_eq!(
        ready.headers().get("x-request-id").unwrap(),
        "integration-trace-001"
    );
    assert_eq!(json_body(ready).await["status"], "ready");
}

#[tokio::test]
async fn unauthenticated_requests_return_401_problem_json() {
    let app = test_app();

    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/v1/tasks")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::UNAUTHORIZED);
    assert_eq!(
        res.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/problem+json"
    );

    let bad_login = app
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/auth/login")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"username":"alice","password":"wrong"}"#))
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(bad_login.status(), StatusCode::UNAUTHORIZED);
}

#[tokio::test]
async fn crud_filtering_and_pagination_work_end_to_end() {
    let app = test_app();
    let alice_token = login_as(&app, "alice", "alice123").await;

    // Create 3 tasks with mixed statuses
    let payloads = [
        json!({ "title": "Write Axum docs", "description": "Complete guide", "status": "todo" }),
        json!({ "title": "Build middleware", "description": "Tracing & CORS", "status": "in_progress" }),
        json!({ "title": "Ship release", "description": "Tag v1.0", "status": "done" }),
    ];

    let mut created_ids = Vec::new();
    for payload in payloads {
        let res = app
            .clone()
            .oneshot(
                Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/tasks")
                    .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                    .header(header::CONTENT_TYPE, "application/json")
                    .body(Body::from(payload.to_string()))
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(res.status(), StatusCode::CREATED);
        let body = json_body(res).await;
        created_ids.push(body["id"].as_str().unwrap().to_string());
    }

    // Filter by status=done
    let filtered = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/v1/tasks?status=done")
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(filtered.status(), StatusCode::OK);
    let filtered_body = json_body(filtered).await;
    assert_eq!(filtered_body["total"], 1);
    assert_eq!(filtered_body["items"][0]["title"], "Ship release");

    // Pagination page=2&limit=2 -> 1 remaining item out of 3
    let page2 = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/v1/tasks?page=2&limit=2")
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(page2.status(), StatusCode::OK);
    let page2_body = json_body(page2).await;
    assert_eq!(page2_body["total"], 3);
    assert_eq!(page2_body["page"], 2);
    assert_eq!(page2_body["items"].as_array().unwrap().len(), 1);

    // PATCH update first task
    let first_id = &created_ids[0];
    let patched = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::PATCH)
                .uri(format!("/api/v1/tasks/{first_id}"))
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"status":"done","title":"Updated Axum docs"}"#))
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(patched.status(), StatusCode::OK);
    let patched_body = json_body(patched).await;
    assert_eq!(patched_body["status"], "done");
    assert_eq!(patched_body["title"], "Updated Axum docs");

    // DELETE first task -> 204, then GET -> 404
    let deleted = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::DELETE)
                .uri(format!("/api/v1/tasks/{first_id}"))
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(deleted.status(), StatusCode::NO_CONTENT);

    let after_delete = app
        .oneshot(
            Request::builder()
                .uri(format!("/api/v1/tasks/{first_id}"))
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(after_delete.status(), StatusCode::NOT_FOUND);
}

#[tokio::test]
async fn ownership_enforcement_and_admin_override_work() {
    let app = test_app();
    let alice_token = login_as(&app, "alice", "alice123").await;
    let bob_token = login_as(&app, "bob", "bob123").await;
    let admin_token = login_as(&app, "admin", "admin123").await;

    // Alice creates a private task
    let created = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/tasks")
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"title":"Alice private task"}"#))
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(created.status(), StatusCode::CREATED);
    let task_id = json_body(created).await["id"].as_str().unwrap().to_string();

    // Bob cannot view, patch, or delete Alice's task -> 403 Forbidden
    let bob_get = app
        .clone()
        .oneshot(
            Request::builder()
                .uri(format!("/api/v1/tasks/{task_id}"))
                .header(header::AUTHORIZATION, format!("Bearer {bob_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(bob_get.status(), StatusCode::FORBIDDEN);

    let bob_admin_stats = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/v1/admin/stats")
                .header(header::AUTHORIZATION, format!("Bearer {bob_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(bob_admin_stats.status(), StatusCode::FORBIDDEN);

    // Admin can view Alice's task and inspect /api/v1/admin/stats -> 200 OK
    let admin_get = app
        .clone()
        .oneshot(
            Request::builder()
                .uri(format!("/api/v1/tasks/{task_id}"))
                .header(header::AUTHORIZATION, format!("Bearer {admin_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(admin_get.status(), StatusCode::OK);
    assert_eq!(json_body(admin_get).await["owner"], "alice");

    let admin_stats = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/api/v1/admin/stats")
                .header(header::AUTHORIZATION, format!("Bearer {admin_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(admin_stats.status(), StatusCode::OK);
    assert_eq!(json_body(admin_stats).await["total_tasks"], 1);

    // Admin can delete Alice's task -> 204 No Content
    let admin_delete = app
        .oneshot(
            Request::builder()
                .method(Method::DELETE)
                .uri(format!("/api/v1/tasks/{task_id}"))
                .header(header::AUTHORIZATION, format!("Bearer {admin_token}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(admin_delete.status(), StatusCode::NO_CONTENT);
}

#[tokio::test]
async fn validation_errors_and_json_404_fallback_use_rfc7807() {
    let app = test_app();
    let alice_token = login_as(&app, "alice", "alice123").await;

    // Short title triggers RFC 7807 422 Unprocessable Entity
    let invalid = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/tasks")
                .header(header::AUTHORIZATION, format!("Bearer {alice_token}"))
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"title":"hi"}"#))
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(invalid.status(), StatusCode::UNPROCESSABLE_ENTITY);
    assert_eq!(
        invalid.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/problem+json"
    );
    let invalid_body = json_body(invalid).await;
    assert_eq!(invalid_body["status"], 422);
    assert_eq!(invalid_body["errors"][0]["field"], "title");

    // Unknown route returns RFC 7807 404 Not Found
    let missing = app
        .oneshot(
            Request::builder()
                .uri("/api/v1/does-not-exist")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(missing.status(), StatusCode::NOT_FOUND);
    assert_eq!(
        missing.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/problem+json"
    );
    let missing_body = json_body(missing).await;
    assert_eq!(missing_body["status"], 404);
}
