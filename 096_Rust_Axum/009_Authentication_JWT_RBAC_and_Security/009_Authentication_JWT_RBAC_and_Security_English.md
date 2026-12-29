# Chapter 009: Authentication, JWT, RBAC, and Security

[Persian](009_Authentication_JWT_RBAC_and_Security_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 008](../008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_English.md) · [Next: Chapter 010](../010_Streaming_SSE_WebSockets_and_Uploads/010_Streaming_SSE_WebSockets_and_Uploads_English.md)

Security in a backend API is not a single middleware you bolt on at the end—it is a layered defense combining cryptographic password storage, stateless or stateful identity verification, compile-time enforced authorization extractors, strict transport/browser headers, and defensive defaults. Axum 0.8 shines here because its extractor system (`FromRequestParts` and `OptionalFromRequestParts`) turns authentication and Role-Based Access Control (RBAC) into **type-level guarantees**: a handler that requires `AdminUser` literally cannot execute unless the caller's credentials and role have already been cryptographically verified.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Hash and verify user passwords safely using **Argon2id** offloaded to Tokio's blocking thread pool (`tokio::task::spawn_blocking`) so hashing never starves async worker threads.
2. Design access/refresh **JWT** flows (HMAC-SHA256 / EdDSA) with strict `exp`, `nbf`, `iss`, `aud`, and algorithm-pinning validation.
3. Build zero-boilerplate **`AuthUser`**, **`OptionalFromRequestParts`** (`Option<AuthUser>`), and **RBAC** extractors (`RequireRole`, `AdminUser`) in Axum 0.8 using native `async fn` in traits (no `#[async_trait]` required).
4. Compare **Extractor-based Auth** vs. **Middleware-based Auth** (`from_fn_with_state` + request extensions) and know when to use each.
5. Harden an Axum 0.8 API with strict **CORS**, **OWASP security headers**, **body size limits**, **rate limiting**, and **constant-time secret comparison**.

---

## 1. Password Hashing with Argon2id (Non-Blocking!)

Never store plaintext passwords, and never use fast hashes (`SHA-256`, `BLAKE3`) for passwords—attackers can test billions of candidates per second on GPUs. The OWASP-recommended standard is **Argon2id** (`argon2` crate), which is memory-hard and resistant to both GPU cracking and side-channel attacks.

### Critical Tokio Rule: Offload Hashing to `spawn_blocking`

Argon2id intentionally consumes 15–100 ms of CPU time per hash. Running it directly inside an `async fn` handler blocks the Tokio worker thread, stalling every other concurrent connection scheduled on that core. Always wrap Argon2id operations in `tokio::task::spawn_blocking`:

```rust
use argon2::{
    Argon2,
    password_hash::{PasswordHash, PasswordHasher, PasswordVerifier, SaltString, rand_core::OsRng},
};

pub async fn hash_password(password: String) -> Result<String, String> {
    tokio::task::spawn_blocking(move || {
        let salt = SaltString::generate(&mut OsRng);
        let argon2 = Argon2::default();
        argon2
            .hash_password(password.as_bytes(), &salt)
            .map(|hash| hash.to_string())
            .map_err(|err| format!("password hashing failed: {err}"))
    })
    .await
    .map_err(|err| format!("blocking task failed: {err}"))?
}

pub async fn verify_password(password: String, expected_phc_hash: String) -> Result<bool, String> {
    tokio::task::spawn_blocking(move || {
        let parsed = PasswordHash::new(&expected_phc_hash)
            .map_err(|err| format!("invalid stored hash format: {err}"))?;
        Ok(Argon2::default()
            .verify_password(password.as_bytes(), &parsed)
            .is_ok())
    })
    .await
    .map_err(|err| format!("blocking task failed: {err}"))?
}
```

### Timing-Attack & Enumeration Hygiene

- **Constant-time verification:** Argon2's `verify_password` compares digests in constant time. If you verify static API keys or webhook HMAC signatures manually, use the `subtle` crate (`ConstantTimeEq`) instead of `==`.
- **Preventing user enumeration:** When a login email does not exist, still run a dummy `verify_password` against a pre-computed Argon2 hash before returning `401 Unauthorized` with a generic message (`"Invalid email or password"`). Otherwise, an attacker can measure response latency (1 ms vs. 40 ms) to harvest registered email addresses.

---

## 2. JWT & Token Architecture in Production

A JSON Web Token (JWT) consists of three Base64URL-encoded segments: `Header.Payload.Signature`. Its payload is **signed (tamper-evident), NOT encrypted**—anyone holding the token can decode the JSON claims, so never place secrets, passwords, or sensitive PII inside JWT claims.

### Access Tokens vs. Refresh Tokens

| Property | Access Token (JWT) | Refresh Token (Opaque / Rotating) |
| :--- | :--- | :--- |
| **Lifetime** | Short (5–15 minutes) | Longer (7–30 days) |
| **Storage (Web)** | Memory or `HttpOnly; Secure; SameSite=Strict` cookie | `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth/refresh` cookie |
| **Verification** | Stateless cryptographic signature check | Stateful DB/Redis lookup of `SHA-256(token)` |
| **Revocation** | Natural expiry (or short denylist by `jti`) | Instant server-side deletion + **refresh token rotation** (reuse detection revokes entire token family) |

### Production JWT Validation Checklist (`jsonwebtoken`)

When using `jsonwebtoken` in production, always enforce explicit validation rules:

```rust
use jsonwebtoken::{Algorithm, DecodingKey, EncodingKey, Header, Validation, decode, encode};
use serde::{Deserialize, Serialize};
use std::time::{SystemTime, UNIX_EPOCH};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Claims {
    pub sub: String,         // User ID (UUID)
    pub role: Role,          // RBAC role
    pub iss: String,         // Issuer (e.g. "api.example.com")
    pub aud: String,         // Audience (e.g. "web-client")
    pub iat: usize,          // Issued-at UNIX timestamp
    pub exp: usize,          // Expiration UNIX timestamp
    pub jti: String,         // Unique token ID for audit/revocation
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Role {
    Viewer,
    Editor,
    Admin,
}

#[derive(Clone)]
pub struct JwtService {
    encoding: EncodingKey,
    decoding: DecodingKey,
    issuer: String,
    audience: String,
    ttl_seconds: u64,
}

impl JwtService {
    pub fn from_secret(secret: &[u8], issuer: &str, audience: &str, ttl_seconds: u64) -> Self {
        Self {
            encoding: EncodingKey::from_secret(secret),
            decoding: DecodingKey::from_secret(secret),
            issuer: issuer.to_owned(),
            audience: audience.to_owned(),
            ttl_seconds,
        }
    }

    pub fn issue(&self, user_id: &str, role: Role) -> Result<String, jsonwebtoken::errors::Error> {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("system clock before UNIX epoch")
            .as_secs();

        let claims = Claims {
            sub: user_id.to_owned(),
            role,
            iss: self.issuer.clone(),
            aud: self.audience.clone(),
            iat: now as usize,
            exp: (now + self.ttl_seconds) as usize,
            jti: uuid::Uuid::new_v4().to_string(),
        };

        // Pin algorithm explicitly (HS256 here; EdDSA/ES256 for multi-service public-key verification)
        encode(&Header::new(Algorithm::HS256), &claims, &self.encoding)
    }

    pub fn verify(&self, token: &str) -> Result<Claims, jsonwebtoken::errors::Error> {
        let mut validation = Validation::new(Algorithm::HS256);
        validation.set_issuer(&[&self.issuer]);
        validation.set_audience(&[&self.audience]);
        validation.validate_exp = true;
        validation.leeway = 30; // 30s clock skew tolerance

        decode::<Claims>(token, &self.decoding, &validation).map(|data| data.claims)
    }
}
```

> **Security Warning (`alg: none` & Key Confusion):** Never trust the `alg` header inside an incoming JWT to select the verification algorithm. Pinning `Validation::new(Algorithm::HS256)` (or `Algorithm::EdDSA`) eliminates algorithm-downgrade and RSA-to-HMAC key-confusion attacks.

---

## 3. Axum 0.8 `AuthUser` & `OptionalFromRequestParts` Extractors

In Axum 0.8, `FromRequestParts` uses **native Rust `async fn` in traits** (edition 2024 / MSRV 1.75+), so you no longer need the `#[async_trait]` macro! Even better, Axum 0.8 introduced **`OptionalFromRequestParts`**, which lets a handler accept `Option<AuthUser>` cleanly for routes that serve both guests and logged-in users (such as public feeds that show extra fields for authenticated callers).

### Implementing `FromRequestParts` and `OptionalFromRequestParts`

```rust
use axum::{
    extract::{FromRef, FromRequestParts, OptionalFromRequestParts},
    http::{StatusCode, header, request::Parts},
    response::{IntoResponse, Response},
    Json,
};
use serde_json::json;

#[derive(Debug, Clone)]
pub struct AuthUser {
    pub user_id: String,
    pub role: Role,
}

#[derive(Debug)]
pub enum AuthError {
    MissingToken,
    InvalidToken,
    Forbidden { required: Role, actual: Role },
}

impl IntoResponse for AuthError {
    fn into_response(self) -> Response {
        let (status, title, detail) = match self {
            Self::MissingToken => (
                StatusCode::UNAUTHORIZED,
                "Unauthorized",
                "Missing Authorization: Bearer <token> header".to_owned(),
            ),
            Self::InvalidToken => (
                StatusCode::UNAUTHORIZED,
                "Unauthorized",
                "Token is malformed, expired, or has an invalid signature".to_owned(),
            ),
            Self::Forbidden { required, actual } => (
                StatusCode::FORBIDDEN,
                "Forbidden",
                format!("Requires role {required:?}, but caller has {actual:?}"),
            ),
        };

        let mut response = (
            status,
            Json(json!({
                "type": "about:blank",
                "title": title,
                "status": status.as_u16(),
                "detail": detail,
            })),
        )
            .into_response();

        if status == StatusCode::UNAUTHORIZED {
            response.headers_mut().insert(
                header::WWW_AUTHENTICATE,
                header::HeaderValue::from_static("Bearer realm=\"api\""),
            );
        }
        response
    }
}

fn extract_bearer_token(parts: &Parts) -> Option<&str> {
    parts
        .headers
        .get(header::AUTHORIZATION)?
        .to_str()
        .ok()?
        .strip_prefix("Bearer ")
        .map(str::trim)
        .filter(|t| !t.is_empty())
}

// Required authentication: rejects anonymous callers with 401 Unauthorized
impl<S> FromRequestParts<S> for AuthUser
where
    S: Send + Sync,
    JwtService: FromRef<S>,
{
    type Rejection = AuthError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let token = extract_bearer_token(parts).ok_or(AuthError::MissingToken)?;
        let jwt = JwtService::from_ref(state);
        let claims = jwt.verify(token).map_err(|_| AuthError::InvalidToken)?;

        Ok(Self {
            user_id: claims.sub,
            role: claims.role,
        })
    }
}

// Optional authentication (Axum 0.8):
// - No header -> Ok(None) (anonymous request allowed)
// - Invalid header -> Err(AuthError::InvalidToken) (fail loudly on broken credentials!)
impl<S> OptionalFromRequestParts<S> for AuthUser
where
    S: Send + Sync,
    JwtService: FromRef<S>,
{
    type Rejection = AuthError;

    async fn from_request_parts(
        parts: &mut Parts,
        state: &S,
    ) -> Result<Option<Self>, Self::Rejection> {
        let Some(token) = extract_bearer_token(parts) else {
            return Ok(None);
        };
        let jwt = JwtService::from_ref(state);
        let claims = jwt.verify(token).map_err(|_| AuthError::InvalidToken)?;

        Ok(Some(Self {
            user_id: claims.sub,
            role: claims.role,
        }))
    }
}
```

Notice the subtle security design in `OptionalFromRequestParts`: if no `Authorization` header is present, the request proceeds as anonymous (`Ok(None)`). If an `Authorization` header **is** present but expired or tampered with, it returns `Err(AuthError::InvalidToken)` (`401`) so the client knows to refresh its token rather than silently seeing guest data!

---

## 4. Type-Safe RBAC Guards (`AdminUser` & `EditorUser`)

Because extractors compose cleanly, we can build specialized role extractors on top of `AuthUser`. Any handler taking `AdminUser` as a parameter enforces both authentication (`401`) and authorization (`403`) before a single line of business logic runs:

```rust
use axum::extract::{FromRef, FromRequestParts};
use axum::http::request::Parts;

#[derive(Debug, Clone)]
pub struct AdminUser(pub AuthUser);

impl<S> FromRequestParts<S> for AdminUser
where
    S: Send + Sync,
    JwtService: FromRef<S>,
{
    type Rejection = AuthError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let user = AuthUser::from_request_parts(parts, state).await?;
        if user.role < Role::Admin {
            return Err(AuthError::Forbidden {
                required: Role::Admin,
                actual: user.role,
            });
        }
        Ok(Self(user))
    }
}

// Handler signature documents AND enforces the exact security requirement:
pub async fn delete_tenant(
    AdminUser(admin): AdminUser,
    axum::extract::Path(tenant_id): axum::extract::Path<String>,
) -> String {
    format!("Admin {} scheduled deletion for tenant {}", admin.user_id, tenant_id)
}
```

### Extractor-Based Auth vs. Middleware-Based Auth

| Approach | How It Works | Pros | Cons |
| :--- | :--- | :--- | :--- |
| **Extractor (`AuthUser` / `AdminUser`)** | Verified directly inside `FromRequestParts` via `FromRef<S>` | Self-documenting handler signature; zero risk of missing extension panics; fine-grained per-route control | If a developer forgets to add `AuthUser` to a private route, that route becomes public |
| **Route-Group Middleware (`route_layer`)** | `middleware::from_fn_with_state` verifies token & inserts `AuthUser` into `req.extensions_mut()` | Entire nested sub-router (`/api/v1/admin/*`) is protected by default (fail-closed) | Handlers must extract `Extension<AuthUser>` (runtime failure if layer is misordered) |
| **Hybrid (Best Practice)** | Apply fail-closed auth middleware to private sub-routers **and** have `AuthUser` read from `parts.extensions` first, falling back to `JwtService` | Fail-closed sub-routers **plus** ergonomic, strongly typed `AuthUser` / `AdminUser` in handlers with zero double-verification | Minimal extra boilerplate in `FromRequestParts` |

---

## 5. Defense-in-Depth: CORS, OWASP Headers, Limits, and Rate Limiting

Authentication alone does not protect an API from browser exploits, payload exhaustion, or brute-force attacks. Layer these defenses via `tower-http` and `axum::extract::DefaultBodyLimit`:

```rust
use axum::{
    Router,
    extract::DefaultBodyLimit,
    http::{HeaderName, HeaderValue, Method, header},
};
use tower::ServiceBuilder;
use tower_http::{
    cors::CorsLayer,
    set_header::SetResponseHeaderLayer,
};

pub fn apply_security_layers(router: Router) -> Router {
    let allowed_origins = [
        "https://app.example.com".parse::<HeaderValue>().unwrap(),
        "http://localhost:5173".parse::<HeaderValue>().unwrap(),
    ];

    let cors = CorsLayer::new()
        .allow_origin(allowed_origins)
        .allow_methods([Method::GET, Method::POST, Method::PATCH, Method::DELETE])
        .allow_headers([header::AUTHORIZATION, header::CONTENT_TYPE, header::ACCEPT])
        .allow_credentials(true);

    let security_headers = ServiceBuilder::new()
        .layer(SetResponseHeaderLayer::overriding(
            header::X_CONTENT_TYPE_OPTIONS,
            HeaderValue::from_static("nosniff"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            header::X_FRAME_OPTIONS,
            HeaderValue::from_static("DENY"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            header::REFERRER_POLICY,
            HeaderValue::from_static("strict-origin-when-cross-origin"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            HeaderName::from_static("content-security-policy"),
            HeaderValue::from_static("default-src 'none'; frame-ancestors 'none'"),
        ))
        .layer(SetResponseHeaderLayer::overriding(
            header::STRICT_TRANSPORT_SECURITY,
            HeaderValue::from_static("max-age=63072000; includeSubDomains; preload"),
        ));

    router
        // Enforce global 2 MiB JSON/body limit (override per-route for large uploads)
        .layer(DefaultBodyLimit::max(2 * 1024 * 1024))
        .layer(cors)
        .layer(security_headers)
}
```

### Rate Limiting Brute-Force Endpoints

Always apply strict IP/key-based rate limiting to `/auth/login`, `/auth/register`, and `/auth/reset-password` (for example with `tower_governor` in-process or Redis sliding-window rate limiting across multiple replicas, plus reverse-proxy limits at Nginx/Traefik). Note that `tower_governor` reads the client IP from `ConnectInfo<SocketAddr>` or a trusted proxy header (`X-Forwarded-For` / `CF-Connecting-IP`)—never blindly trust `X-Forwarded-For` unless your proxy strips and overwrites it!

---

## Runnable Example

Inspect and run the chapter's self-contained executable example: [009_auth_extractor_jwt_and_rbac.rs](../examples/src/bin/009_auth_extractor_jwt_and_rbac.rs).

This example demonstrates:
- Signed token issuance and HMAC verification with expiration checks.
- Custom Axum 0.8 `AuthUser` (`FromRequestParts`) and optional auth (`OptionalFromRequestParts`).
- Role-based access control (`AdminUser` returning `403 Forbidden` for regular users and `200 OK` for admins).
- Security response headers and CORS preflight behavior.

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac
```

Live HTTP server mode (`http://127.0.0.1:3000`):

```bat
cmd /c cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac -- --serve
```

### Linux / macOS

```bash
cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac
cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac -- --serve
```

---

## Common Mistakes & Pitfalls

1. **Combining `CorsLayer::permissive()` or `allow_origin(Any)` with `allow_credentials(true)`:** `tower-http` panics at startup because browsers and the Fetch spec forbid wildcard origins with credentials. Always provide an explicit allowlist of origins loaded from configuration.
2. **Blocking the Tokio runtime with Argon2 / bcrypt:** Hashing passwords directly in an `async fn` stalls concurrent requests on that worker thread. Always wrap CPU-heavy crypto in `tokio::task::spawn_blocking`.
3. **Confusing `401 Unauthorized` with `403 Forbidden`:**
   - Missing, expired, or invalid token -> **`401 Unauthorized`** (+ `WWW-Authenticate: Bearer`).
   - Valid identity, insufficient permissions/role -> **`403 Forbidden`**.
4. **Hardcoding signing secrets or logging `Authorization` headers:** Never commit JWT secrets in source code; load them from environment variables or a secret manager (`SecretString` from the `secrecy` crate prevents accidental `Debug` logging), and ensure `tower_http::trace` does not dump the `Authorization` or `Cookie` header.
5. **Forgetting Resource-Level Authorization (IDOR/BOLA):** RBAC (`Role::Editor`) checks *what role* a user has, not *which resource* they own. Always verify ownership in SQL (`WHERE id = $1 AND owner_id = $2`) so User A cannot edit or delete User B's records.

---

## Mini Practice Exercises

1. **Multi-Role Extractor:** Create a `StaffUser` extractor that permits both `Role::Editor` and `Role::Admin` while rejecting `Role::Viewer` with `403 Forbidden` and anonymous callers with `401 Unauthorized`.
2. **Optional Personalization Endpoint:** Add `GET /api/v1/feed` taking `user: Option<AuthUser>` (via `OptionalFromRequestParts`). Return public items when `user` is `None`, personalized items when `Some(u)`, and `401 Unauthorized` if an invalid `Bearer` token was explicitly sent.
3. **API Key Extractor with Constant-Time Check:** Implement an `ApiKeyGuard` `FromRequestParts` extractor reading `X-API-Key`, comparing it against a key in `AppState` in constant time, and returning an RFC 7807 `401` response on mismatch.
