<div dir="rtl">

# فصل ۰۱۴: کارایی، Graceful Shutdown و استقرار در Production

[نسخه انگلیسی](014_Performance_Graceful_Shutdown_and_Deployment_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۱۳](../013_OpenAPI_Swagger_and_Clean_Architecture/013_OpenAPI_Swagger_and_Clean_Architecture_Persian.md) · [فصل بعدی: فصل ۰۱۵](../015_Capstone_Project_Production_Task_API/015_Capstone_Project_Production_Task_API_Persian.md)

زبان Rust و فریمورک Axum به‌صورت پیش‌فرض توان عملیاتی شگفت‌انگیزی ارائه می‌دهند: ده‌ها هزار درخواست در ثانیه، تاخیر P99 تک‌رقمی بر حسب میلی‌ثانیه و مصرف حافظه حدود ۱۵ تا ۴۰ مگابایت. با این حال، استقرار مطمئن در محیط Production نیازمند تسلط بر چهار اصل عملیاتی است: **انضباط همزمانی Async**، **خاموش شدن ایمن بدون قطعی (Graceful Shutdown)** با سیگنال‌های `SIGINT` و `SIGTERM`، **پروفایل بهینه Release و Docker چندمرحله‌ای با `cargo-chef`** و **استقرار اصولی پشت Nginx، Traefik یا Coolify**.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. از مهم‌ترین قاتل کارایی در Rust Async جلوگیری کنید: مسدود کردن تردهای Worker توکیو یا نگه داشتن قفل Mutex/RwLock روی `.await`.
2. **Graceful Shutdown** چندپلتفرمی (`SIGINT` + `SIGTERM`) را با `axum::serve(...).with_graceful_shutdown(...)` همراه با Readiness Drain و بستن تمیز Pool دیتابیس پیاده‌سازی کنید.
3. پروفایل **`[profile.release]`** بهینه (`lto = "thin"`، `codegen-units = 1`، `strip = true`) را تنظیم کنید و مصالحه حجم و زمان کامپایل را بشناسید.
4. ایمیج‌های Docker سریع، سبک و غیر-Root را با **`cargo-chef`** بسازید تا کش وابستگی‌ها در هر Deploy حفظ شود.
5. سرویس Axum 0.8 را با Zero-Downtime، TLS، وب‌سوکت و SSE پشت **Nginx**، **Traefik** و **Coolify** مستقر کنید.

---

## ۱. انضباط همزمانی و بهینه‌سازی کارایی در Async Rust

### قانون ۱: هرگز قفل (Lock Guard) را روی `.await` نگه ندارید

نگه داشتن `std::sync::MutexGuard` روی `.await` حتی کامپایل نمی‌شود (چون `Send` نیست). حتی در مورد `tokio::sync::RwLock` نیز نگه داشتن قفل هنگام انجام عملیات شبکه یا دیتابیس باعث صف بستن همه درخواست‌های دیگر پشت یک I/O می‌شود:

```rust
use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;

// GOOD: minimize critical section — clone needed value and drop guard BEFORE `.await`
pub async fn lookup_and_fetch(
    cache: &Arc<RwLock<HashMap<String, String>>>,
    key: &str,
) -> Option<String> {
    let cached_url = {
        let guard = cache.read().await;
        guard.get(key).cloned()
    }; // <-- RwLockReadGuard is dropped immediately here!

    if let Some(url) = cached_url {
        tokio::time::sleep(std::time::Duration::from_millis(5)).await; // simulated I/O
        return Some(url);
    }
    None
}
```

### قانون ۲: محاسبات سنگین CPU را به `spawn_blocking` (یا Rayon) منتقل کنید

به‌عنوان یک قاعده سرانگشتی در Tokio، **هیچ کار CPU همزمان طولانی‌تر از حدود ۱۰۰ میکروثانیه** را مستقیم روی ترد Async اجرا نکنید. هش کردن Argon2id، تغییر اندازه تصویر، تولید PDF و پردازش فایل‌های حجیم باید داخل `tokio::task::spawn_blocking` (یا استخر `rayon`) انجام شوند.

### قانون ۳: محدودسازی همزمانی و تنظیم Pool اتصالات

از دیتابیس در برابر هجوم ناگهانی ترافیک با `ConcurrencyLimitLayer` / `Semaphore` محافظت کنید و مقدار `max_connections` در `PgPool` را متناسب با ظرفیت PostgreSQL (معمولاً ۱۰ تا ۳۰ اتصال به ازای هر نسخه API) تنظیم کنید.

### قانون ۴: تنظیم Allocator و اشتراک کلاینت HTTP

- در کانتینرهای لینوکس (به‌ویژه `musl`)، تغییر Allocator سراسری به **`mimalloc`** یا **`tikv-jemallocator`** اغلب تاخیر دم (Tail Latency) و تکه‌تکه شدن حافظه را ۱۵ تا ۳۵ درصد کاهش می‌دهد.
- هرگز در هر درخواست یک `reqwest::Client` جدید نسازید؛ یک نمونه مشترک در `AppState` بسازید تا Pool اتصالات و TLS Sessionها مجدداً استفاده شوند.

---

## ۲. خاموش شدن ایمن در Production (`SIGINT` و `SIGTERM`)

هنگام Rolling Deployment در Kubernetes، Docker یا Coolify، سیستم سیگنال **`SIGTERM`** (و در محیط لوکال `Ctrl+C` یعنی **`SIGINT`**) می‌فرستد. اگر پروسه فوراً متوقف شود، درخواست‌های در حال اجرا و تراکنش‌های دیتابیس نیمه‌کاره قطع شده و کاربران خطای `502 Bad Gateway` می‌بینند.

با `axum::serve(...).with_graceful_shutdown(...)` سرور پذیرش اتصالات جدید را متوقف می‌کند، پروب `/health/ready` را به `503` تغییر می‌دهد، منتظر اتمام درخواست‌های جاری می‌ماند و سپس Pool دیتابیس را به‌صورت تمیز می‌بندد:

```rust
use axum::Router;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;
use tokio::net::TcpListener;
use tokio::signal;

pub async fn serve_with_graceful_shutdown(
    listener: TcpListener,
    app: Router,
    is_ready: Arc<AtomicBool>,
) -> std::io::Result<()> {
    axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal(is_ready))
        .await
}

async fn shutdown_signal(is_ready: Arc<AtomicBool>) {
    let ctrl_c = async {
        signal::ctrl_c()
            .await
            .expect("failed to install Ctrl+C signal handler");
    };

    #[cfg(unix)]
    let terminate = async {
        signal::unix::signal(signal::unix::SignalKind::terminate())
            .expect("failed to install SIGTERM signal handler")
            .recv()
            .await;
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => tracing::info!("received SIGINT (Ctrl+C); initiating graceful shutdown"),
        _ = terminate => tracing::info!("received SIGTERM; initiating graceful shutdown"),
    }

    // Flip readiness probe to 503 immediately so upstream proxies stop routing new traffic
    is_ready.store(false, Ordering::Release);

    // Optional short grace delay in Kubernetes so kube-proxy/ingress endpoints propagate
    tokio::time::sleep(Duration::from_millis(500)).await;
}
```

پس از بازگشت `axum::serve(...).await`، اتصالات دیتابیس را با `pool.close().await` ببندید و Spanهای OpenTelemetry را Flush کنید.

---

## ۳. پروفایل Release بهینه (`Cargo.toml`)

باینری Production را همیشه با `cargo build --release` و تنظیمات زیر در ریشه `Cargo.toml` بسازید:

```toml
[profile.release]
opt-level = 3          # Maximum runtime speed
lto = "thin"           # Cross-crate Link-Time Optimization with much faster builds than "fat"
codegen-units = 1      # Maximize LLVM inlining and optimization across the binary
strip = true           # Strip debug symbols to shrink container image size dramatically
panic = "abort"        # Smaller binary & zero unwinding overhead (note: disables CatchPanicLayer unwinding!)
```

> **نکته مهم (`panic = "abort"` در برابر `CatchPanicLayer`):** اگر از `tower_http::catch_panic::CatchPanicLayer` برای تبدیل Panicهای ناخواسته هندلرها به کد `500` بدون کرش کل سرور استفاده می‌کنید، مقدار پیش‌فرض `panic = "unwind"` را حفظ کنید و `lto = "thin"`، `codegen-units = 1` و `strip = true` را نگه دارید.

---

## ۴. Dockerfile چندمرحله‌ای سریع با `cargo-chef`

در یک Dockerfile ساده، تغییر حتی یک خط در `src/main.rs` باعث کامپایل مجدد تمام ۲۵۰ وابستگی (۵ تا ۱۰ دقیقه) می‌شود. ابزار **`cargo-chef`** ابتدا فایل `recipe.json` را از وابستگی‌ها می‌سازد، وابستگی‌ها را در یک لایه کش‌شده کامپایل می‌کند و در استقرارهای بعدی فقط کد خودتان (در کمتر از ۲۰ ثانیه) کامپایل می‌شود:

```dockerfile
# syntax=docker/dockerfile:1

# --- Stage 1: Compute dependency recipe ---
FROM lukemathwalker/cargo-chef:latest-rust-1.85-bookworm AS chef
WORKDIR /app

FROM chef AS planner
COPY . .
RUN cargo chef prepare --recipe-path recipe.json

# --- Stage 2: Build and cache third-party dependencies, then compile app ---
FROM chef AS builder
COPY --from=planner /app/recipe.json recipe.json
# Cached unless Cargo.toml / Cargo.lock changes!
RUN cargo chef cook --release --recipe-path recipe.json

COPY . .
RUN cargo build --release --bin task-api

# --- Stage 3: Minimal, hardened non-root runtime image (~80 MB) ---
FROM debian:bookworm-slim AS runtime
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --no-create-home appuser

COPY --from=builder /app/target/release/task-api /usr/local/bin/task-api

USER appuser
ENV RUST_LOG=info,tower_http=info
ENV BIND_ADDR=0.0.0.0:8080
EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8080/health/ready || exit 1

ENTRYPOINT ["/usr/local/bin/task-api"]
```

> **نکته `ca-certificates`:** اگر سرور Axum شما درخواست‌های HTTPS خروجی (OAuth، درگاه پرداخت، S3 یا Webhook) ارسال می‌کند، حتماً `ca-certificates` را در مرحله Runtime نصب کنید.

---

## ۵. استقرار پشت Nginx، Traefik و Coolify

هرگز HTTP خام را بدون TLS مستقیم روی اینترنت عمومی باز نکنید. در Production، عملیات TLS Termination را به Reverse Proxy بسپارید و ترافیک را از شبکه داخلی به Axum (`0.0.0.0:8080`) هدایت کنید.

### گزینه اول: Nginx (پشتیبانی کامل از HTTP/2، وب‌سوکت و SSE)

```nginx
upstream axum_backend {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    ssl_certificate     /etc/letsencrypt/live/api.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.example.com/privkey.pem;

    client_max_body_size 10m;

    location / {
        proxy_pass http://axum_backend;
        proxy_http_version 1.1;

        # Preserve client metadata for logging & rate limiting
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Enable WebSocket upgrades
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";

        # Critical for SSE real-time streaming (disable proxy buffering)
        proxy_buffering off;
        proxy_read_timeout 300s;
    }
}
```

### گزینه دوم: Traefik (برچسب‌های Docker Compose با Let's Encrypt خودکار)

```yaml
services:
  api:
    build: .
    restart: unless-stopped
    stop_grace_period: 30s
    environment:
      BIND_ADDR: "0.0.0.0:8080"
      RUST_LOG: "info,tower_http=info"
      DATABASE_URL: "${DATABASE_URL}"
      JWT_SECRET: "${JWT_SECRET}"
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.task-api.rule=Host(`api.example.com`)"
      - "traefik.http.routers.task-api.entrypoints=websecure"
      - "traefik.http.routers.task-api.tls.certresolver=letsencrypt"
      - "traefik.http.services.task-api.loadbalancer.server.port=8080"
      - "traefik.http.services.task-api.loadbalancer.healthcheck.path=/health/ready"
      - "traefik.http.services.task-api.loadbalancer.healthcheck.interval=10s"
      # Flush immediately for SSE streaming
      - "traefik.http.services.task-api.loadbalancer.responseforwarding.flushinterval=1ms"
```

### گزینه سوم: چک‌لیست استقرار بدون قطعی (Zero-Downtime) در Coolify

پلتفرم **Coolify** در لایه زیرین از Traefik استفاده می‌کند و مستقیماً از روی `Dockerfile` پروژه را می‌سازد:
1. گزینه **Build Pack: Dockerfile** را انتخاب کرده و مسیر `Dockerfile` چندمرحله‌ای با `cargo-chef` را معرفی کنید.
2. مقدار **Ports Exposes** را روی `8080` بگذارید و Axum را روی `0.0.0.0:8080` بایند کنید (داخل Docker هرگز روی `127.0.0.1` بایند نکنید وگرنه Traefik به کانتینر دسترسی نخواهد داشت!).
3. در بخش **Healthcheck**، مسیر `/health/ready`، پورت `8080`، بازه `10s` و کد `200` را تنظیم کنید. با این تنظیم، Coolify ابتدا کانتینر جدید را بالا می‌آورد، پس از دریافت `200 OK` ترافیک Traefik را بدون قطعی منتقل کرده و سپس `SIGTERM` را به کانتینر قدیمی می‌فرستد تا درخواست‌های جاری به‌صورت ایمن تمام شوند.
4. مقادیر `DATABASE_URL`، `JWT_SECRET` و `RUST_LOG` را در پنل **Environment Variables** تنظیم کنید (و تیک Runtime-only را بزنید تا اسرار داخل لایه‌های Docker ثبت نشوند).

---

## مثال اجرایی

مثال اجرایی این فصل را بررسی و اجرا کنید: [014_graceful_shutdown_and_concurrency.rs](../examples/src/bin/014_graceful_shutdown_and_concurrency.rs).

این مثال موارد زیر را نمایش می‌دهد:
- انتقال کارهای سنگین CPU به `tokio::task::spawn_blocking`.
- کنترل همزمانی (`ConcurrencyLimitLayer` / `Semaphore`) و شمارنده‌های بدون قفل Atomic.
- اجرای واقعی `axum::serve(...).with_graceful_shutdown(...)` با سیگنال توقف برنامه‌نویسی‌شده (و `SIGINT`/`SIGTERM` در حالت `--serve`) و اتمام ایمن درخواست‌های جاری.

دستورات اجرا از داخل پوشه `096_Rust_Axum/`:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency
cmd /c cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency -- --serve
```

### لینوکس و مک (Linux / macOS)

```bash
cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency
cargo run --package axum-handbook-examples --bin 014_graceful_shutdown_and_concurrency -- --serve
```

---

## اشتباهات رایج و دام‌های پرتکرار

1. **بایند کردن روی `127.0.0.1:8080` داخل Docker:** آدرس Loopback داخل کانتینر از بیرون و از سمت Traefik/Nginx در دسترس نیست. همیشه از `0.0.0.0:8080` استفاده کنید.
2. **اجرای باینری `debug` در Production:** نسخه Debug فاقد بهینه‌سازی‌های LLVM است و می‌تواند **۱۰ تا ۳۰ برابر کندتر** از `--release` باشد.
3. **استفاده همزمان از `panic = "abort"` و `CatchPanicLayer`:** لایه `CatchPanicLayer` به `catch_unwind` وابسته است و با `abort` کار نمی‌کند.
4. **نادیده گرفتن `SIGTERM` در Docker/Kubernetes:** گوش دادن صرف به `tokio::signal::ctrl_c()` فقط `SIGINT` را می‌گیرد و کانتینر پس از ۱۰ ثانیه با `SIGKILL` کشته می‌شود. روی Unix حتماً هر دو سیگنال `SIGINT` و `SIGTERM` را مدیریت کنید.
5. **اجرای کانتینر با کاربر `root`:** در مرحله Runtime همیشه یک کاربر غیر-Root (`appuser`) تعریف کنید.

---

## تمرین‌های کوتاه

1. **محافظ Timeout برای Drain:** روی `axum::serve(...).with_graceful_shutdown(...)` مکانیزمی اضافه کنید که اگر پس از دریافت سیگنال توقف یک کلاینت وب‌سوکت تا ۱۵ ثانیه اتصال را نبست، سرور هشدار لاگ کرده و به‌جای معطل ماندن تا `SIGKILL` خارج شود.
2. **بنچمارک `spawn_blocking`:** مسیر `GET /api/v1/compute/{n}` را با یک حلقه سنگین CPU داخل `spawn_blocking` بسازید و هنگام ارسال درخواست‌های همزمان بررسی کنید که `/health/live` همچنان زیر ۲ میلی‌ثانیه پاسخ می‌دهد.
3. **مقایسه حجم باینری Release:** پروژه `task-api` را با `cmd /c cargo build --release --package task-api` (ویندوز) یا `cargo build --release --package task-api` (لینوکس/مک) کامپایل کنید و حجم فایل اجرایی را قبل و بعد از تنظیم `lto = "thin"`، `codegen-units = 1` و `strip = true` مقایسه کنید.

</div>