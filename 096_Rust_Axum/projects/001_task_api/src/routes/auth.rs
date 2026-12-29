use axum::{
    Json, Router,
    extract::State,
    http::StatusCode,
    routing::{get, post},
};
use serde::{Deserialize, Serialize};

use crate::{
    auth::{AuthUser, TokenService},
    error::{AppError, AppJson},
    state::AppState,
};

#[derive(Debug, Deserialize)]
struct LoginRequest {
    username: String,
    password: String,
}

#[derive(Debug, Serialize)]
struct LoginResponse {
    access_token: String,
    token_type: &'static str,
    expires_in: u64,
    user: AuthUser,
}

async fn login(
    State(tokens): State<TokenService>,
    AppJson(input): AppJson<LoginRequest>,
) -> Result<(StatusCode, Json<LoginResponse>), AppError> {
    let user = tokens
        .authenticate_demo_user(&input.username, &input.password)
        .ok_or_else(|| AppError::Unauthorized("invalid username or password".to_string()))?;

    let access_token = tokens.issue_token(&user);
    Ok((
        StatusCode::OK,
        Json(LoginResponse {
            access_token,
            token_type: "Bearer",
            expires_in: tokens.ttl_secs(),
            user,
        }),
    ))
}

async fn me(user: AuthUser) -> Json<AuthUser> {
    Json(user)
}

pub fn router() -> Router<AppState> {
    Router::new()
        .route("/login", post(login))
        .route("/me", get(me))
}
