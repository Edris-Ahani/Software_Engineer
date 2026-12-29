<div dir="rtl">

# فصل ۰۰۶: مدیریت خطا و اعتبارسنجی (Error Handling & Validation)

[English](006_Error_Handling_and_Validation_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۵: مدیریت State و تزریق وابستگی](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_Persian.md) · [بعدی: فصل ۰۰۷ — میان‌افزارهای Tower و لایه‌ها ←](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. یک `enum` مرکزی به نام **`AppError`** با **`thiserror`** طراحی کنید که خطاهای دامنه، اعتبارسنجی و زیرساخت را به‌صورت یکپارچه با **`IntoResponse`** به پاسخ HTTP تبدیل کند.
2. ساختار خطای استاندارد **RFC 7807 / RFC 9457 (`application/problem+json`)** را همراه با جزئیات خطای هر فیلد پیاده‌سازی کنید و همزمان از افشای خطاهای داخلی جلوگیری نمایید.
3. `Json<T>` داخلی Axum را درون یک Extractor سفارشی **`AppJson<T>`** / **`ValidatedJson<T>`** بپیچید تا حتی خطاهای نحوی JSON نیز به فرمت `application/problem+json` برگردانده شوند.
4. الگوی **«پارس کن، نه صرفاً اعتبارسنجی» (Parse, Don't Validate)** را با Newtypeهای دامنه ترکیب کنید تا داده‌های نامعتبر هرگز وارد منطق کسب‌وکار نشوند.

---

## ۱. چرا Rejectionهای پیش‌فرض Axum برای پروداکشن کافی نیستند؟

به‌صورت پیش‌فرض، Extractorهای داخلی Axum (`Json<T>`، `Path<T>`، `Query<T>`) هنگام خطای Deserialize بدنه **`text/plain`** برمی‌گردانند (مثلاً `Failed to deserialize the JSON body...`).

در یک API پروداکشن که توسط اپلیکیشن موبایل، وب‌اپلیکیشن یا سرویس‌های شریک مصرف می‌شود:
- هر نوع خطا — چه JSON نامعتبر، چه فیلد گمشده، چه تداخل دامنه (`409`) و چه خطای داخلی دیتابیس (`500`) — باید از **یک قرارداد JSON واحد و قابل پیش‌بینی** پیروی کند.
- خطاهای داخلی زیرساخت (`sqlx::Error`، خطاهای I/O یا Panic) **هرگز نباید** نام جدول‌های SQL، Stack Trace یا کلیدهای محرمانه را به کلاینت افشا کنند، در حالی که باید با جزئیات کامل سمت سرور لاگ شوند.

---

## ۲. قرارداد استاندارد RFC 7807 (`application/problem+json`)

**RFC 7807** (به‌روزرسانی‌شده در RFC 9457) استاندارد صنعتی برای پاسخ‌های خطای HTTP API است:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation Failed",
  "status": 422,
  "detail": "One or more request fields failed validation.",
  "errors": [
    { "field": "email", "message": "must be a valid email address" },
    { "field": "age", "message": "must be between 13 and 120" }
  ]
}
```

به همراه هدر پاسخ: `Content-Type: application/problem+json`.

---

## ۳. خطای مرکزی `AppError` با `thiserror` و `IntoResponse`

یک `enum` مرجع برای لایه مرز HTTP با `thiserror::Error` تعریف کنید:

```rust
use axum::{
    Json,
    extract::rejection::JsonRejection,
    http::{HeaderValue, StatusCode, header},
    response::{IntoResponse, Response},
};
use serde::Serialize;
use thiserror::Error;

#[derive(Debug, Clone, Serialize)]
pub struct FieldViolation {
    pub field: String,
    pub message: String,
}

#[derive(Debug, Serialize)]
pub struct ProblemDetails {
    #[serde(rename = "type")]
    pub problem_type: &'static str,
    pub title: &'static str,
    pub status: u16,
    pub detail: String,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub errors: Vec<FieldViolation>,
}

#[derive(Debug, Error)]
pub enum AppError {
    #[error("resource not found: {0}")]
    NotFound(String),

    #[error("conflict: {0}")]
    Conflict(String),

    #[error("invalid JSON payload")]
    InvalidJson(#[from] JsonRejection),

    #[error("validation failed")]
    Validation(Vec<FieldViolation>),

    #[error("unauthorized")]
    Unauthorized,

    /// Internal unexpected failure: logged server-side, NEVER leaked to client.
    #[error("internal server error")]
    Internal(#[source] Box<dyn std::error::Error + Send + Sync>),
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, problem_type, title, detail, errors) = match self {
            Self::NotFound(msg) => (
                StatusCode::NOT_FOUND,
                "https://api.example.com/problems/not-found",
                "Resource Not Found",
                msg,
                vec![],
            ),
            Self::Conflict(msg) => (
                StatusCode::CONFLICT,
                "https://api.example.com/problems/conflict",
                "Resource Conflict",
                msg,
                vec![],
            ),
            Self::InvalidJson(rejection) => (
                rejection.status(),
                "https://api.example.com/problems/invalid-json",
                "Invalid JSON Payload",
                rejection.body_text(),
                vec![],
            ),
            Self::Validation(violations) => (
                StatusCode::UNPROCESSABLE_ENTITY,
                "https://api.example.com/problems/validation-error",
                "Validation Failed",
                "One or more fields failed validation.".to_owned(),
                violations,
            ),
            Self::Unauthorized => (
                StatusCode::UNAUTHORIZED,
                "https://api.example.com/problems/unauthorized",
                "Unauthorized",
                "Authentication credentials are missing or invalid.".to_owned(),
                vec![],
            ),
            Self::Internal(err) => {
                // In production, emit with `tracing::error!(error = %err, "unhandled internal error")`
                eprintln!("[INTERNAL ERROR] {err}");
                (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    "https://api.example.com/problems/internal-error",
                    "Internal Server Error",
                    "An unexpected internal error occurred.".to_owned(),
                    vec![],
                )
            }
        };

        let body = ProblemDetails {
            problem_type,
            title,
            status: status.as_u16(),
            detail,
            errors,
        };

        let mut response = (status, Json(body)).into_response();
        response.headers_mut().insert(
            header::CONTENT_TYPE,
            HeaderValue::from_static("application/problem+json"),
        );
        response
    }
}
```

اکنون با پیاده‌سازی `IntoResponse` روی `AppError`، می‌توانید در همه هندلرها از عملگر `?` استفاده کنید:

```rust
async fn get_invoice(id: u64) -> Result<Json<serde_json::Value>, AppError> {
    if id == 0 {
        return Err(AppError::NotFound(format!("Invoice {id} does not exist")));
    }
    Ok(Json(serde_json::json!({ "id": id, "status": "paid" })))
}
```

---

## ۴. Extractor سفارشی `ValidatedJson<T>` (یکپارچه‌سازی Rejection و اعتبارسنجی)

به‌جای صدا زدن دستی `.validate()` در ابتدای هر هندلر و دریافت خطای متنی ساده از `axum::Json`، هر دو را در یک **Extractor بومی `FromRequest` در Axum 0.8** ادغام کنید:

```rust
use axum::{
    Json,
    extract::{FromRequest, Request},
};
use serde::de::DeserializeOwned;

pub trait Validatable {
    fn validate(&self) -> Result<(), Vec<FieldViolation>>;
}

pub struct ValidatedJson<T>(pub T);

impl<T, S> FromRequest<S> for ValidatedJson<T>
where
    T: DeserializeOwned + Validatable,
    S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request(req: Request, state: &S) -> Result<Self, Self::Rejection> {
        // 1. Delegate JSON parsing to Axum's Json<T>; map JsonRejection -> AppError::InvalidJson
        let Json(value) = Json::<T>::from_request(req, state).await?;

        // 2. Run domain/input validation; map violations -> AppError::Validation (422)
        value.validate().map_err(AppError::Validation)?;

        Ok(Self(value))
    }
}
```

ببینید هندلر چقدر تمیز و کوتاه می‌شود:

```rust
use serde::Deserialize;

#[derive(Deserialize)]
pub struct RegisterUserRequest {
    pub email: String,
    pub password: String,
    pub age: u8,
}

impl Validatable for RegisterUserRequest {
    fn validate(&self) -> Result<(), Vec<FieldViolation>> {
        let mut violations = Vec::new();

        if !self.email.contains('@') || self.email.trim().len() < 5 {
            violations.push(FieldViolation {
                field: "email".to_owned(),
                message: "must be a valid email address".to_owned(),
            });
        }
        if self.password.len() < 12 {
            violations.push(FieldViolation {
                field: "password".to_owned(),
                message: "must be at least 12 characters long".to_owned(),
            });
        }
        if !(13..=120).contains(&self.age) {
            violations.push(FieldViolation {
                field: "age".to_owned(),
                message: "must be between 13 and 120".to_owned(),
            });
        }

        if violations.is_empty() {
            Ok(())
        } else {
            Err(violations)
        }
    }
}

pub async fn register_user(
    ValidatedJson(payload): ValidatedJson<RegisterUserRequest>,
) -> Result<(StatusCode, Json<serde_json::Value>), AppError> {
    // Guaranteed valid JSON AND valid business constraints before line 1 executes!
    Ok((
        StatusCode::CREATED,
        Json(serde_json::json!({ "registered_email": payload.email })),
    ))
}
```

> **کتابخانه‌های پروداکشن:** در پروژه‌های با تعداد زیاد DTO می‌توانید `ValidatedJson<T>` را به [`validator`](https://crates.io/crates/validator) یا [`garde`](https://crates.io/crates/garde) متصل کنید تا با `#[derive(Validate)]` و ویژگی‌هایی مانند `#[validate(email)]`، `#[validate(length(min = 12))]` و `#[validate(range(min = 13, max = 120))]` قوانین را اعلانی بنویسید.

---

## ۵. الگوی «پارس کن، نه صرفاً اعتبارسنجی» با Newtypeهای دامنه

اعتبارسنجی روی `String` خام فقط در مرز ورودی انجام می‌شود، اما درون لایه دامنه همچنان ممکن است دو `String` (مثل `user_id` و `email`) به اشتباه جابه‌جا شوند. اعتبارسنجی مرزی را با **Newtypeهای اعتبارسنجی‌شده** ترکیب کنید:

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EmailAddress(String);

impl EmailAddress {
    pub fn parse(raw: &str) -> Result<Self, FieldViolation> {
        let normalized = raw.trim().to_ascii_lowercase();
        let is_valid = normalized.len() >= 5
            && normalized.contains('@')
            && !normalized.starts_with('@')
            && !normalized.ends_with('@');

        if is_valid {
            Ok(Self(normalized))
        } else {
            Err(FieldViolation {
                field: "email".to_owned(),
                message: "must be a valid email address".to_owned(),
            })
        }
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}
```

به این ترتیب، هر متدی که `email: EmailAddress` را می‌پذیرد **توسط کامپایلر تضمین می‌شود** که ایمیل نرمال‌سازی و اعتبارسنجی‌شده دریافت کرده است.

---

## ۶. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل `AppError` با فرمت RFC 7807 (`application/problem+json`)، Extractor سفارشی `ValidatedJson<T>` برای خطاهای JSON و اعتبارسنجی فیلدها (`422`)، خطاهای دامنه (`404`/`409`) و خطای داخلی پاک‌سازی‌شده (`500`) را پیاده‌سازی و تست می‌کند.

- **فایل منبع:** [006_error_handling_and_validation.rs](../examples/src/bin/006_error_handling_and_validation.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 006: Error Handling (RFC 7807) & Validation ===
POST /users (valid)             -> 201 Created
POST /users (malformed json)    -> 400 Bad Request | content-type: application/problem+json
POST /users (validation errors) -> 422 Unprocessable Entity | content-type: application/problem+json
GET  /users/999                 -> 404 Not Found | content-type: application/problem+json
GET  /boom                      -> 500 Internal Server Error (sanitized, no leak)
All Chapter 006 self-tests passed!
```

---

## ۷. اشتباهات رایج و تله‌ها

1. **استفاده مستقیم از `anyhow::Error` به‌عنوان نوع خطای HTTP بدون تفکیک 4xx و 5xx:**
   - **نشانه:** همه خطاها به `500 Internal Server Error` تبدیل می‌شوند و معناشناسی REST و منطق Retry کلاینت‌ها خراب می‌شود.
   - **راه‌حل:** از یک `enum` نوع‌ایمن `AppError` (با `thiserror`) برای خطاهای شناخته‌شده `4xx` و یک واریانت `Internal` برای خطاهای غیرمنتظره `5xx` استفاده کنید.
2. **استفاده ناهماهنگ از `400 Bad Request` در برابر `422 Unprocessable Entity`:**
   - **راه‌حل:** برای JSON/هدرهای خراب از `400`، برای `Content-Type` اشتباه از `415` و برای JSON معتبر از نظر نحوی که قوانین تجاری را نقض کرده از `422` استفاده کنید.
3. **باقی ماندن `axum::Json` خام در برخی هندلرها در کنار `AppError`:**
   - **نشانه:** خطاهای تجاری `application/problem+json` برمی‌گردانند، اما JSON خراب همچنان متن ساده برمی‌گرداند!
   - **راه‌حل:** همه هندلرها را روی `AppJson<T>` یا `ValidatedJson<T>` استانداردسازی کنید.
4. **صدا زدن `.unwrap()` یا `.expect()` روی ورودی کاربر داخل هندلرها:**
   - **نشانه:** Panic باعث قطع Task (و بدون `CatchPanicLayer` باعث بسته شدن ناگهانی اتصال TCP بدون پاسخ HTTP) می‌شود.
   - **راه‌حل:** هرگز روی ورودی کاربر unwrap نزنید؛ خطاها را با `?` به `AppError` منتقل کنید.

---

## ۸. تمرین‌های عملی

1. **پوشش `AppPath<T>`:** یک Extractor سفارشی `FromRequestParts` به نام `AppPath<T>` بنویسید که `axum::extract::Path<T>` را بپیچد و `PathRejection` را به `AppError` با کد `400 Bad Request` و فرمت RFC 7807 تبدیل کند.
2. **`ValidatedQuery<T>` سفارشی:** یک Extractor بسازید که `Query<T>` را پارس کند، متد `Validatable::validate` را روی آن اجرا نماید و در صورت `page == 0` یا `limit > 100` پاسخ RFC 7807 با کد `422` برگرداند.
3. **افزودن شناسه ردیابی در `ProblemDetails`:** فیلد `instance: Option<String>` را به `ProblemDetails` اضافه کنید و مقدار آن را از هدر `X-Request-ID` یا مسیر درخواست پر کنید تا تیم پشتیبانی بتواند گزارش خطای کاربر را مستقیم به لاگ سرور متصل کند.

---

[→ فصل ۰۰۵](../005_State_Management_and_Dependency_Injection/005_State_Management_and_Dependency_Injection_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۷ — میان‌افزارهای Tower و لایه‌ها ←](../007_Tower_Middleware_and_Layers/007_Tower_Middleware_and_Layers_Persian.md)

</div>
