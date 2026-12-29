use std::{
    collections::HashMap,
    future::Future,
    net::SocketAddr,
    pin::Pin,
    sync::Arc,
};

use axum::{
    Json, Router,
    body::Body,
    extract::{Path, State},
    http::{Method, Request, StatusCode, header},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use http_body_util::BodyExt;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use thiserror::Error;
use tokio::{net::TcpListener, sync::RwLock};
use tower::ServiceExt;

type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
struct Account {
    id: String,
    owner: String,
    balance_cents: i64,
}

#[derive(Debug, Error)]
enum RepoError {
    #[error("account not found: {0}")]
    NotFound(String),
    #[error("insufficient funds in account {account_id}: available={available}, required={required}")]
    InsufficientFunds {
        account_id: String,
        available: i64,
        required: i64,
    },
    #[error("invalid transfer amount: {0}")]
    InvalidAmount(i64),
}

impl IntoResponse for RepoError {
    fn into_response(self) -> Response {
        let status = match self {
            Self::NotFound(_) => StatusCode::NOT_FOUND,
            Self::InsufficientFunds { .. } => StatusCode::CONFLICT,
            Self::InvalidAmount(_) => StatusCode::BAD_REQUEST,
        };
        (status, Json(json!({ "error": self.to_string() }))).into_response()
    }
}

/// Repository port matching the boundary used with SQLx/SeaORM PostgreSQL transactions.
trait AccountRepository: Send + Sync {
    fn get_account<'a>(&'a self, id: &'a str) -> BoxFuture<'a, Result<Account, RepoError>>;
    fn transfer<'a>(
        &'a self,
        from_id: &'a str,
        to_id: &'a str,
        amount_cents: i64,
    ) -> BoxFuture<'a, Result<(Account, Account), RepoError>>;
}

/// Thread-safe in-memory transactional repository with atomic rollback semantics.
struct InMemoryAccountRepository {
    accounts: RwLock<HashMap<String, Account>>,
}

impl InMemoryAccountRepository {
    fn seeded() -> Self {
        let mut map = HashMap::new();
        map.insert(
            "acc-alice".to_string(),
            Account {
                id: "acc-alice".to_string(),
                owner: "Alice".to_string(),
                balance_cents: 10_000,
            },
        );
        map.insert(
            "acc-bob".to_string(),
            Account {
                id: "acc-bob".to_string(),
                owner: "Bob".to_string(),
                balance_cents: 2_500,
            },
        );
        Self {
            accounts: RwLock::new(map),
        }
    }
}

impl AccountRepository for InMemoryAccountRepository {
    fn get_account<'a>(&'a self, id: &'a str) -> BoxFuture<'a, Result<Account, RepoError>> {
        Box::pin(async move {
            let guard = self.accounts.read().await;
            guard
                .get(id)
                .cloned()
                .ok_or_else(|| RepoError::NotFound(id.to_string()))
        })
    }

    fn transfer<'a>(
        &'a self,
        from_id: &'a str,
        to_id: &'a str,
        amount_cents: i64,
    ) -> BoxFuture<'a, Result<(Account, Account), RepoError>> {
        Box::pin(async move {
            if amount_cents <= 0 {
                return Err(RepoError::InvalidAmount(amount_cents));
            }

            // Acquire exclusive write lock to emulate a SERIALIZABLE DB transaction.
            let mut guard = self.accounts.write().await;

            // Validate both accounts on a working copy before committing mutations.
            let mut from_acc = guard
                .get(from_id)
                .cloned()
                .ok_or_else(|| RepoError::NotFound(from_id.to_string()))?;
            let mut to_acc = guard
                .get(to_id)
                .cloned()
                .ok_or_else(|| RepoError::NotFound(to_id.to_string()))?;

            if from_acc.balance_cents < amount_cents {
                // Rollback: guard drops untouched, no partial state is written.
                return Err(RepoError::InsufficientFunds {
                    account_id: from_acc.id,
                    available: from_acc.balance_cents,
                    required: amount_cents,
                });
            }

            from_acc.balance_cents -= amount_cents;
            to_acc.balance_cents += amount_cents;

            // Commit atomically.
            guard.insert(from_acc.id.clone(), from_acc.clone());
            guard.insert(to_acc.id.clone(), to_acc.clone());

            Ok((from_acc, to_acc))
        })
    }
}

#[derive(Clone)]
struct AppState {
    repo: Arc<dyn AccountRepository>,
}

#[derive(Debug, Deserialize)]
struct TransferRequest {
    from_id: String,
    to_id: String,
    amount_cents: i64,
}

async fn get_account_handler(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> Result<Json<Account>, RepoError> {
    let account = state.repo.get_account(&id).await?;
    Ok(Json(account))
}

async fn transfer_handler(
    State(state): State<AppState>,
    Json(input): Json<TransferRequest>,
) -> Result<Json<Value>, RepoError> {
    let (from, to) = state
        .repo
        .transfer(&input.from_id, &input.to_id, input.amount_cents)
        .await?;
    Ok(Json(json!({ "from": from, "to": to })))
}

pub fn build_router() -> Router {
    let state = AppState {
        repo: Arc::new(InMemoryAccountRepository::seeded()),
    };

    Router::new()
        .route("/accounts/{id}", get(get_account_handler))
        .route("/transfers", post(transfer_handler))
        .with_state(state)
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 008_repository_pattern_and_transactions: In-Process Self-Test ===");
    let app = build_router();

    // 1. Atomic transfer succeeds (Alice 10000 -> 7000, Bob 2500 -> 5500)
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/transfers")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(
                    r#"{"from_id":"acc-alice","to_id":"acc-bob","amount_cents":3000}"#,
                ))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["from"]["balance_cents"], 7000);
    assert_eq!(body["to"]["balance_cents"], 5500);
    println!("[PASS] POST /transfers (3000 cents) -> 200 OK (Alice=7000, Bob=5500)");

    // 2. Insufficient funds rolls back cleanly -> 409 Conflict
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .method(Method::POST)
                .uri("/transfers")
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(
                    r#"{"from_id":"acc-alice","to_id":"acc-bob","amount_cents":99999}"#,
                ))?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::CONFLICT);
    println!("[PASS] POST /transfers (99999 cents) -> 409 Conflict (rolled back)");

    // 3. Verify Alice's balance remained untouched at 7000 after rollback
    let res = app
        .oneshot(
            Request::builder()
                .uri("/accounts/acc-alice")
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let alice: Account = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(alice.balance_cents, 7000);
    println!("[PASS] GET /accounts/acc-alice -> balance verified at 7000");

    println!("All 008_repository_pattern_and_transactions checks passed.");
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
    async fn repository_transactions_commit_and_rollback() {
        run_self_test().await.expect("self-test should pass");
    }
}
