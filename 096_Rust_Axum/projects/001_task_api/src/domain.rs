use std::time::{SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::error::{AppError, FieldError};

/// Application user role used for RBAC checks.
#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Role {
    User,
    Admin,
}

impl Role {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::User => "user",
            Self::Admin => "admin",
        }
    }

    pub fn parse(raw: &str) -> Option<Self> {
        match raw {
            "user" => Some(Self::User),
            "admin" => Some(Self::Admin),
            _ => None,
        }
    }
}

/// Lifecycle state of a task item.
#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq, Default)]
#[serde(rename_all = "snake_case")]
pub enum TaskStatus {
    #[default]
    Todo,
    InProgress,
    Done,
}

/// Core Task entity persisted by the repository layer.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct Task {
    pub id: Uuid,
    pub owner: String,
    pub title: String,
    pub description: String,
    pub status: TaskStatus,
    pub created_at_unix: u64,
    pub updated_at_unix: u64,
}

/// Input DTO for creating a new task.
#[derive(Debug, Clone, Deserialize)]
pub struct CreateTaskInput {
    pub title: String,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub status: TaskStatus,
}

impl CreateTaskInput {
    pub fn validate(&self) -> Result<(), AppError> {
        let mut errors = Vec::new();
        let trimmed_title = self.title.trim();

        if trimmed_title.len() < 3 {
            errors.push(FieldError::new(
                "title",
                "must contain at least 3 non-whitespace characters",
            ));
        } else if trimmed_title.len() > 120 {
            errors.push(FieldError::new(
                "title",
                "must not exceed 120 characters",
            ));
        }

        if self.description.len() > 2000 {
            errors.push(FieldError::new(
                "description",
                "must not exceed 2000 characters",
            ));
        }

        if errors.is_empty() {
            Ok(())
        } else {
            Err(AppError::Validation(errors))
        }
    }
}

/// Partial update DTO for modifying an existing task.
#[derive(Debug, Clone, Deserialize)]
pub struct UpdateTaskInput {
    pub title: Option<String>,
    pub description: Option<String>,
    pub status: Option<TaskStatus>,
}

impl UpdateTaskInput {
    pub fn validate(&self) -> Result<(), AppError> {
        let mut errors = Vec::new();

        if let Some(title) = &self.title {
            let trimmed = title.trim();
            if trimmed.len() < 3 {
                errors.push(FieldError::new(
                    "title",
                    "must contain at least 3 non-whitespace characters",
                ));
            } else if trimmed.len() > 120 {
                errors.push(FieldError::new(
                    "title",
                    "must not exceed 120 characters",
                ));
            }
        }

        if let Some(description) = &self.description {
            if description.len() > 2000 {
                errors.push(FieldError::new(
                    "description",
                    "must not exceed 2000 characters",
                ));
            }
        }

        if errors.is_empty() {
            Ok(())
        } else {
            Err(AppError::Validation(errors))
        }
    }
}

/// Current Unix timestamp in seconds.
pub fn current_unix_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}
