<div dir="rtl">

# فصل ۰۰۹: احراز هویت، JWT، کنترل دسترسی مبتنی بر نقش (RBAC) و امنیت

[نسخه انگلیسی](009_Authentication_JWT_RBAC_and_Security_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۰۸](../008_Databases_PostgreSQL_SQLx_and_SeaORM/008_Databases_PostgreSQL_SQLx_and_SeaORM_Persian.md) · [فصل بعدی: فصل ۰۱۰](../010_Streaming_SSE_WebSockets_and_Uploads/010_Streaming_SSE_WebSockets_and_Uploads_Persian.md)

امنیت در یک API بک‌اند صرفاً یک Middleware نیست که در پایان پروژه اضافه شود؛ بلکه دفاع لایه‌به‌لایه است که شامل ذخیره‌سازی رمزنگاری‌شده رمز عبور، بررسی هویت Stateless یا Stateful، کنترل دسترسی تایپ‌سیف در سطح کامپایلر، هدرهای سخت‌گیرانه مرورگر و پیش‌فرض‌های تدافعی می‌شود. فریمورک **Axum 0.8** در این حوزه فوق‌العاده عمل می‌کند، زیرا سیستم Extractor آن (`FromRequestParts` و `OptionalFromRequestParts`) احراز هویت و کنترل دسترسی نقش‌محور (RBAC) را به **تضمین در سطح تایپ** تبدیل می‌کند: یک هندلر که `AdminUser` دریافت می‌کند، اصلاً بدون تایید رمزنگاری‌شده توکن و نقش Admin اجرا نخواهد شد.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. رمزهای عبور را به‌صورت ایمن با **Argon2id** هش و بررسی کنید و محاسبات سنگین CPU آن را به استخر Blocking توکیو (`tokio::task::spawn_blocking`) منتقل کنید تا تردهای Async مسدود نشوند.
2. جریان توکن‌های Access و Refresh مبتنی بر **JWT** (با الگوریتم HMAC-SHA256 یا EdDSA) را همراه با اعتبارسنجی دقیق `exp`، `nbf`، `iss`، `aud` و قفل‌کردن الگوریتم طراحی کنید.
3. Extractorهای **`AuthUser`**، **`OptionalFromRequestParts`** (`Option<AuthUser>`) و **RBAC** (`AdminUser`) را در Axum 0.8 با سینتکس بومی `async fn` در Traitها (بدون نیاز به `#[async_trait]`) پیاده‌سازی کنید.
4. تفاوت **احراز هویت با Extractor** در برابر **Middleware** (`from_fn_with_state` + `Extensions`) و الگوی ترکیبی بهینه را بشناسید.
5. API خود را با **CORS** دقیق، **هدرهای امنیتی OWASP**، **محدودیت حجم بدنه**، **Rate Limiting** و **مقایسه زمان‌ثابت (Constant-Time)** ایمن‌سازی کنید.

---

## ۱. هش کردن رمز عبور با Argon2id (بدون مسدود کردن Tokio)

هرگز رمز عبور را به‌صورت متن خام ذخیره نکنید و هرگز از هش‌های سریع (`SHA-256` یا `BLAKE3`) برای رمز عبور استفاده نکنید؛ زیرا مهاجمان با GPU می‌توانند میلیاردها حدس در ثانیه بزنند. استاندارد پیشنهادی OWASP الگوریتم **Argon2id** (کریت `argon2`) است که حافظه‌محور (Memory-Hard) بوده و در برابر حملات GPU و کانال جانبی مقاوم است.

### قانون حیاتی در Tokio: اجرای Argon2id داخل `spawn_blocking`

الگوریتم Argon2id به‌صورت عمدی بین ۱۵ تا ۱۰۰ میلی‌ثانیه زمان CPU مصرف می‌کند. اجرای مستقیم آن داخل یک `async fn` باعث مسدود شدن ترد Worker توکیو و توقف تمام اتصالات همزمان روی آن هسته می‌شود. همیشه آن را داخل `tokio::task::spawn_blocking` اجرا کنید:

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

### جلوگیری از حملات زمان‌بندی (Timing Attacks) و کشف کاربران (Enumeration)

- **مقایسه زمان‌ثابت:** تابع `verify_password` در Argon2 مقایسه را در زمان ثابت انجام می‌دهد. اگر کلیدهای API ایستا یا امضای HMAC وب‌هوک را دستی بررسی می‌کنید، به‌جای عملگر `==` از کریت `subtle` (`ConstantTimeEq`) استفاده کنید.
- **جلوگیری از User Enumeration:** وقتی ایمیل واردشده هنگام ورود در دیتابیس وجود ندارد، باز هم یک `verify_password` ساختگی روی یک هش Argon2 از پیش محاسبه‌شده اجرا کنید و سپس خطای یکسان `401 Unauthorized` با پیام `"Invalid email or password"` برگردانید. در غیر این صورت مهاجم با مقایسه زمان پاسخ (۱ میلی‌ثانیه در برابر ۴۰ میلی‌ثانیه) متوجه می‌شود کدام ایمیل‌ها ثبت‌نام شده‌اند.

---

## ۲. معماری JWT و توکن‌ها در محیط Production

توکن JWT از سه بخش کدگذاری‌شده Base64URL تشکیل شده است: `Header.Payload.Signature`. بخش Payload صرفاً **امضا شده (مقاوم در برابر دستکاری) است و رمزنگاری نشده است**؛ هرکسی که توکن را داشته باشد می‌تواند JSON داخل آن را بخواند، بنابراین هرگز رمز عبور یا داده‌های حساس محرمانه داخل Claimهای JWT قرار ندهید.

### مقایسه Access Token و Refresh Token

| ویژگی | Access Token (JWT) | Refresh Token (Opaque / چرخشی) |
| :--- | :--- | :--- |
| **عمر توکن** | کوتاه (۵ تا ۱۵ دقیقه) | بلندتر (۷ تا ۳۰ روز) |
| **ذخیره‌سازی در وب** | حافظه یا کوکی `HttpOnly; Secure; SameSite=Strict` | کوکی `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth/refresh` |
| **اعتبارسنجی** | Stateless با بررسی امضای رمزنگاری | Stateful با جستجوی `SHA-256(token)` در دیتابیس یا Redis |
| **ابطال (Revocation)** | انقضای طبیعی (یا لیست ابطال کوتاه‌مدت بر اساس `jti`) | حذف آنی در سرور + **چرخش توکن (Rotation)** و ابطال کل خانواده در صورت استفاده مجدد |

### چک‌لیست اعتبارسنجی JWT در Production (با `jsonwebtoken`)

در محیط Production همیشه قوانین اعتبارسنجی را صریح تنظیم کنید:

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

> **هشدار امنیتی (`alg: none` و اشتباه گرفتن کلید):** هرگز برای انتخاب الگوریتم بررسی، به فیلد `alg` داخل هدر JWT ورودی اعتماد نکنید. قفل کردن صریح `Validation::new(Algorithm::HS256)` (یا `Algorithm::EdDSA`) جلوی حملات تنزل الگوریتم و حملات تبدیل کلید عمومی RSA به کلید متقارن HMAC را می‌گیرد.

---

## ۳. Extractorهای `AuthUser` و `OptionalFromRequestParts` در Axum 0.8

در **Axum 0.8**، تریت `FromRequestParts` از **`async fn` بومی در Traitها** استفاده می‌کند و دیگر نیازی به ماکروی `#[async_trait]` نیست. علاوه بر این، تریت جدید **`OptionalFromRequestParts`** به هندلرها اجازه می‌دهد به‌صورت تمیز و تایپ‌سیف `Option<AuthUser>` دریافت کنند؛ این ویژگی برای مسیرهایی که هم به مهمان و هم به کاربر احراز هویت‌شده سرویس می‌دهند ایده‌آل است.

### پیاده‌سازی `FromRequestParts` و `OptionalFromRequestParts`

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

به نکته امنیتی مهم در `OptionalFromRequestParts` دقت کنید: اگر هدر `Authorization` ارسال نشده باشد، درخواست به‌عنوان مهمان پذیرفته می‌شود (`Ok(None)`). اما اگر هدر ارسال شده باشد و توکن منقضی یا دستکاری شده باشد، خطای صریح `401` برمی‌گرداند تا کلاینت متوجه شود باید توکن را Refresh کند و به‌صورت بی‌سروصدا داده مهمان نبیند.

---

## ۴. نگهبان‌های RBAC تایپ‌سیف (`AdminUser` و `EditorUser`)

چون Extractorها ترکیب‌پذیرند، می‌توانیم Extractorهای نقش‌محور را مستقیماً روی `AuthUser` بسازیم. هر هندلری که پارامتر `AdminUser` بگیرد، پیش از اجرای حتی یک خط منطق تجاری، هم احراز هویت (`401`) و هم مجوز نقش (`403`) را تضمین می‌کند:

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

### مقایسه احراز هویت با Extractor در برابر Middleware

| رویکرد | سازوکار | مزایا | معایب |
| :--- | :--- | :--- | :--- |
| **Extractor (`AuthUser` / `AdminUser`)** | بررسی مستقیم داخل `FromRequestParts` با کمک `FromRef<S>` | امضای هندلر خود-مستند است؛ هیچ خطای نبود Extension در زمان اجرا ندارد؛ کنترل دقیق روی هر مسیر | اگر توسعه‌دهنده فراموش کند `AuthUser` را به یک مسیر خصوصی اضافه کند، آن مسیر عمومی می‌ماند |
| **Middleware گروه مسیر (`route_layer`)** | تابع `middleware::from_fn_with_state` توکن را بررسی و `AuthUser` را در `req.extensions_mut()` قرار می‌دهد | تمام زیرمجموعه یک روتر (`/api/v1/admin/*`) به‌صورت پیش‌فرض محافظت می‌شود (Fail-Closed) | هندلرها باید `Extension<AuthUser>` بگیرند که در صورت جابه‌جایی لایه خطای Runtime می‌دهد |
| **رویکرد ترکیبی (توصیه‌شده)** | اعمال Middleware محافظ روی زیرروتر خصوصی **و** خواندن اولویت‌دار از `parts.extensions` داخل `AuthUser` با Fallback به `JwtService` | هم محافظت پیش‌فرض کل روتر و هم ارگونومی و تایپ‌سیفتی کامل بدون بررسی تکراری توکن | کد اولیه اندکی بیشتر در `FromRequestParts` |

---

## ۵. دفاع در عمق: CORS، هدرهای OWASP، محدودیت حجم و Rate Limiting

احراز هویت به‌تنهایی از API در برابر حملات مرورگر، اشباع حافظه با درخواست‌های حجیم یا حملات Brute-Force محافظت نمی‌کند. این لایه‌ها را با `tower-http` و `DefaultBodyLimit` ترکیب کنید:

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

### محدودسازی نرخ درخواست (Rate Limiting) برای مسیرهای حساس

روی مسیرهای `/auth/login`، `/auth/register` و `/auth/reset-password` حتماً محدودیت نرخ درخواست (مانند `tower_governor` در حافظه یا الگوریتم Sliding Window در Redis برای کلاستر چندنسخه‌ای، همراه با محدودیت Reverse Proxy در Nginx/Traefik) اعمال کنید. هرگز به هدر `X-Forwarded-For` به‌صورت کورکورانه اعتماد نکنید مگر اینکه Reverse Proxy شما مقدار قبلی آن را پاک و بازنویسی کند.

---

## مثال اجرایی

مثال کامل و خودکفای این فصل را بررسی و اجرا کنید: [009_auth_extractor_jwt_and_rbac.rs](../examples/src/bin/009_auth_extractor_jwt_and_rbac.rs).

این مثال موارد زیر را نمایش می‌دهد:
- صدور و اعتبارسنجی توکن امضاشده با HMAC و بررسی زمان انقضا.
- Extractor سفارشی `AuthUser` (`FromRequestParts`) و احراز هویت اختیاری (`OptionalFromRequestParts`) در Axum 0.8.
- کنترل نقش RBAC (`AdminUser` که برای کاربر عادی `403 Forbidden` و برای ادمین `200 OK` برمی‌گرداند).
- هدرهای امنیتی پاسخ و رفتار CORS.

دستورات اجرا از داخل پوشه `096_Rust_Axum/`:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac
```

حالت سرور زنده (`http://127.0.0.1:3000`):

```bat
cmd /c cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac -- --serve
```

### لینوکس و مک (Linux / macOS)

```bash
cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac
cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac -- --serve
```

---

## اشتباهات رایج و دام‌های پرتکرار

1. **ترکیب `CorsLayer::permissive()` یا `allow_origin(Any)` با `allow_credentials(true)`:** کتابخانه `tower-http` در لحظه اجرا Panic می‌کند زیرا استاندارد مرورگرها استفاده همزمان از Origin آزاد و کوکی/Credentials را ممنوع کرده است. همیشه لیست صریح Originهای مجاز را از تنظیمات بخوانید.
2. **مسدود کردن Runtime توکیو با Argon2 یا bcrypt:** هش کردن مستقیم داخل `async fn` تردهای Worker را قفل می‌کند. همیشه عملیات سنگین رمزنگاری را به `tokio::task::spawn_blocking` بسپارید.
3. **اشتباه گرفتن `401 Unauthorized` با `403 Forbidden`:**
   - نبود توکن، منقضی بودن یا نامعتبر بودن امضا -> **`401 Unauthorized`** (همراه با هدر `WWW-Authenticate: Bearer`).
   - هویت معتبر اما نداشتن نقش یا مجوز کافی -> **`403 Forbidden`**.
4. **ثابت‌نویسی کلید امضا یا لاگ کردن هدر `Authorization`:** کلیدهای JWT را هرگز داخل سورس‌کد قرار ندهید؛ از متغیر محیطی یا Secret Manager بخوانید (استفاده از `SecretString` در کریت `secrecy` مانع چاپ شدن اتفاقی در `Debug` می‌شود) و مطمئن شوید `tower_http::trace` هدرهای `Authorization` و `Cookie` را لاگ نمی‌کند.
5. **فراموش کردن مجوز در سطح مالکیت رکورد (IDOR/BOLA):** نقش `Role::Editor` صرفاً نقش کاربر را بررسی می‌کند نه مالکیت یک رکورد خاص را. همیشه در کوئری SQL شرط مالکیت (`WHERE id = $1 AND owner_id = $2`) را نیز بررسی کنید تا کاربر الف نتواند داده‌های کاربر ب را تغییر دهد.

---

## تمرین‌های کوتاه

1. **Extractor چندنقشی:** یک Extractor به نام `StaffUser` بنویسید که هم `Role::Editor` و هم `Role::Admin` را بپذیرد اما `Role::Viewer` را با `403 Forbidden` و کاربر ناشناس را با `401 Unauthorized` رد کند.
2. **مسیر شخصی‌سازی اختیاری:** مسیر `GET /api/v1/feed` را با ورودی `user: Option<AuthUser>` (از طریق `OptionalFromRequestParts`) اضافه کنید؛ در حالت `None` فید عمومی، در حالت `Some(u)` فید شخصی‌سازی‌شده و در صورت ارسال توکن `Bearer` نامعتبر، خطای `401` برگردانید.
3. **نگهبان کلید API با مقایسه زمان‌ثابت:** یک Extractor از نوع `ApiKeyGuard` بنویسید که هدر `X-API-Key` را خوانده، به‌صورت Constant-Time با کلید داخل `AppState` مقایسه کند و در صورت عدم تطابق خطای RFC 7807 با کد `401` برگرداند.

</div>