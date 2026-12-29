<div dir="rtl">

# فصل ۰۰۲: مسیریابی، متدها و Nesting

[English](002_Routing_Methods_and_Nesting_English.md) · [فهرست هندبوک](../README_Persian.md) · [→ فصل ۰۰۱: مقدمه، معماری و راه‌اندازی](../001_Introduction_Architecture_and_Setup/001_Introduction_Architecture_and_Setup_Persian.md) · [بعدی: فصل ۰۰۳ — Extractorها: Path، Query، Header و JSON ←](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. مسیرها را با نحو **Axum 0.8 (`matchit 0.8`)** شامل بخش‌های ایستا، پارامترهای تکی (`/{id}`) و Wildcardهای چندبخشی (`/{*rest}`) ثبت کنید.
2. چندین متد HTTP را با استفاده از `MethodRouter` (`get`، `post`، `put`، `patch`، `delete`، `head`، `options`) روی یک مسیر به‌صورت زنجیره‌ای ترکیب کنید.
3. APIهای بزرگ را با **`Router::nest`**، **`Router::merge`** و نسخه‌بندی **`/api/v1`** بدون تداخل مسیر ساختاردهی کنید.
4. هندلرهای سفارشی **`fallback`** و **`method_not_allowed_fallback`** را برای پاسخ‌های JSON استاندارد `404` و `405` پیاده‌سازی نمایید.

---

## ۱. ساختار درونی `Router` در Axum

Axum الگوهای مسیر ثبت‌شده را به یک **درخت رادیکس فشرده (`matchit 0.8`)** کامپایل می‌کند. از آنجایی که جستجو فقط روی کاراکترهای URI ورودی انجام می‌شود:

- یافتن مسیر در زمان **$O(k)$** انجام می‌شود که $k$ طول مسیر درخواست است — **مستقل از اینکه API شما ۵ مسیر داشته باشد یا ۵٬۰۰۰ مسیر**.
- مسیرهای ایستا همیشه اولویت بالاتری از پارامترهای پویا دارند، و پارامترهای پویا بر Wildcardهای عمومی مقدم هستند.
- تداخل مسیرها (مثلاً ثبت همزمان `/users/{id}` و `/users/{user_id}` روی یک روتر) بلافاصله هنگام ساخت روتر شناسایی شده و در زمان راه‌اندازی Panic می‌دهد تا باگ‌های مبهم مسیریابی هرگز وارد پروداکشن نشوند.

---

## ۲. نحو مسیرها در Axum 0.8 (`matchit 0.8`)

Axum 0.8 از `matchit 0.8` استفاده می‌کند و نحو قدیمی `:param` و `*wildcard` در Axum 0.7 را با نحو آکولادی جایگزین کرده است:

| نوع الگو | نحو در Axum 0.8 | منطبق با | عدم انطباق با |
| :--- | :--- | :--- | :--- |
| **مسیر ایستا** | `/health` | `/health` | `/health/`، `/health/live` |
| **پارامتر تک‌بخشی** | `/users/{id}` | `/users/42`، `/users/alice` | `/users/`، `/users/42/posts` |
| **چند پارامتر** | `/orgs/{org_id}/repos/{repo}` | `/orgs/acme/repos/api` | `/orgs/acme` |
| **پیشوند/پسوند درون‌خطی** | `/files/{name}.json` | `/files/report.json` | `/files/report.xml` |
| **Wildcard چندبخشی** | `/assets/{*path}` | `/assets/css/app.css`، `/assets/a/b/c` | `/assets/` (پسوند خالی) |
| **آکولاد واقعی (Escape)** | `/templates/{{raw}}` | `/templates/{raw}` | `/templates/anything` |

> **اسلش انتهایی (Trailing Slash):** در Axum به‌صورت پیش‌فرض `/users` و `/users/` دو مسیر متفاوت محسوب می‌شوند. در سراسر API یکپارچه عمل کنید (در استاندارد REST معمولاً **بدون اسلش انتهایی** ترجیح داده می‌شود) یا در صورت نیاز به پشتیبانی از کلاینت‌های قدیمی، از `tower_http::normalize_path::NormalizePathLayer` استفاده کنید.

---

## ۳. زنجیره‌سازی متدهای HTTP با `MethodRouter`

هر فراخوانی `.route(path, method_router)` یک مسیر را به یک `MethodRouter` متصل می‌کند. می‌توانید چند فعل HTTP را روی یک مسیر به هم زنجیر کنید:

```rust
use axum::{
    Json, Router,
    extract::Path,
    http::StatusCode,
    routing::{get, post},
};
use serde_json::{Value, json};

pub fn items_router() -> Router {
    Router::new()
        .route("/items", get(list_items).post(create_item))
        .route(
            "/items/{id}",
            get(get_item)
                .put(replace_item)
                .patch(update_item)
                .delete(delete_item),
        )
}

async fn list_items() -> Json<Value> {
    Json(json!({ "items": ["keyboard", "monitor"] }))
}

async fn create_item() -> (StatusCode, Json<Value>) {
    (StatusCode::CREATED, Json(json!({ "created": true })))
}

async fn get_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "id": id, "action": "get" }))
}

async fn replace_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "id": id, "action": "put" }))
}

async fn update_item(Path(id): Path<u64>) -> Json<Value> {
    Json(json!({ "id": id, "action": "patch" }))
}

async fn delete_item(Path(id): Path<u64>) -> StatusCode {
    let _ = id;
    StatusCode::NO_CONTENT
}
```

### پشتیبانی خودکار از `HEAD` و `405 Method Not Allowed`

- هر زمان هندلر `get(...)` ثبت کنید، Axum به‌صورت خودکار درخواست‌های **`HEAD`** را نیز پاسخ می‌دهد (هندلر `GET` اجرا می‌شود و بدنه پاسخ حذف می‌گردد).
- وقتی مسیر پیدا شود اما متد HTTP پشتیبانی نشود (مثلاً `DELETE /items`)، Axum به‌طور خودکار **`405 Method Not Allowed`** را همراه با هدر `Allow` برمی‌گرداند.

---

## ۴. مسیریابی ماژولار: تفاوت `nest` و `merge`

APIهای واقعی خیلی سریع از یک زنجیره تک‌فایلی `Router::new()` بزرگ‌تر می‌شوند. Axum دو ابزار اصلی برای ترکیب روترها دارد:

### ۴.۱ `Router::nest(prefix, sub_router)`

یک زیرروتر کامل را زیر یک پیشوند URL مشترک سوار می‌کند. Axum پیش از ارسال درخواست به زیرروتر، **پیشوند را از URI حذف می‌کند**.

```rust
use axum::{Router, routing::get};

fn users_routes() -> Router {
    Router::new()
        .route("/", get(|| async { "list users" }))
        .route("/{id}", get(|| async { "get user" }))
}

fn orders_routes() -> Router {
    Router::new()
        .route("/", get(|| async { "list orders" }))
        .route("/{id}", get(|| async { "get order" }))
}

pub fn api_v1_router() -> Router {
    Router::new()
        .nest("/users", users_routes())
        .nest("/orders", orders_routes())
}

pub fn app_router() -> Router {
    Router::new()
        .route("/health", get(|| async { "ok" }))
        .nest("/api/v1", api_v1_router())
}
```

مسیرهای نهایی ایجادشده:
- `GET /health`
- `GET /api/v1/users` (و `/api/v1/users/` به مسیر `/` داخل زیرروتر متصل می‌شود)
- `GET /api/v1/users/{id}`
- `GET /api/v1/orders`
- `GET /api/v1/orders/{id}`

> **نکته حیاتی در Axum 0.8:** فراخوانی `.nest("/", sub_router)` در Axum 0.8 باعث **Panic** می‌شود! اگر می‌خواهید مسیرها را در سطح ریشه بدون افزودن پیشوند ترکیب کنید، از **`merge`** استفاده نمایید.

### ۴.۲ `Router::merge(other_router)`

دو روتر را در یک سطح مسطح ادغام می‌کند و تمام مسیرهای `other_router` را به روتر فعلی منتقل می‌کند.

```rust
use axum::{Router, routing::get};

fn health_routes() -> Router {
    Router::new()
        .route("/health/live", get(|| async { "alive" }))
        .route("/health/ready", get(|| async { "ready" }))
}

fn metrics_routes() -> Router {
    Router::new().route("/metrics", get(|| async { "requests_total 42\n" }))
}

pub fn ops_router() -> Router {
    Router::new()
        .merge(health_routes())
        .merge(metrics_routes())
}
```

### چه زمانی از `nest` و چه زمانی از `merge` استفاده کنیم؟

| معیار | استفاده از `nest` | استفاده از `merge` |
| :--- | :--- | :--- |
| **پیشوند URL مشترک** (مثل `/api/v1` یا `/admin`) | بهترین انتخاب (جلوگیری از تکرار پیشوند) | باید پیشوند را در همه مسیرها تکرار کنید |
| **Middleware محدود به یک حوزه** (مثل احراز هویت ادمین روی `/admin/*`) | بسیار تمیز روی زیرروتر اعمال می‌شود | پیش از merge هم قابل اعمال است |
| **ادغام ماژول‌های هم‌سطح در ریشه** | برای `"/"` در Axum 0.8 Panic می‌دهد | کاربرد دقیق `merge` |
| **انواع State متفاوت (`Router<S>`)** | هر دو نیازمند `S` یکسان (یا `.with_state(...)` قبل از ترکیب) هستند | هر دو نیازمند `S` یکسان هستند |

---

## ۵. مسیرهای Wildcard چندبخشی (`/{*rest}`)

زمانی که می‌خواهید زیرمسیرهای چندبخشی را دریافت کنید (مثلاً در پروکسی معکوس، درخت مستندات یا سرویس فایل مجازی)، از `/{*rest}` استفاده کنید:

```rust
use axum::{Json, Router, extract::Path, routing::get};
use serde_json::{Value, json};

pub fn docs_router() -> Router {
    Router::new().route("/docs/{*filepath}", get(serve_doc_path))
}

async fn serve_doc_path(Path(filepath): Path<String>) -> Json<Value> {
    // Request: GET /docs/guides/v1/routing.md
    // `filepath` = "guides/v1/routing.md" (no leading slash)
    Json(json!({ "requested_path": filepath }))
}
```

> **هشدار امنیتی:** هرگز مقدار گرفته‌شده از `/{*filepath}` را مستقیماً به مسیر فایل‌سیستم نچسبانید بدون اینکه آن را Canonicalize کنید و از باقی ماندن درون پوشه مجاز مطمئن شوید (برای جلوگیری از حمله Path Traversal مانند `../../etc/passwd`). برای سرو کردن فایل‌های ایستا در پروداکشن از `tower_http::services::ServeDir` استفاده کنید.

---

## ۶. سفارشی‌سازی `fallback` و `method_not_allowed_fallback`

به‌صورت پیش‌فرض، Axum برای `404 Not Found` و `405 Method Not Allowed` بدنه خالی برمی‌گرداند. در APIهای JSON پروداکشن بهتر است پاسخ خطای ساختاریافته ارسال کنید:

```rust
use axum::{
    Json, Router,
    http::{Method, StatusCode, Uri},
    response::IntoResponse,
    routing::get,
};
use serde_json::json;

async fn api_not_found(method: Method, uri: Uri) -> impl IntoResponse {
    (
        StatusCode::NOT_FOUND,
        Json(json!({
            "error": "not_found",
            "message": format!("No route matched {} {}", method, uri.path())
        })),
    )
}

async fn api_method_not_allowed() -> impl IntoResponse {
    (
        StatusCode::METHOD_NOT_ALLOWED,
        Json(json!({
            "error": "method_not_allowed",
            "message": "HTTP method is not allowed for this endpoint"
        })),
    )
}

pub fn build_api_with_fallbacks() -> Router {
    Router::new()
        .route("/api/v1/ping", get(|| async { "pong" }))
        .method_not_allowed_fallback(api_method_not_allowed)
        .fallback(api_not_found)
}
```

حتی زیرروترهای تودرتو (Nested) نیز می‌توانند `.fallback(...)` اختصاصی خود را داشته باشند؛ برای مثال خطای `404` در `/api/v1/...` به‌صورت JSON و در مسیرهای وب به‌صورت صفحه HTML برگردانده شود.

---

## ۷. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل یک روتر نسخه‌بندی‌شده `/api/v1` را با `nest`، `merge`، پارامترهای `/{id}`، مسیرهای `/{*rest}`، زنجیره‌سازی متدها و fallbackهای JSON سفارشی `404`/`405` می‌سازد و تست می‌کند.

- **فایل منبع:** [002_routing_and_nesting.rs](../examples/src/bin/002_routing_and_nesting.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 002_routing_and_nesting
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 002_routing_and_nesting
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 002_routing_and_nesting -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 002_routing_and_nesting -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 002: Routing, Methods, and Nesting ===
GET    /health                   -> 200 OK
GET    /api/v1/users             -> 200 OK
GET    /api/v1/users/42          -> 200 OK
POST   /api/v1/users             -> 201 Created
GET    /api/v1/files/a/b/c.txt   -> 200 OK
DELETE /health                   -> 405 Method Not Allowed
GET    /api/v1/unknown           -> 404 Not Found
All Chapter 002 self-tests passed!
```

---

## ۸. اشتباهات رایج و تله‌ها

1. **فراخوانی دوبار `.route("/users", get(a)).route("/users", post(b))`:**
   - **نشانه:** Panic در زمان اجرا با پیام `Overlapping method route`.
   - **راه‌حل:** متدها را روی یک `.route("/users", get(a).post(b))` زنجیر کنید.
2. **Nest کردن روی `"/"` (`Router::new().nest("/", sub)`):**
   - **نشانه:** Panic در Axum 0.8 (`Nesting at the root is no longer supported`).
   - **راه‌حل:** از `.merge(sub)` استفاده کنید.
3. **انتظار انطباق `/{*rest}` با پسوند خالی:**
   - **نشانه:** درخواست `GET /files/` هنگام ثبت تنها `/files/{*rest}` کد `404` برمی‌گرداند.
   - **راه‌حل:** در صورت نیاز به مسیر شاخص، مسیر `/files` (یا `/files/`) را جداگانه ثبت کنید.
4. **نام‌گذاری ناهماهنگ پارامترها زیر یک پیشوند مشترک:**
   - **نشانه:** ثبت همزمان `/users/{id}/profile` و `/users/{user_id}/settings` هنگام ساخت روتر Panic می‌دهد زیرا `matchit` نام پارامتر یکسانی را در یک گره درخت الزام می‌کند.
   - **راه‌حل:** نام پارامترها را در مسیرهای هم‌خانواده یکسان نگه دارید (مثلاً همیشه `{user_id}`).

---

## ۹. تمرین‌های عملی

1. **هم‌زیستی API v1 و v2:** یک روتر بسازید که `v1_router()` را زیر `/api/v1` و `v2_router()` را زیر `/api/v2` قرار دهد؛ هر دو مسیرهای `GET /products` و `GET /products/{id}` را با خروجی‌های متفاوت (`version: 1` در برابر `version: 2`) پیاده‌سازی کنند.
2. **Fallback محدود به بخش Admin:** یک زیرروتر `/admin` بسازید که `.fallback(...)` اختصاصی با پاسخ `{"scope": "admin"}` داشته باشد، در حالی که روتر اصلی `{"scope": "public"}` برمی‌گرداند. هر دو را با تست `oneshot` بررسی کنید.
3. **بررسی رفتار متدها:** مسیر `/resources/{id}` را با متدهای `GET`، `PUT` و `DELETE` تعریف کنید و سپس در یک تست، درخواست‌های `HEAD /resources/1` و `PATCH /resources/1` را بفرستید تا پاسخ خودکار `200 OK` بدون بدنه برای `HEAD` و `405 Method Not Allowed` برای `PATCH` را مشاهده کنید.

---

[→ فصل ۰۰۱](../001_Introduction_Architecture_and_Setup/001_Introduction_Architecture_and_Setup_Persian.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۳ — Extractorها: Path، Query، Header و JSON ←](../003_Extractors_Path_Query_Headers_and_Json/003_Extractors_Path_Query_Headers_and_Json_Persian.md)

</div>
