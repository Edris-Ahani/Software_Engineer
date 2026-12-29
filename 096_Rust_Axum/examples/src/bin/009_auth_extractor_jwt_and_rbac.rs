use std::{
    net::SocketAddr,
    time::{SystemTime, UNIX_EPOCH},
};

use axum::{
    Json, Router,
    body::Body,
    extract::{FromRef, FromRequestParts, State},
    http::{Request, StatusCode, header, request::Parts},
    response::{IntoResponse, Response},
    routing::get,
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tower::ServiceExt;

/// Pure-Rust SHA-256 implementation (FIPS 180-4) for zero-dependency HMAC token signing.
fn sha256(data: &[u8]) -> [u8; 32] {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4,
        0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe,
        0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f,
        0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
        0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
        0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
        0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116,
        0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
        0xc67178f2,
    ];

    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
        0x5be0cd19,
    ];

    let bit_len = (data.len() as u64) * 8;
    let mut padded = data.to_vec();
    padded.push(0x80);
    while (padded.len() % 64) != 56 {
        padded.push(0);
    }
    padded.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in padded.chunks_exact(64) {
        let mut w = [0u32; 64];
        for (i, word) in chunk.chunks_exact(4).enumerate() {
            w[i] = u32::from_be_bytes([word[0], word[1], word[2], word[3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }

        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = hh
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);

            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }

        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
        h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g);
        h[7] = h[7].wrapping_add(hh);
    }

    let mut out = [0u8; 32];
    for (i, val) in h.iter().enumerate() {
        out[i * 4..(i + 1) * 4].copy_from_slice(&val.to_be_bytes());
    }
    out
}

fn hmac_sha256(key: &[u8], message: &[u8]) -> [u8; 32] {
    let mut key_block = [0u8; 64];
    if key.len() > 64 {
        let hashed = sha256(key);
        key_block[..32].copy_from_slice(&hashed);
    } else {
        key_block[..key.len()].copy_from_slice(key);
    }

    let mut ipad = [0x36u8; 64];
    let mut opad = [0x5cu8; 64];
    for i in 0..64 {
        ipad[i] ^= key_block[i];
        opad[i] ^= key_block[i];
    }

    let mut inner = Vec::with_capacity(64 + message.len());
    inner.extend_from_slice(&ipad);
    inner.extend_from_slice(message);
    let inner_hash = sha256(&inner);

    let mut outer = Vec::with_capacity(64 + 32);
    outer.extend_from_slice(&opad);
    outer.extend_from_slice(&inner_hash);
    sha256(&outer)
}

fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff = 0u8;
    for (x, y) in a.iter().zip(b.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

fn to_hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push_str(&format!("{byte:02x}"));
    }
    out
}

fn now_unix_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

#[derive(Debug, Clone, PartialEq, Eq)]
enum Role {
    User,
    Admin,
}

impl Role {
    fn as_str(&self) -> &'static str {
        match self {
            Self::User => "user",
            Self::Admin => "admin",
        }
    }

    fn parse(raw: &str) -> Option<Self> {
        match raw {
            "user" => Some(Self::User),
            "admin" => Some(Self::Admin),
            _ => None,
        }
    }
}

#[derive(Clone)]
struct TokenConfig {
    secret: String,
}

impl TokenConfig {
    fn issue_token(&self, subject: &str, role: Role, ttl_secs: u64) -> String {
        let exp = now_unix_secs().saturating_add(ttl_secs);
        self.issue_token_with_exp(subject, role, exp)
    }

    fn issue_token_with_exp(&self, subject: &str, role: Role, exp: u64) -> String {
        let payload = format!("{subject}.{}.{exp}", role.as_str());
        let sig = to_hex(&hmac_sha256(self.secret.as_bytes(), payload.as_bytes()));
        format!("{payload}.{sig}")
    }

    fn verify_token(&self, token: &str) -> Result<AuthUser, AuthError> {
        let parts: Vec<&str> = token.split('.').collect();
        if parts.len() != 4 {
            return Err(AuthError::Unauthorized("malformed bearer token"));
        }

        let (subject, role_str, exp_str, provided_sig) = (parts[0], parts[1], parts[2], parts[3]);
        let payload = format!("{subject}.{role_str}.{exp_str}");
        let expected_sig = to_hex(&hmac_sha256(self.secret.as_bytes(), payload.as_bytes()));

        if !constant_time_eq(expected_sig.as_bytes(), provided_sig.as_bytes()) {
            return Err(AuthError::Unauthorized("invalid token signature"));
        }

        let exp: u64 = exp_str
            .parse()
            .map_err(|_| AuthError::Unauthorized("invalid token expiration"))?;
        if exp <= now_unix_secs() {
            return Err(AuthError::Unauthorized("token has expired"));
        }

        let role =
            Role::parse(role_str).ok_or(AuthError::Unauthorized("unknown role in token"))?;

        Ok(AuthUser {
            subject: subject.to_string(),
            role,
        })
    }
}

#[derive(Clone, FromRef)]
struct AppState {
    tokens: TokenConfig,
}

#[derive(Debug)]
enum AuthError {
    Unauthorized(&'static str),
    Forbidden(&'static str),
}

impl IntoResponse for AuthError {
    fn into_response(self) -> Response {
        let (status, detail) = match self {
            Self::Unauthorized(msg) => (StatusCode::UNAUTHORIZED, msg),
            Self::Forbidden(msg) => (StatusCode::FORBIDDEN, msg),
        };
        (status, Json(json!({ "error": detail }))).into_response()
    }
}

/// Authenticated user extractor verifying `Authorization: Bearer <token>`.
#[derive(Debug, Clone)]
struct AuthUser {
    subject: String,
    role: Role,
}

impl<S> FromRequestParts<S> for AuthUser
where
    TokenConfig: FromRef<S>,
    S: Send + Sync,
{
    type Rejection = AuthError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let auth_header = parts
            .headers
            .get(header::AUTHORIZATION)
            .and_then(|v| v.to_str().ok())
            .ok_or(AuthError::Unauthorized("missing Authorization header"))?;

        let token = auth_header
            .strip_prefix("Bearer ")
            .ok_or(AuthError::Unauthorized("expected Bearer scheme"))?;

        let config = TokenConfig::from_ref(state);
        config.verify_token(token)
    }
}

/// RBAC extractor enforcing that the authenticated caller holds the Admin role.
#[derive(Debug, Clone)]
struct AdminOnly(AuthUser);

impl<S> FromRequestParts<S> for AdminOnly
where
    TokenConfig: FromRef<S>,
    S: Send + Sync,
{
    type Rejection = AuthError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let user = AuthUser::from_request_parts(parts, state).await?;
        if user.role != Role::Admin {
            return Err(AuthError::Forbidden("admin role required"));
        }
        Ok(Self(user))
    }
}

async fn me_handler(user: AuthUser) -> Json<Value> {
    Json(json!({
        "subject": user.subject,
        "role": user.role.as_str()
    }))
}

async fn admin_audit_handler(AdminOnly(admin): AdminOnly) -> Json<Value> {
    Json(json!({
        "status": "authorized",
        "admin": admin.subject
    }))
}

async fn public_status(State(_): State<AppState>) -> &'static str {
    "public-ok"
}

fn demo_token_config() -> TokenConfig {
    TokenConfig {
        secret: "demo-hmac-signing-secret-do-not-use-in-prod".to_string(),
    }
}

pub fn build_router() -> Router {
    let state = AppState {
        tokens: demo_token_config(),
    };

    Router::new()
        .route("/public", get(public_status))
        .route("/me", get(me_handler))
        .route("/admin/audit", get(admin_audit_handler))
        .with_state(state)
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 009_auth_extractor_jwt_and_rbac: In-Process Self-Test ===");
    let app = build_router();
    let cfg = demo_token_config();

    let user_token = cfg.issue_token("alice", Role::User, 300);
    let admin_token = cfg.issue_token("root-admin", Role::Admin, 300);
    let expired_token = cfg.issue_token_with_exp("alice", Role::User, 1);

    // 1. Missing token -> 401
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/me").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::UNAUTHORIZED);
    println!("[PASS] GET /me (no token) -> 401 Unauthorized");

    // 2. Expired token -> 401
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/me")
                .header(header::AUTHORIZATION, format!("Bearer {expired_token}"))
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::UNAUTHORIZED);
    println!("[PASS] GET /me (expired token) -> 401 Unauthorized");

    // 3. Valid user token -> 200 on /me, 403 on /admin/audit
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/me")
                .header(header::AUTHORIZATION, format!("Bearer {user_token}"))
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["subject"], "alice");
    println!("[PASS] GET /me (user token) -> 200 OK ({body})");

    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri("/admin/audit")
                .header(header::AUTHORIZATION, format!("Bearer {user_token}"))
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::FORBIDDEN);
    println!("[PASS] GET /admin/audit (user token) -> 403 Forbidden");

    // 4. Valid admin token -> 200 on /admin/audit
    let res = app
        .oneshot(
            Request::builder()
                .uri("/admin/audit")
                .header(header::AUTHORIZATION, format!("Bearer {admin_token}"))
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let body: Value = serde_json::from_slice(&res.into_body().collect().await?.to_bytes())?;
    assert_eq!(body["admin"], "root-admin");
    println!("[PASS] GET /admin/audit (admin token) -> 200 OK ({body})");

    println!("All 009_auth_extractor_jwt_and_rbac checks passed.");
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
    async fn signed_bearer_auth_and_rbac_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
