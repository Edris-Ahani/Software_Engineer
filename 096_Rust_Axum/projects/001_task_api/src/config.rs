use std::{env, net::SocketAddr, time::Duration};

/// Runtime configuration loaded from environment variables with safe local defaults.
#[derive(Debug, Clone)]
pub struct AppConfig {
    pub bind_addr: SocketAddr,
    pub token_secret: String,
    pub token_ttl_secs: u64,
    pub request_timeout: Duration,
    pub max_body_bytes: usize,
    pub log_filter: String,
}

impl Default for AppConfig {
    fn default() -> Self {
        Self {
            bind_addr: SocketAddr::from(([127, 0, 0, 1], 3000)),
            token_secret: "local-dev-secret-change-me-in-production".to_string(),
            token_ttl_secs: 3600,
            request_timeout: Duration::from_secs(15),
            max_body_bytes: 64 * 1024,
            log_filter: "task_api=info,tower_http=info".to_string(),
        }
    }
}

impl AppConfig {
    /// Reads configuration overrides from environment variables without panicking on missing values.
    pub fn from_env() -> Self {
        let mut cfg = Self::default();

        if let Ok(raw_addr) = env::var("TASK_API_BIND_ADDR") {
            if let Ok(parsed) = raw_addr.parse::<SocketAddr>() {
                cfg.bind_addr = parsed;
            }
        }

        if let Ok(secret) = env::var("TASK_API_TOKEN_SECRET") {
            if !secret.trim().is_empty() {
                cfg.token_secret = secret;
            }
        }

        if let Ok(raw_ttl) = env::var("TASK_API_TOKEN_TTL_SECS") {
            if let Ok(ttl) = raw_ttl.parse::<u64>() {
                if ttl > 0 {
                    cfg.token_ttl_secs = ttl;
                }
            }
        }

        if let Ok(raw_timeout) = env::var("TASK_API_REQUEST_TIMEOUT_SECS") {
            if let Ok(secs) = raw_timeout.parse::<u64>() {
                if secs > 0 {
                    cfg.request_timeout = Duration::from_secs(secs);
                }
            }
        }

        if let Ok(raw_limit) = env::var("TASK_API_MAX_BODY_BYTES") {
            if let Ok(limit) = raw_limit.parse::<usize>() {
                if limit > 0 {
                    cfg.max_body_bytes = limit;
                }
            }
        }

        if let Ok(filter) = env::var("RUST_LOG") {
            if !filter.trim().is_empty() {
                cfg.log_filter = filter;
            }
        }

        cfg
    }
}
