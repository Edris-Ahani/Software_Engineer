use std::{future::Future, pin::Pin};

use serde::Serialize;
use tokio::sync::RwLock;
use uuid::Uuid;

use crate::{
    domain::{CreateTaskInput, Task, TaskStatus, UpdateTaskInput, current_unix_secs},
    error::AppError,
};

pub type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

/// Filter and pagination parameters for task listing.
#[derive(Debug, Clone)]
pub struct TaskQuery {
    pub owner: Option<String>,
    pub status: Option<TaskStatus>,
    pub page: usize,
    pub limit: usize,
}

/// Paginated task query response.
#[derive(Debug, Clone, Serialize)]
pub struct PaginatedTasks {
    pub items: Vec<Task>,
    pub total: usize,
    pub page: usize,
    pub limit: usize,
}

/// Aggregate task counts for administrative diagnostics.
#[derive(Debug, Clone, Serialize)]
pub struct TaskStats {
    pub total_tasks: usize,
    pub todo: usize,
    pub in_progress: usize,
    pub done: usize,
}

/// Storage port allowing callers to swap in-memory storage for PostgreSQL (SQLx/SeaORM).
pub trait TaskRepository: Send + Sync {
    fn create<'a>(
        &'a self,
        owner: String,
        input: CreateTaskInput,
    ) -> BoxFuture<'a, Result<Task, AppError>>;

    fn get_by_id<'a>(&'a self, id: Uuid) -> BoxFuture<'a, Result<Option<Task>, AppError>>;

    fn list<'a>(&'a self, query: TaskQuery) -> BoxFuture<'a, Result<PaginatedTasks, AppError>>;

    fn update<'a>(
        &'a self,
        id: Uuid,
        input: UpdateTaskInput,
    ) -> BoxFuture<'a, Result<Option<Task>, AppError>>;

    fn delete<'a>(&'a self, id: Uuid) -> BoxFuture<'a, Result<bool, AppError>>;

    fn stats<'a>(&'a self) -> BoxFuture<'a, Result<TaskStats, AppError>>;
}

/// Thread-safe in-memory implementation preserving deterministic insertion order.
#[derive(Default)]
pub struct InMemoryTaskRepository {
    tasks: RwLock<Vec<Task>>,
}

impl InMemoryTaskRepository {
    pub fn new() -> Self {
        Self::default()
    }
}

impl TaskRepository for InMemoryTaskRepository {
    fn create<'a>(
        &'a self,
        owner: String,
        input: CreateTaskInput,
    ) -> BoxFuture<'a, Result<Task, AppError>> {
        Box::pin(async move {
            let now = current_unix_secs();
            let task = Task {
                id: Uuid::new_v4(),
                owner,
                title: input.title.trim().to_string(),
                description: input.description,
                status: input.status,
                created_at_unix: now,
                updated_at_unix: now,
            };

            let mut guard = self.tasks.write().await;
            guard.push(task.clone());
            Ok(task)
        })
    }

    fn get_by_id<'a>(&'a self, id: Uuid) -> BoxFuture<'a, Result<Option<Task>, AppError>> {
        Box::pin(async move {
            let guard = self.tasks.read().await;
            Ok(guard.iter().find(|task| task.id == id).cloned())
        })
    }

    fn list<'a>(&'a self, query: TaskQuery) -> BoxFuture<'a, Result<PaginatedTasks, AppError>> {
        Box::pin(async move {
            let guard = self.tasks.read().await;
            let filtered: Vec<Task> = guard
                .iter()
                .filter(|task| {
                    let owner_matches = query
                        .owner
                        .as_deref()
                        .is_none_or(|owner| task.owner == owner);
                    let status_matches = query
                        .status
                        .is_none_or(|status| task.status == status);
                    owner_matches && status_matches
                })
                .cloned()
                .collect();

            let total = filtered.len();
            let page = query.page.max(1);
            let limit = query.limit.clamp(1, 100);
            let offset = (page - 1).saturating_mul(limit);

            let items = filtered
                .into_iter()
                .skip(offset)
                .take(limit)
                .collect();

            Ok(PaginatedTasks {
                items,
                total,
                page,
                limit,
            })
        })
    }

    fn update<'a>(
        &'a self,
        id: Uuid,
        input: UpdateTaskInput,
    ) -> BoxFuture<'a, Result<Option<Task>, AppError>> {
        Box::pin(async move {
            let mut guard = self.tasks.write().await;
            let Some(task) = guard.iter_mut().find(|t| t.id == id) else {
                return Ok(None);
            };

            if let Some(title) = input.title {
                task.title = title.trim().to_string();
            }
            if let Some(description) = input.description {
                task.description = description;
            }
            if let Some(status) = input.status {
                task.status = status;
            }
            task.updated_at_unix = current_unix_secs();

            Ok(Some(task.clone()))
        })
    }

    fn delete<'a>(&'a self, id: Uuid) -> BoxFuture<'a, Result<bool, AppError>> {
        Box::pin(async move {
            let mut guard = self.tasks.write().await;
            let before = guard.len();
            guard.retain(|task| task.id != id);
            Ok(guard.len() < before)
        })
    }

    fn stats<'a>(&'a self) -> BoxFuture<'a, Result<TaskStats, AppError>> {
        Box::pin(async move {
            let guard = self.tasks.read().await;
            let mut todo = 0;
            let mut in_progress = 0;
            let mut done = 0;

            for task in guard.iter() {
                match task.status {
                    TaskStatus::Todo => todo += 1,
                    TaskStatus::InProgress => in_progress += 1,
                    TaskStatus::Done => done += 1,
                }
            }

            Ok(TaskStats {
                total_tasks: guard.len(),
                todo,
                in_progress,
                done,
            })
        })
    }
}
