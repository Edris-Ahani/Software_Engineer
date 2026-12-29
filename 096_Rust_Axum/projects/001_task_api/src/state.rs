use std::sync::{Arc, atomic::AtomicBool};

use axum::extract::FromRef;

use crate::{
    auth::TokenService,
    config::AppConfig,
    repository::{InMemoryTaskRepository, TaskRepository},
};

/// Shared application state supporting sub-state extraction via `FromRef`.
#[derive(Clone, FromRef)]
pub struct AppState {
    pub config: AppConfig,
    pub tokens: TokenService,
    pub repo: Arc<dyn TaskRepository>,
    pub ready: Arc<AtomicBool>,
}

impl AppState {
    /// Builds an application state backed by `InMemoryTaskRepository`.
    pub fn in_memory(config: AppConfig) -> Self {
        let tokens = TokenService::new(config.token_secret.clone(), config.token_ttl_secs);
        Self {
            config,
            tokens,
            repo: Arc::new(InMemoryTaskRepository::new()),
            ready: Arc::new(AtomicBool::new(true)),
        }
    }
}
