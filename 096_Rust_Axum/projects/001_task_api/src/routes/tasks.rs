use std::sync::Arc;

use axum::{
    Json, Router,
    extract::{Path, Query, State},
    http::StatusCode,
    routing::get,
};
use serde::Deserialize;
use uuid::Uuid;

use crate::{
    auth::{AdminUser, AuthUser},
    domain::{CreateTaskInput, Role, Task, TaskStatus, UpdateTaskInput},
    error::{AppError, AppJson},
    repository::{PaginatedTasks, TaskQuery, TaskRepository, TaskStats},
    state::AppState,
};

fn default_page() -> usize {
    1
}

fn default_limit() -> usize {
    20
}

#[derive(Debug, Deserialize)]
struct ListTasksParams {
    status: Option<TaskStatus>,
    owner: Option<String>,
    #[serde(default = "default_page")]
    page: usize,
    #[serde(default = "default_limit")]
    limit: usize,
}

async fn list_tasks(
    user: AuthUser,
    State(repo): State<Arc<dyn TaskRepository>>,
    Query(params): Query<ListTasksParams>,
) -> Result<Json<PaginatedTasks>, AppError> {
    // Regular users are strictly scoped to their own tasks; admins may view all or filter by owner.
    let owner_filter = match user.role {
        Role::Admin => params.owner,
        Role::User => Some(user.username),
    };

    let page = repo
        .list(TaskQuery {
            owner: owner_filter,
            status: params.status,
            page: params.page,
            limit: params.limit,
        })
        .await?;

    Ok(Json(page))
}

async fn create_task(
    user: AuthUser,
    State(repo): State<Arc<dyn TaskRepository>>,
    AppJson(input): AppJson<CreateTaskInput>,
) -> Result<(StatusCode, Json<Task>), AppError> {
    input.validate()?;
    let task = repo.create(user.username, input).await?;
    Ok((StatusCode::CREATED, Json(task)))
}

async fn get_task(
    user: AuthUser,
    State(repo): State<Arc<dyn TaskRepository>>,
    Path(id): Path<Uuid>,
) -> Result<Json<Task>, AppError> {
    let task = repo
        .get_by_id(id)
        .await?
        .ok_or_else(|| AppError::NotFound(format!("task {id} was not found")))?;

    if !user.can_access_owner(&task.owner) {
        return Err(AppError::Forbidden(
            "you do not have permission to view this task".to_string(),
        ));
    }

    Ok(Json(task))
}

async fn update_task(
    user: AuthUser,
    State(repo): State<Arc<dyn TaskRepository>>,
    Path(id): Path<Uuid>,
    AppJson(input): AppJson<UpdateTaskInput>,
) -> Result<Json<Task>, AppError> {
    input.validate()?;

    let existing = repo
        .get_by_id(id)
        .await?
        .ok_or_else(|| AppError::NotFound(format!("task {id} was not found")))?;

    if !user.can_access_owner(&existing.owner) {
        return Err(AppError::Forbidden(
            "you do not have permission to update this task".to_string(),
        ));
    }

    let updated = repo
        .update(id, input)
        .await?
        .ok_or_else(|| AppError::NotFound(format!("task {id} was not found")))?;

    Ok(Json(updated))
}

async fn delete_task(
    user: AuthUser,
    State(repo): State<Arc<dyn TaskRepository>>,
    Path(id): Path<Uuid>,
) -> Result<StatusCode, AppError> {
    let existing = repo
        .get_by_id(id)
        .await?
        .ok_or_else(|| AppError::NotFound(format!("task {id} was not found")))?;

    if !user.can_access_owner(&existing.owner) {
        return Err(AppError::Forbidden(
            "you do not have permission to delete this task".to_string(),
        ));
    }

    repo.delete(id).await?;
    Ok(StatusCode::NO_CONTENT)
}

async fn admin_stats(
    _admin: AdminUser,
    State(repo): State<Arc<dyn TaskRepository>>,
) -> Result<Json<TaskStats>, AppError> {
    let stats = repo.stats().await?;
    Ok(Json(stats))
}

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/tasks", get(list_tasks).post(create_task))
        .route(
            "/tasks/{id}",
            get(get_task).patch(update_task).delete(delete_task),
        )
        .route("/admin/stats", get(admin_stats))
}
