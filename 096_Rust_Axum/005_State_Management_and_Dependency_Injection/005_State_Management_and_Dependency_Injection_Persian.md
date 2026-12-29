<div dir="rtl">

# فصل ۰۰۵: مدیریت State و تزریق وابستگی (Dependency Injection)

[English](005_State_Management_and_Dependency_Injection_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۴: پاسخ‌ها، کدهای وضعیت و IntoResponse](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_Persian.md) · [بعدی: فصل ۰۰۶ — مدیریت خطا و اعتبارسنجی ←](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. درک کنید که `Router<S>` چگونه وضعیت مورد نیاز را در سیستم نوع (Type System) ردیابی می‌کند و چرا **`State<S>`** برای وابستگی‌های برنامه به‌مراتب بهتر از **`Extension<T>`** است.
2. داده‌های مشترک را بین Taskهای همزمان به‌صورت کارآمد با **`Clone` + `Arc`**، شمارنده‌های اتمیک و **`RwLock`** (`std::sync` در برابر `tokio::sync`) به اشتراک بگذارید.
3. هندلرهای هر ماژول را با **`axum::extract::FromRef`** از `AppState` سراسری جدا کنید (اصل تفکیک رابط — ISP).
4. **تزریق وابستگی مبتنی بر Trait** (`Arc<dyn Repository>`) را برای نوشتن هندلرهای کاملاً تست‌پذیر بدون زیرساخت خارجی پیاده‌سازی نمایید.

---

## ۱. مقایسه `State<S>` و `Extension<T>`

Axum دو سازوکار برای اشتراک داده با هندلرها ارائه می‌دهد که کاربردهای **کاملاً متفاوتی** دارند:

| ویژگی | **`State<S>`** (`.with_state(state)`) | **`Extension<T>`** (`.layer(Extension(val))`) |
| :--- | :--- | :--- |
| **ایمنی نوع** | **بررسی در زمان کامپایل!** نبود State باعث خطای کامپایل می‌شود. | **جستجو در زمان اجرا!** نبود Extension باعث خطای `500` در زمان اجرا می‌شود. |
| **کارایی** | کلون مستقیم و ارزان (`Arc::clone`)، بدون جستجو در HashMap | جستجوی پویا در `TypeMap` به ازای هر درخواست |
| **کاربرد ایده‌آل** | وابستگی‌های کل برنامه: Pool دیتابیس، Config، کلاینت HTTP، Repositoryها | داده‌های مخصوص هر درخواست از Middleware: کاربر احراز هویت‌شده، Trace ID |

### مدل ذهنی `Router<S>` در سیستم نوع Rust

یک نکته کلیدی که از سردرگمی جلوگیری می‌کند:
- **`Router<S>` یعنی «روتِری که پیش از اجرا همچنان به State از نوع `S` نیاز دارد».**
- وقتی روی `Router<AppState>` متد `.with_state(app_state)` را صدا می‌زنید، Axum آن State را تزریق کرده و **`Router<()>`** (روتِری که دیگر به هیچ Stateای نیاز ندارد) برمی‌گرداند؛ و `axum::serve` فقط `Router<()>` را می‌پذیرد.
- بنابراین اگر `.with_state(app_state)` را فراموش کنید، کامپایلر Rust اجازه اجرای برنامه را نخواهد داد!

---

## ۲. ساختاردهی تمیز `AppState` مشترک

هر نوعی که به `.with_state(...)` داده می‌شود باید `Clone + Send + Sync + 'static` باشد. از آنجا که `Clone` **به ازای هر درخواست ورودی** صدا زده می‌شود، کلون کردن State باید **در زمان $O(1)$ و بدون تخصیص هیپ** انجام شود (فقط افزایش شمارنده ارجاع `Arc`ها یا Poolها).

### الگوی پیشنهادی: ساختار با کلون ارزان (سازگار با `FromRef`)

فیلدهای غیرقابل کلون یا تغییرپذیر را به‌صورت جداگانه در `Arc` بپیچید و `#[derive(Clone)]` را مستقیم روی `AppState` قرار دهید:

```rust
use std::sync::{
    Arc,
    atomic::{AtomicU64, Ordering},
};
use axum::{Json, Router, extract::State, routing::get};
use serde_json::{Value, json};
use tokio::sync::RwLock;

#[derive(Clone)]
pub struct AppConfig {
    pub service_name: Arc<str>,
    pub environment: Arc<str>,
}

#[derive(Clone)]
pub struct AppState {
    pub config: AppConfig,
    pub request_counter: Arc<AtomicU64>,
    pub feature_flags: Arc<RwLock<Vec<String>>>,
}

async fn status_handler(State(state): State<AppState>) -> Json<Value> {
    let count = state.request_counter.fetch_add(1, Ordering::Relaxed) + 1;
    let flags = state.feature_flags.read().await.clone();

    Json(json!({
        "service": state.config.service_name.as_ref(),
        "environment": state.config.environment.as_ref(),
        "requests_served": count,
        "feature_flags": flags,
    }))
}

pub fn build_app(state: AppState) -> Router {
    Router::new()
        .route("/status", get(status_handler))
        .with_state(state)
}
```

### انتخاب بین `std::sync::RwLock` و `tokio::sync::RwLock`

- **از `std::sync::Mutex` / `std::sync::RwLock` استفاده کنید** زمانی که بخش بحرانی کوتاه است (مثل خواندن/نوشتن در یک `HashMap` درون‌حافظه‌ای) و **هیچ `.await`ی داخل قفل وجود ندارد**. پیش از `.await` قفل را آزاد کنید. این قفل بسیار سریع‌تر از قفل Async توکیوست.
- **از `tokio::sync::RwLock` / `tokio::sync::Mutex` فقط زمانی استفاده کنید** که واقعاً مجبور به نگه داشتن قفل در طول یک عملیات `.await` هستید.
- **از `std::sync::atomic::AtomicU64`** برای شمارنده‌ها و پرچم‌های بدون قفل (Lock-Free) بهره ببرید.

---

## ۳. جداسازی وابستگی هندلرها با `FromRef` (زیر-Stateها)

در یک سیستم بزرگ، `AppState` ممکن است شامل Pool دیتابیس، کلاینت Redis، کلیدهای JWT، کلاینت S3 و سرویس ایمیل باشد. اگر هندلر ساده‌ای مانند `/health` یا `/auth/meta` کل `State<AppState>` را بگیرد، به تمام گراف وابستگی برنامه گره می‌خورد که نقض **اصل تفکیک رابط (ISP)** است.

**`axum::extract::FromRef`** این مشکل را به‌شکل کامل حل می‌کند (با فعال کردن feature `macros` روی `axum` یا پیاده‌سازی دستی ۳ خطی):

```rust
use std::sync::Arc;
use axum::{
    Json, Router,
    extract::{FromRef, State},
    routing::get,
};
use serde_json::{Value, json};

#[derive(Clone)]
pub struct DbPool {
    pub dsn: Arc<str>,
}

#[derive(Clone)]
pub struct JwtKeys {
    pub issuer: Arc<str>,
}

#[derive(Clone, FromRef)]
pub struct AppState {
    pub db: DbPool,
    pub jwt: JwtKeys,
}

// This handler ONLY depends on `JwtKeys`, NOT the entire `AppState`!
async fn auth_metadata(State(jwt): State<JwtKeys>) -> Json<Value> {
    Json(json!({ "issuer": jwt.issuer.as_ref() }))
}

// This handler ONLY depends on `DbPool`!
async fn db_info(State(db): State<DbPool>) -> Json<Value> {
    Json(json!({ "dsn": db.dsn.as_ref() }))
}

pub fn build_substate_router(state: AppState) -> Router {
    Router::new()
        .route("/auth/meta", get(auth_metadata))
        .route("/db/info", get(db_info))
        .with_state(state)
}
```

### چرا `FromRef` در معماری تمیز حیاتی است؟

1. **ماژول‌های مستقل و قابل استفاده مجدد:** یک زیرروتر `users` می‌تواند صرفاً `where DbPool: FromRef<S>` را مطالبه کند و هیچ اطلاعی از `AppState` اصلی نداشته باشد.
2. **تست‌های واحد سریع و ایزوله:** برای تست `auth_metadata` کافی است فقط `JwtKeys` را با `.with_state(...)` تزریق کنید، بدون نیاز به ساخت Pool دیتابیس!
3. **بدون هزینه زمان اجرا:** `FromRef::from_ref` به‌صورت ایستا (Static Dispatch) فراخوانی و توسط LLVM Inline می‌شود.

---

## ۴. تزریق وابستگی مبتنی بر Trait (`Arc<dyn Trait>`)

برای ایزوله کردن منطق کسب‌وکار از PostgreSQL یا سرویس‌های خارجی (اصل وارونگی وابستگی — DIP)، ریپازیتوری‌ها را پشت Traitهای غیرهمگام تزریق کنید:

```rust
use std::{future::Future, pin::Pin, sync::Arc};
use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::get,
};
use serde::Serialize;

#[derive(Clone, Serialize)]
pub struct User {
    pub id: u64,
    pub username: String,
}

pub type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

/// Dyn-compatible repository trait for Dependency Injection.
pub trait UserRepository: Send + Sync {
    fn find_by_id(&self, id: u64) -> BoxFuture<'_, Option<User>>;
}

pub struct InMemoryUserRepo;

impl UserRepository for InMemoryUserRepo {
    fn find_by_id(&self, id: u64) -> BoxFuture<'_, Option<User>> {
        Box::pin(async move {
            (id == 1).then(|| User {
                id: 1,
                username: "ada_lovelace".to_owned(),
            })
        })
    }
}

#[derive(Clone)]
pub struct UsersState {
    pub repo: Arc<dyn UserRepository>,
}

async fn get_user(
    State(state): State<UsersState>,
    Path(id): Path<u64>,
) -> Result<Json<User>, StatusCode> {
    state
        .repo
        .find_by_id(id)
        .await
        .map(Json)
        .ok_or(StatusCode::NOT_FOUND)
}

pub fn users_router(repo: Arc<dyn UserRepository>) -> Router {
    Router::new()
        .route("/users/{id}", get(get_user))
        .with_state(UsersState { repo })
}
```

> **مقایسه Dynamic و Static Dispatch:**
> - استفاده از `Arc<dyn UserRepository>` (ارسال پویا) از پخش شدن پارامترهای جنریک `<R: UserRepository>` در تمام `AppState`، روترها و Middlewareها جلوگیری می‌کند و هزینه فراخوانی vtable آن حدود ۱ نانوثانیه است — در برابر یک کوئری چند میلی‌ثانیه‌ای دیتابیس کاملاً ناچیز!
> - جنریک ایستا (`struct AppState<R>`) برای سرویس‌های کوچک خوب است، اما در بک‌اندهای چندماژوله سازمانی `Arc<dyn Trait>` مقیاس‌پذیری بسیار بالاتری دارد.

---

## ۵. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل شامل `AppState`، استخراج زیر-State با `#[derive(FromRef)]`، شمارنده بدون قفل `AtomicU64`، پرچم‌های پویا با `tokio::sync::RwLock` و تزریق وابستگی با `Arc<dyn UserRepository>` است.

- **فایل منبع:** [005_state_and_from_ref.rs](../examples/src/bin/005_state_and_from_ref.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 005_state_and_from_ref
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 005_state_and_from_ref
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 005_state_and_from_ref -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 005_state_and_from_ref -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 005: State Management, FromRef & DI ===
GET  /config        -> 200 OK
GET  /metrics       -> 200 OK (counter incremented)
GET  /users/1       -> 200 OK
GET  /users/999     -> 404 Not Found
All Chapter 005 self-tests passed!
```

---

## ۶. اشتباهات رایج و تله‌ها

1. **نگه داشتن `std::sync::MutexGuard` در طول یک `.await`:**
   - **نشانه:** خطای کامپایل `future cannot be sent between threads safely` (`std::sync::MutexGuard is not Send`).
   - **راه‌حل:** قفل را درون یک بلوک محدود `{ let mut g = map.lock().unwrap(); ... }` بگذارید تا پیش از `.await` آزاد شود، یا در صورت ضرورت واقعی از `tokio::sync::Mutex` استفاده کنید.
2. **قرار دادن مستقیم `String` یا `Vec` بزرگ داخل `AppState` بدون `Arc`:**
   - **نشانه:** تخصیص پنهان حافظه $O(N)$ در *هر درخواست HTTP* زیرا Axum روی هر درخواست `S` را کلون می‌کند!
   - **راه‌حل:** تنظیمات و داده‌های بزرگ تغییرناپذیر را در `Arc<T>` یا `Arc<str>` بپیچید.
3. **استفاده از `Extension<DbPool>` به‌جای `State<DbPool>`:**
   - **نشانه:** حتی در صورت فراموش کردن `.layer(Extension(pool))` برنامه کامپایل می‌شود اما در پروداکشن خطای `500` می‌دهد.
   - **راه‌حل:** همیشه برای وابستگی‌های برنامه از `State<S>` و `.with_state(state)` استفاده کنید.
4. **داشتن دو فیلد با نوع دقیقاً یکسان در `#[derive(FromRef)]`:**
   - **نشانه:** خطای کامپایل به دلیل تداخل پیاده‌سازی `FromRef<AppState>` برای یک نوع مشترک مثل `Arc<str>`.
   - **راه‌حل:** هر وابستگی را در یک Newtype معنادار بپیچید (مانند `struct PrimaryDb(PgPool);` و `struct ReplicaDb(PgPool);`).

---

## ۷. تمرین‌های عملی

1. **زیر-Stateهای Newtype:** یک `AppState` با دو فیلد مجزای `PrimaryUrl(Arc<str>)` و `ReadReplicaUrl(Arc<str>)` بسازید، `FromRef` را derive کنید و دو هندلر بنویسید که هرکدام فقط Newtype مربوط به خود را استخراج کنند.
2. **ذخیره‌ساز CRUD درون‌حافظه‌ای با `RwLock`:** یک `NotesStore` بر پایه `Arc<RwLock<HashMap<u64, String>>>` با مسیرهای `POST /notes`، `GET /notes/{id}` و `DELETE /notes/{id}` پیاده‌سازی کنید به‌طوری‌که هیچ قفلی در طول `.await` نگه داشته نشود.
3. **تست با ریپازیتوری Mock:** یک `MockUserRepo` بنویسید که یک کاربر تست ثابت برگرداند و `users_router(Arc::new(MockUserRepo))` را بدون استفاده از `InMemoryUserRepo` با `oneshot` تست کنید.

---

[→ فصل ۰۰۴](../004_Responses_Status_Codes_and_IntoResponse/004_Responses_Status_Codes_and_IntoResponse_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۶ — مدیریت خطا و اعتبارسنجی ←](../006_Error_Handling_and_Validation/006_Error_Handling_and_Validation_Persian.md)

</div>
