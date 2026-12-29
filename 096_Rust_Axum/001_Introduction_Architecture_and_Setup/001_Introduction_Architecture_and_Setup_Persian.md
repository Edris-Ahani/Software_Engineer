<div dir="rtl">

# فصل ۰۰۱: مقدمه، معماری و راه‌اندازی Axum 0.8

[English](001_Introduction_Architecture_and_Setup_English.md) · [فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۲ — مسیریابی، متدها و Nesting ←](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_Persian.md)

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. جایگاه **Axum 0.8** را در پشته شبکه غیرهمگام (Async) زبان Rust شامل **Tokio**، **Hyper**، **Tower** و **`http`** توضیح دهید.
2. تفاوت‌های معماری **Axum** را با **Actix Web**، **Rocket** و **Loco** تحلیل کنید و برای پروژه‌های واقعی انتخاب درستی داشته باشید.
3. تغییرات شکسته‌ساز (Breaking Changes) و بهبودهای کلیدی **Axum 0.8** و **Rust Edition 2024** را بشناسید.
4. زنجیره ابزار Rust را در ویندوز، مک و لینوکس نصب کنید، یک پروژه Cargo با Axum 0.8 بسازید و نخستین سرویس HTTP را با `axum::serve` اجرا نمایید.

---

## ۱. Axum چیست و چرا به وجود آمد؟

**Axum** یک فریم‌ورک وب ماژولار و ارگونومیک است که توسط تیم رسمی **Tokio** توسعه و نگهداری می‌شود. Axum به‌جای اختراع دوباره یک پارسر HTTP اختصاصی، یک Runtime غیرهمگام جدید یا یک سیستم Middleware جداگانه، مستقیماً روی ستون فقرات استاندارد اکوسیستم شبکه Rust ساخته شده است:

```text
+-------------------------------------------------------------------+
|                      Your Axum Application                        |
|   Handlers (async fn)  ·  Extractors  ·  IntoResponse  ·  State   |
+-------------------------------------------------------------------+
|                            axum 0.8                               |
|        matchit 0.8 Router · Type-Safe Extractors · WebSockets     |
+-------------------------------------------------------------------+
|                       tower & tower-http                          |
|  Service<Request> trait · Layer · Tracing · CORS · Timeout · Auth |
+-------------------------------------------------------------------+
|                           hyper 1.x                               |
|             HTTP/1.1 & HTTP/2 Protocol Engine (zero-copy)         |
+-------------------------------------------------------------------+
|                       tokio (async runtime)                       |
|      Multi-threaded work-stealing executor · TCP/UDP · Timers     |
+-------------------------------------------------------------------+
```

### فلسفه معماری Axum

1. **مسیریابی بدون جادوی ماکرو (Zero Macro-Magic):** مسیرها با توابع معمولی Rust و `Router::new().route(...)` تعریف می‌شوند. در نتیجه، تکمیل خودکار IDE، ریفکتورینگ مطمئن و پیام‌های خطای شفاف کامپایلر بدون پیچیدگی‌های Proc-Macro در اختیار شماست.
2. **استفاده مستقیم از `tower::Service`:** Axum سیستم Middleware اختصاصی ندارد. هر میان‌افزار ساخته‌شده بر پایه Tower (مانند `tower::limit`، `tower::timeout`، `tower_http::trace`، `tower_http::cors`، `tower_http::compression` و حتی سرویس‌های gRPC در `tonic`) مستقیماً با `Router` ترکیب می‌شود.
3. **ایمنی زمان کامپایل بدون Reflection زمان اجرا:** Extractorها پارامترهای مسیر، Query String، هدرها، بدنه JSON و State مشترک را از طریق سیستم Trait در Rust (`FromRequestParts` و `FromRequest`) استخراج می‌کنند. هر امضای نامعتبر در زمان کامپایل رد می‌شود.
4. **کارایی قابل پیش‌بینی:** به دلیل تکیه مستقیم بر `hyper` 1.x، `tokio`، ارسال ایستا (Static Dispatch) و درخت رادیکس بدون تخصیص اضافه (`matchit`)، Axum تأخیر در حد میکروثانیه و مصرف حافظه بسیار پایین در همزمانی بالا ارائه می‌دهد.

---

## ۲. مقایسه فریم‌ورک‌های وب در Rust

انتخاب فریم‌ورک مناسب به ارگونومی تیم، همسویی با اکوسیستم و مقیاس پروژه بستگی دارد:

| معیار | **Axum 0.8** | **Actix Web 4** | **Rocket 0.5** | **Loco** |
| :--- | :--- | :--- | :--- | :--- |
| **تیم و اکوسیستم** | تیم Tokio (بومی روی `tower`) | جامعه Actix (`actix-rt`) | جامعه Rocket | فریم‌ورک شبیه Rails **روی Axum** |
| **Runtime غیرهمگام** | Tokio (چندنخی استاندارد) | Workerهای تک‌نخی per-core روی Tokio | Tokio | Tokio (از طریق Axum) |
| **سبک مسیریابی** | Builder خالص Rust (`Router::route`) | ماکرو (`#[get("/...")]`) یا Builder | DSL سنگین ماکرویی (`#[get("/<id>")]`) | Routerهای Axum + مولدهای CLI |
| **مدل Middleware** | `tower::Service` / `tower::Layer` | اختصاصی (`Transform` / `Service`) | اختصاصی (`Fairing`) | لایه‌های Tower / Axum |
| **همگرایی با gRPC** | یکپارچه با `tonic` (پشته مشترک) | پشته جداگانه | پشته جداگانه | پشته مشترک Axum/Tower |
| **بهترین کاربرد** | APIهای پروداکشن، میکروسرویس‌ها، سرویس‌های پرترافیک | بنچمارک‌های توان عملیاتی، پروژه‌های قدیمی Actix | نمونه‌سازی سریع با ارگونومی ماکرویی | اپلیکیشن‌های CRUD کامل با قراردادهای آماده |

**جمع‌بندی مهندسی:** برای ساخت سرویس‌های بک‌اند مدرن، میکروسرویس‌ها، API Gateway یا سرویس‌های ترکیبی HTTP و gRPC در Rust، **Axum 0.8** انتخاب استاندارد صنعت است زیرا به‌صورت یک‌به‌یک با Tokio، Hyper 1.x، Tower و Tonic همسو است.

---

## ۳. تغییرات مهم در Axum 0.8 و Rust Edition 2024

هنگام مطالعه مقالات قدیمی‌تر مربوط به Axum 0.6 یا 0.7، حتماً به این تغییرات اساسی در **Axum 0.8** توجه کنید:

1. **نحو جدید مسیرها با `matchit 0.8` (تغییر شکسته‌ساز):**
   - در Axum 0.7 از `/:id` و `/*rest` استفاده می‌شد.
   - **در Axum 0.8 باید از `/{id}` و `/{*rest}` استفاده کنید** (همسو با استاندارد OpenAPI و RFC 6570).
   - برای استفاده از آکولاد واقعی در مسیر، آن را به شکل `{{` و `}}` بنویسید.
2. **حذف نیاز به `#[async_trait]` در Extractorها:**
   - تریت‌های `FromRequest`، `FromRequestParts`، `OptionalFromRequest` و `OptionalFromRequestParts` از پشتیبانی بومی `async fn` در Traitها (RPITIT) استفاده می‌کنند. دیگر نیازی به crate اضافه `async-trait` و تخصیص هیپ برای Futureها نیست.
3. **معرفی `OptionalFromRequest` و `OptionalFromRequestParts`:**
   - استفاده از `Option<T>` در Extractorها اکنون به‌وضوح بین *نبود مقدار* (`Ok(None)`) و *نامعتبر بودن مقدار* (پاسخ خطای `4xx`) تفکیک قائل می‌شود و از باگ‌های پنهان جلوگیری می‌کند.
4. **استفاده از `axum::serve` به همراه `tokio::net::TcpListener`:**
   - جایگزین API قدیمی `axum::Server::bind(...)` در Axum 0.6 شده و کنترل صریح‌تری روی Socket و Graceful Shutdown فراهم می‌کند.
5. **سخت‌گیری بیشتر در `Router::nest`:**
   - در Axum 0.8، صدا زدن `nest("/", ...)` باعث Panic می‌شود؛ به جای آن باید از `Router::merge` یا `Router::fallback_service` استفاده کنید.
6. **Rust Edition 2024 (`rustc 1.85+`):**
   - بهبود قوانین Capture در Lifetimeها (`use<..>`)، رزرو کلمه کلیدی `gen`، امنیت بیشتر بلوک‌های `unsafe` و Resolver نسخه ۳ در Cargo.

---

## ۴. نصب Rust و آماده‌سازی محیط توسعه

همیشه برای آخرین دستورالعمل‌های نصب و به‌روزرسانی به مستندات رسمی مراجعه کنید:

- **نصب‌کننده رسمی Rust (`rustup`):** [https://rustup.rs/](https://rustup.rs/)
- **مستندات رسمی Axum:** [https://docs.rs/axum/latest/axum/](https://docs.rs/axum/latest/axum/)
- **راهنمای رسمی Tokio:** [https://tokio.rs/](https://tokio.rs/)

### ویندوز (Windows)

1. ابزار **Visual Studio Build Tools** را با بسته **"Desktop development with C++"** نصب کنید (برای دسترسی به لینک‌کننده MSVC یعنی `link.exe`).
2. فایل `rustup-init.exe` را از [https://rustup.rs/](https://rustup.rs/) دانلود و اجرا کنید یا از طریق `winget` نصب نمایید:

```bat
cmd /c winget install --id Rustlang.Rustup -e
```

3. یک ترمینال جدید باز کنید و مطمئن شوید نسخه کامپایلر **1.85.0 یا جدیدتر** است (الزامی برای Rust Edition 2024):

```bat
cmd /c rustc --version
cmd /c cargo --version
```

### لینوکس (Ubuntu / Debian / Fedora / Arch)

ابتدا لینک‌کننده C (مانند `build-essential` در اوبونتو/دبیان یا `gcc` در فدورا) و سپس `rustup` را نصب کنید:

```bash
sudo apt-get update && sudo apt-get install -y build-essential pkg-config libssl-dev
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

### مک‌او‌اس (macOS)

ابزارهای خط فرمان Xcode و سپس `rustup` را نصب کنید:

```bash
xcode-select --install
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

### ابزارهای پیشنهادی برای توسعه

- **ویرایشگر:** VS Code با افزونه‌های `rust-analyzer`، `Even Better TOML` و `Error Lens` (یا RustRover).
- **کلاینت HTTP:** ابزارهای `curl`، `httpie` یا Bruno/Insomnia.
- **بازاجرای خودکار (اختیاری):** `cargo install cargo-watch` (اجرا با `cargo watch -x run`).

---

## ۵. کالبدشکافی یک اپلیکیشن حداقلی با Axum 0.8

### فایل `Cargo.toml`

```toml
[package]
name = "hello-axum"
version = "0.1.0"
edition = "2024"

[dependencies]
axum = "0.8"
tokio = { version = "1", features = ["full"] }
serde = { version = "1", features = ["derive"] }
```

> **نکته پروداکشن:** در پروژه‌های واقعی، به‌جای `features = ["full"]` برای `tokio` بهتر است فقط قابلیت‌های مورد نیاز مانند `["rt-multi-thread", "macros", "net", "signal", "time"]` را فعال کنید تا زمان کامپایل و تعداد وابستگی‌ها کاهش یابد.

### فایل `src/main.rs`

```rust
use axum::{Json, Router, routing::get};
use serde::Serialize;
use tokio::net::TcpListener;

#[derive(Serialize)]
struct HealthResponse {
    status: &'static str,
    service: &'static str,
}

/// Separate router construction from network binding so integration tests
/// can invoke `build_router()` in-process without opening a TCP port.
pub fn build_router() -> Router {
    Router::new()
        .route("/", get(root_handler))
        .route("/health", get(health_handler))
}

async fn root_handler() -> &'static str {
    "Hello from Axum 0.8!"
}

async fn health_handler() -> Json<HealthResponse> {
    Json(HealthResponse {
        status: "ok",
        service: "hello-axum",
    })
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let app = build_router();
    let listener = TcpListener::bind("127.0.0.1:3000").await?;
    println!("Listening on http://{}", listener.local_addr()?);

    axum::serve(listener, app).await?;
    Ok(())
}
```

### بهترین روش معماری از روز اول

دقت کنید که ساخت `Router` در تابع `build_router() -> Router` از تابع `main()` جدا شده است. این عادت ساده چند مزیت کلیدی دارد:
- **تست‌های یکپارچه فوق‌سریع:** می‌توانید در تست‌ها با `app.oneshot(Request::builder()...)` بدون باز کردن پورت شبکه، کل مسیر را در چند میلی‌ثانیه تست کنید.
- **ترکیب‌پذیری تمیز:** هر ماژول دامنه می‌تواند زیرمسیریاب (Sub-router) خود را بسازد و در `main()` با هم ادغام شوند.
- **جداسازی لایه انتقال (Transport):** تنظیمات TCP، TLS و Graceful Shutdown در `main()` می‌مانند و منطق API مستقل می‌ماند.

---

## ۶. چرخه حیات یک درخواست در Axum

وقتی کلاینت درخواست `GET /health HTTP/1.1` را ارسال می‌کند:

1. **Tokio `TcpListener`** اتصال TCP را می‌پذیرد و به `axum::serve` تحویل می‌دهد.
2. **Hyper** بایت‌های خام TCP را روی یک Task مستقل در Tokio به `http::Request<axum::body::Body>` تبدیل می‌کند.
3. **لایه‌های بیرونی Tower** (مانند Tracing، Timeout، CORS و Rate Limit) درخواست را بررسی یا تغییر می‌دهند.
4. **مسیریاب Axum (درخت رادیکس `matchit 0.8`)** مسیر `/health` و متد `GET` را در زمان $O(k)$ پیدا می‌کند (که $k$ طول مسیر است و مستقل از تعداد کل مسیرهاست).
5. **Extractorها** به ترتیب پارامترها اجرا می‌شوند (ابتدا `FromRequestParts`ها و در پایان حداکثر یک `FromRequest`).
6. **تابع `async fn` هندلر** منطق کسب‌وکار را اجرا می‌کند و هر نوعی که `IntoResponse` را پیاده‌سازی کرده باشد برمی‌گرداند.
7. **بازگشت پاسخ:** لایه‌های بیرونی Tower پاسخ `http::Response` را پردازش می‌کنند و Hyper بایت‌ها را به سمت کلاینت استریم می‌کند.

---

## ۷. مثال قابل اجرا (Runnable Example)

مثال همراه این فصل ساخت یک Router جداشده در Axum 0.8، تست خودکار مسیرهای `/` و `/health` با `tower::ServiceExt::oneshot` و امکان اجرای سرور زنده را نشان می‌دهد.

- **فایل منبع:** [001_hello_axum.rs](../examples/src/bin/001_hello_axum.rs)
- **دایرکتوری کاری:** `096_Rust_Axum/`

### اجرا در حالت پیش‌فرض خودآزما (سریع و بدون مسدود کردن ترمینال)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 001_hello_axum
```

### اجرا در حالت سرور زنده (`--serve`)

**ویندوز (`cmd /c`):**

```bat
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum -- --serve
```

**لینوکس / مک:**

```bash
cargo run --package axum-handbook-examples --bin 001_hello_axum -- --serve
```

### خروجی مورد انتظار (حالت پیش‌فرض خودآزما)

```text
=== Chapter 001: Hello Axum 0.8 ===
GET /       -> 200 OK | body: Hello from Axum 0.8!
GET /health -> 200 OK | body: {"status":"ok","service":"hello-axum"}
GET /nope   -> 404 Not Found
All Chapter 001 self-tests passed!
```

---

## ۸. اشتباهات رایج و تله‌ها

1. **استفاده از نحو Axum 0.7 (`/:id`) در Axum 0.8:**
   - **نشانه:** Panic در زمان شروع برنامه با پیام `Path segments must not start with ':'`.
   - **راه‌حل:** همیشه در Axum 0.8 از `/{id}` و `/{*rest}` استفاده کنید.
2. **مسدود کردن Runtime توکیو داخل هندلرها:**
   - **نشانه:** فراخوانی `std::thread::sleep`، ورودی/خروجی همگام فایل یا هش‌کردن سنگین رمز عبور مستقیماً داخل `async fn` نخ‌های کاری Tokio را قفل کرده و تأخیر کل درخواست‌های همزمان را به‌شدت بالا می‌برد.
   - **راه‌حل:** از `tokio::time::sleep`، I/O غیرهمگام (`tokio::fs` و درایورهای Async دیتابیس) یا `tokio::task::spawn_blocking` برای کارهای CPU-bound استفاده کنید.
3. **فراموش کردن `#[tokio::main]` یا featureهای Tokio:**
   - **نشانه:** خطای کامپایل `cannot find attribute macro main in tokio`.
   - **راه‌حل:** قابلیت‌های `macros` و `rt-multi-thread` (یا `full`) را در `Cargo.toml` برای `tokio` فعال کنید.
4. **کدنویسی ثابت `127.0.0.1` داخل کانتینرهای Docker:**
   - **نشانه:** سرور داخل کانتینر بالا می‌آید اما درخواست‌ها از میزبان با `Connection refused` مواجه می‌شوند.
   - **راه‌حل:** در محیط‌های کانتینری روی `0.0.0.0:3000` گوش دهید و آدرس را از متغیرهای محیطی بخوانید.

---

## ۹. تمرین‌های عملی

1. **اندپوینت اطلاعات نسخه:** به مسیریاب حداقلی یک مسیر `GET /version` اضافه کنید که خروجی JSON شامل `name`، `version` (با ماکروی `env!("CARGO_PKG_VERSION")`) و `rust_edition: "2024"` برگرداند.
2. **تنظیم‌پذیری آدرس اجرا:** تابع `main()` را طوری بازنویسی کنید که متغیرهای محیطی `HOST` (پیش‌فرض `127.0.0.1`) و `PORT` (پیش‌فرض `3000`) را بخواند و در صورت نامعتبر بودن عدد پورت، خطای خوانا برگرداند.
3. **تست درون‌فرآیندی (In-Process):** یک تست `#[tokio::test]` بنویسید که `build_router()` را صدا بزند و بررسی کند `POST /health` کد وضعیت `405 Method Not Allowed` و `GET /health` کد `200 OK` برمی‌گرداند.

---

[فهرست هندبوک](../README_Persian.md) · [بعدی: فصل ۰۰۲ — مسیریابی، متدها و Nesting ←](../002_Routing_Methods_and_Nesting/002_Routing_Methods_and_Nesting_Persian.md)

</div>
