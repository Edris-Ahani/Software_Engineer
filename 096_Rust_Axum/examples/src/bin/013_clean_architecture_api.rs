use std::net::SocketAddr;

use axum::{Router, body::Body, http::{Method, Request, StatusCode, header}};
use http_body_util::BodyExt;
use serde_json::Value;
use tokio::net::TcpListener;
use tower::ServiceExt;

/// Domain layer: pure business entities, validation rules, and repository port.
mod domain {
    use serde::{Deserialize, Serialize};
    use thiserror::Error;
    use uuid::Uuid;

    #[derive(Debug, Clone, Serialize, Deserialize)]
    pub struct Note {
        pub id: Uuid,
        pub title: String,
        pub body: String,
    }

    #[derive(Debug, Error)]
    pub enum DomainError {
        #[error("title must not be empty")]
        EmptyTitle,
        #[error("note {0} was not found")]
        NotFound(Uuid),
    }

    impl Note {
        pub fn new(title: String, body: String) -> Result<Self, DomainError> {
            let trimmed = title.trim().to_string();
            if trimmed.is_empty() {
                return Err(DomainError::EmptyTitle);
            }
            Ok(Self {
                id: Uuid::new_v4(),
                title: trimmed,
                body,
            })
        }
    }

    pub trait NoteRepository: Send + Sync {
        fn insert(&self, note: Note) -> Note;
        fn find_by_id(&self, id: Uuid) -> Option<Note>;
        fn list(&self) -> Vec<Note>;
    }
}

/// Application layer: use-case orchestration depending only on domain ports.
mod application {
    use std::sync::Arc;
    use uuid::Uuid;

    use super::domain::{DomainError, Note, NoteRepository};

    #[derive(Clone)]
    pub struct NoteService {
        repo: Arc<dyn NoteRepository>,
    }

    impl NoteService {
        pub fn new(repo: Arc<dyn NoteRepository>) -> Self {
            Self { repo }
        }

        pub fn create_note(&self, title: String, body: String) -> Result<Note, DomainError> {
            let note = Note::new(title, body)?;
            Ok(self.repo.insert(note))
        }

        pub fn get_note(&self, id: Uuid) -> Result<Note, DomainError> {
            self.repo.find_by_id(id).ok_or(DomainError::NotFound(id))
        }

        pub fn list_notes(&self) -> Vec<Note> {
            self.repo.list()
        }
    }
}

/// Infrastructure layer: concrete storage adapter implementing the domain port.
mod infrastructure {
    use std::{collections::HashMap, sync::RwLock};
    use uuid::Uuid;

    use super::domain::{Note, NoteRepository};

    pub struct InMemoryNoteRepository {
        records: RwLock<HashMap<Uuid, Note>>,
    }

    impl InMemoryNoteRepository {
        pub fn new() -> Self {
            Self {
                records: RwLock::new(HashMap::new()),
            }
        }
    }

    impl NoteRepository for InMemoryNoteRepository {
        fn insert(&self, note: Note) -> Note {
            let mut guard = self.records.write().expect("lock poisoned");
            guard.insert(note.id, note.clone());
            note
        }

        fn find_by_id(&self, id: Uuid) -> Option<Note> {
            self.records.read().expect("lock poisoned").get(&id).cloned()
        }

        fn list(&self) -> Vec<Note> {
            self.records
                .read()
                .expect("lock poisoned")
                .values()
                .cloned()
                .collect()
        }
    }
}

/// Presentation layer: HTTP DTOs, Axum handlers, OpenAPI metadata, and error mapping.
mod presentation {
    use axum::{
        Json, Router,
        extract::{Path, State},
        http::StatusCode,
        response::{IntoResponse, Response},
        routing::get,
    };
    use serde::Deserialize;
    use serde_json::{Value, json};
    use uuid::Uuid;

    use super::{
        application::NoteService,
        domain::{DomainError, Note},
    };

    struct HttpError(DomainError);

    impl From<DomainError> for HttpError {
        fn from(err: DomainError) -> Self {
            Self(err)
        }
    }

    impl IntoResponse for HttpError {
        fn into_response(self) -> Response {
            let status = match self.0 {
                DomainError::EmptyTitle => StatusCode::UNPROCESSABLE_ENTITY,
                DomainError::NotFound(_) => StatusCode::NOT_FOUND,
            };
            (status, Json(json!({ "error": self.0.to_string() }))).into_response()
        }
    }

    #[derive(Deserialize)]
    struct CreateNoteDto {
        title: String,
        body: String,
    }

    async fn create_note(
        State(service): State<NoteService>,
        Json(dto): Json<CreateNoteDto>,
    ) -> Result<(StatusCode, Json<Note>), HttpError> {
        let note = service.create_note(dto.title, dto.body)?;
        Ok((StatusCode::CREATED, Json(note)))
    }

    async fn list_notes(State(service): State<NoteService>) -> Json<Vec<Note>> {
        Json(service.list_notes())
    }

    async fn get_note(
        State(service): State<NoteService>,
        Path(id): Path<Uuid>,
    ) -> Result<Json<Note>, HttpError> {
        Ok(Json(service.get_note(id)?))
    }

    async fn openapi_spec() -> Json<Value> {
        Json(json!({
            "openapi": "3.1.0",
            "info": {
                "title": "Clean Architecture Notes API",
                "version": "1.0.0"
            },
            "paths": {
                "/api/v1/notes": {
                    "get": { "summary": "List all notes" },
                    "post": { "summary": "Create a new note" }
                },
                "/api/v1/notes/{id}": {
                    "get": { "summary": "Fetch a single note by UUID" }
                }
            }
        }))
    }

    pub fn router(service: NoteService) -> Router {
        Router::new()
            .route("/openapi.json", get(openapi_spec))
            .route("/api/v1/notes", get(list_notes).post(create_note))
            .route("/api/v1/notes/{id}", get(get_note))
            .with_state(service)
    }
}

pub fn build_router() -> Router {
    let repo = std::sync::Arc::new(infrastructure::InMemoryNoteRepository::new());
    let service = application::NoteService::new(repo);
    presentation::router(service)
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 013_clean_architecture_api: In-Process Self-Test ===");
    let app = build_router();

    // 1. OpenAPI schema metadata endpoint
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/openapi.json").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let spec: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(spec["openapi"], "3.1.0");
    println!("[PASS] GET /openapi.json -> 200 OK (OpenAPI 3.1.0)");

    // 2. Create a valid note
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/notes")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(
                    r#"{"title":"Architecture","body":"Keep domain pure"}"#,
                ))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::CREATED);
    let created: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    let note_id = created["id"].as_str().expect("uuid string");
    println!("[PASS] POST /api/v1/notes -> 201 Created (id={note_id})");

    // 3. Fetch created note by UUID
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri(format!("/api/v1/notes/{note_id}"))
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let fetched: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(fetched["title"], "Architecture");
    println!("[PASS] GET /api/v1/notes/{note_id} -> 200 OK");

    // 4. Domain validation rejects empty title -> 422
    let res = app
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/api/v1/notes")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(r#"{"title":"   ","body":"empty"}"#))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::UNPROCESSABLE_ENTITY);
    println!("[PASS] POST /api/v1/notes (blank title) -> 422 Unprocessable Entity");

    println!("All 013_clean_architecture_api checks passed.");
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
    async fn clean_architecture_layers_and_openapi_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
