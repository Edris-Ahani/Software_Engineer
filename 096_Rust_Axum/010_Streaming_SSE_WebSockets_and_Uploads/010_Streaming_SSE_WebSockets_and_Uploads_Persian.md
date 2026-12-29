<div dir="rtl">

# فصل ۰۱۰: استریمینگ، SSE، وب‌سوکت و آپلود فایل

[نسخه انگلیسی](010_Streaming_SSE_WebSockets_and_Uploads_English.md) · [صفحه اصلی هندبوک](../README_Persian.md) · [فصل قبلی: فصل ۰۰۹](../009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_Persian.md) · [فصل بعدی: فصل ۰۱۱](../011_Observability_Tracing_Logging_and_Metrics/011_Observability_Tracing_Logging_and_Metrics_Persian.md)

در APIهای JSON سنتی، کل درخواست و کل پاسخ قبل از ارسال در حافظه RAM بافر می‌شوند. اما وقتی می‌خواهید خروجی ۵ گیگابایتی دیتابیس را استریم کنید، توکن‌های زنده هوش مصنوعی یا قیمت لحظه‌ای سهام را به هزاران مرورگر ارسال کنید، چت دوطرفه وب‌سوکت بسازید یا فایل‌های حجیم را بدون خطای OOM دریافت کنید، باید به **استریمینگ آگاه از Backpressure** مهاجرت کنید. از آنجا که Axum مستقیماً روی Hyper 1 و `http-body` ساخته شده، استریمینگ در آن یک قابلیت درجه یک و با حافظه ثابت است.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. پاسخ‌های HTTP بسیار حجیم را با مصرف حافظه ثابت از طریق `axum::body::Body::from_stream` و `tokio_util::io::ReaderStream` استریم کنید.
2. رویدادهای زنده یک‌طرفه (سرور به کلاینت) را با **Server-Sent Events (`axum::response::Sse`)**، Keep-Alive، بازیابی `Last-Event-ID` و کانال `tokio::sync::broadcast` پیاده‌سازی کنید.
3. سرورهای **WebSocket** دوطرفه در **Axum 0.8** بسازید، با تغییر مهم تایپ‌های **`Utf8Bytes`** و **`Bytes`** کار کنید، سوکت را به دو Task همزمان خواندن/نوشتن بشکنید و قطع اتصال را تمیز مدیریت کنید.
4. آپلود فایل‌های حجیم **Multipart** را تکه‌تکه مستقیماً روی دیسک یا Object Storage بنویسید و محدودیت `DefaultBodyLimit` را صرفاً برای همان مسیر تنظیم کنید.

---

## ۱. استریمینگ پاسخ HTTP با `Body::from_stream`

بارگذاری یک فایل CSV به حجم ۵۰۰ مگابایت داخل یک `String` پیش از بازگرداندن پاسخ، به ازای هر دانلود همزمان حافظه سرور را به شدت بالا می‌برد. به‌جای آن، هر `futures_util::Stream<Item = Result<Bytes, E>>` را با `Body::from_stream` به بدنه استریم شونده تبدیل کنید:

```rust
use axum::{
    body::Body,
    http::{StatusCode, header},
    response::{IntoResponse, Response},
};
use bytes::Bytes;
use futures_util::stream;
use std::convert::Infallible;
use std::time::Duration;
use tokio_stream::StreamExt;

pub async fn stream_ndjson_export() -> Response {
    let chunk_stream = stream::iter(1..=100u32).then(|row| async move {
        tokio::time::sleep(Duration::from_millis(5)).await;
        let line = format!("{{\"row\":{row},\"status\":\"exported\"}}\n");
        Ok::<Bytes, Infallible>(Bytes::from(line))
    });

    (
        StatusCode::OK,
        [
            (header::CONTENT_TYPE, "application/x-ndjson"),
            (header::CACHE_CONTROL, "no-store"),
        ],
        Body::from_stream(chunk_stream),
    )
        .into_response()
}
```

### استریم فایل از دیسک با `ReaderStream`

برای ارسال فایل‌های حجیم از دیسک، فایل را به‌صورت ناهمزمان با `tokio::fs::File` باز کرده و داخل `tokio_util::io::ReaderStream::new(file)` قرار دهید. موتور Hyper به‌صورت خودکار Backpressure سطح TCP را اعمال می‌کند؛ یعنی اگر اینترنت کلاینت کند باشد، خواندن از دیسک موقتاً متوقف می‌شود و RAM پر نمی‌شود.

---

## ۲. Server-Sent Events (SSE) برای جریان زنده یک‌طرفه

هرگاه فقط به ارسال زنده **از سرور به کلاینت** نیاز دارید (استریم توکن‌های LLM، لاگ‌های Build، اعلان‌های زنده یا نوار پیشرفت)، پروتکل **SSE** بسیار ساده‌تر، سازگارتر با فایروال و دارای اتصال مجدد خودکار نسبت به WebSocket است. SSE روی HTTP/1.1 و HTTP/2 استاندارد کار می‌کند و هنگام قطع و وصل شدن، هدر `Last-Event-ID` را ارسال می‌کند.

```rust
use axum::{
    extract::State,
    http::HeaderMap,
    response::sse::{Event, KeepAlive, Sse},
};
use futures_util::stream::Stream;
use std::{convert::Infallible, time::Duration};
use tokio::sync::broadcast;
use tokio_stream::{StreamExt, wrappers::BroadcastStream};

#[derive(Clone)]
pub struct EventBus {
    pub tx: broadcast::Sender<String>,
}

pub async fn live_events(
    State(bus): State<EventBus>,
    headers: HeaderMap,
) -> Sse<impl Stream<Item = Result<Event, Infallible>>> {
    let last_id = headers
        .get("last-event-id")
        .and_then(|v| v.to_str().ok())
        .map(str::to_owned);

    tracing::info!(?last_id, "SSE client subscribed");

    let rx = bus.tx.subscribe();
    let stream = BroadcastStream::new(rx).filter_map(|msg| match msg {
        Ok(payload) => Some(Ok(Event::default().event("update").data(payload))),
        // Handle lagged receivers explicitly instead of silently breaking the stream
        Err(tokio_stream::wrappers::errors::BroadcastStreamRecvError::Lagged(skipped)) => {
            Some(Ok(Event::default()
                .event("warning")
                .data(format!("missed {skipped} events; resync recommended"))))
        }
    });

    Sse::new(stream).keep_alive(
        KeepAlive::new()
            .interval(Duration::from_secs(15))
            .text("keep-alive"),
    )
}
```

> **نکته Reverse Proxy (Nginx و Traefik):** پروکسی‌ها به‌صورت پیش‌فرض پاسخ را بافر می‌کنند و باعث تاخیر در رسیدن رویدادهای SSE می‌شوند. برای Nginx همیشه هدر پاسخ `X-Accel-Buffering: no` را ارسال کنید.

---

## ۳. وب‌سوکت در Axum 0.8 (`Utf8Bytes` و `Bytes`)

ابتدا ویژگی `ws` را در `Cargo.toml` فعال کنید:

```toml
axum = { version = "0.8", features = ["ws"] }
```

### تغییر مهم و ناسازگار در Axum 0.8

در Axum 0.7، نوع `ws::Message::Text` شامل `String` و `ws::Message::Binary` شامل `Vec<u8>` بود. در **Axum 0.8** (ارتقا به `tungstenite 0.24+`) این دو به شکل زیر تغییر کرده‌اند:
- **`Message::Text(Utf8Bytes)`** (`axum::extract::ws::Utf8Bytes`) — بافر UTF-8 با کپی ارزان Zero-Copy (`Utf8Bytes::from("hello")` و قابل Deref به `&str`).
- **`Message::Binary(Bytes)`** (`bytes::Bytes`) — بافر بایتی شمارش‌ارجاع‌شده (`Bytes::from_static(b"...")`).

### الگوی تولیدی Split برای ارتباط دوطرفه (چت‌روم / پیام‌رسان)

در محیط Production، سوکت را با `futures_util::StreamExt::split()` به دو بخش `sender` و `receiver` تقسیم می‌کنیم، برای هرکدام یک Task مستقل می‌سازیم و به محض بسته شدن یکی از طرفین، Task دیگر را با `abort()` متوقف می‌کنیم تا **هیچ Task زامبی در حافظه نشت نکند**:

```rust
use axum::{
    extract::{
        Path, State,
        ws::{Message, Utf8Bytes, WebSocket, WebSocketUpgrade},
    },
    response::IntoResponse,
};
use futures_util::{SinkExt, StreamExt};
use tokio::sync::broadcast;

#[derive(Clone)]
pub struct ChatState {
    pub tx: broadcast::Sender<String>,
}

pub async fn ws_room_handler(
    ws: WebSocketUpgrade,
    Path(room): Path<String>,
    State(state): State<ChatState>,
) -> impl IntoResponse {
    // Limit max inbound frame size to prevent memory DoS
    ws.max_message_size(64 * 1024)
        .on_upgrade(move |socket| handle_socket(socket, room, state))
}

async fn handle_socket(socket: WebSocket, room: String, state: ChatState) {
    let (mut ws_sender, mut ws_receiver) = socket.split();
    let mut rx = state.tx.subscribe();

    // Task 1: forward broadcast messages to this client
    let mut send_task = tokio::spawn(async move {
        while let Ok(msg) = rx.recv().await {
            if ws_sender
                .send(Message::Text(Utf8Bytes::from(msg)))
                .await
                .is_err()
            {
                break;
            }
        }
    });

    // Task 2: read incoming frames from this client and broadcast them
    let tx = state.tx.clone();
    let room_name = room.clone();
    let mut recv_task = tokio::spawn(async move {
        while let Some(Ok(frame)) = ws_receiver.next().await {
            match frame {
                Message::Text(text) => {
                    let outbound = format!("[{room_name}] {text}");
                    let _ = tx.send(outbound);
                }
                Message::Binary(bytes) => {
                    tracing::debug!(len = bytes.len(), "received binary frame");
                }
                Message::Close(_) => break,
                Message::Ping(_) | Message::Pong(_) => {}
            }
        }
    });

    // Wait for either task to finish, then abort the other to avoid leaked tasks
    tokio::select! {
        _ = &mut send_task => recv_task.abort(),
        _ = &mut recv_task => send_task.abort(),
    }

    tracing::info!(%room, "WebSocket client disconnected cleanly");
}
```

### احراز هویت در وب‌سوکت

مرورگرها اجازه ارسال هدر سفارشی `Authorization` در `new WebSocket(url)` را نمی‌دهند. دو روش استاندارد در Production عبارت‌اند از:
1. **کوکی نشست `HttpOnly; Secure; SameSite=Strict`** (که هنگام Handshake خودکار ارسال می‌شود؛ همراه با بررسی دقیق هدر `Origin` برای جلوگیری از حمله Cross-Site WebSocket Hijacking).
2. **بلیط یک‌بارمصرف کوتاه‌عمر (WS Ticket):** کلاینت ابتدا با Bearer Token عادی یک `POST /api/v1/ws-ticket` می‌زند و یک بلیط ۳۰ ثانیه‌ای یک‌بارمصرف می‌گیرد و آن را در `?ticket=...` ارسال می‌کند تا JWT بلندمدت در لاگ‌های Proxy ثبت نشود.

---

## ۴. استریم آپلود فایل‌های Multipart

ویژگی `multipart` را در `Cargo.toml` فعال کنید (`axum = { version = "0.8", features = ["multipart"] }`).

به‌طور پیش‌فرض Axum حجم بدنه درخواست را به **۲ مگابایت** محدود می‌کند (`DefaultBodyLimit`). برای مسیر آپلود، این محدودیت را **فقط روی همان مسیر خاص** افزایش دهید و هر تکه از فایل را با `field.chunk().await` مستقیماً به دیسک یا S3 بنویسید (از `field.bytes().await` که کل فایل را در RAM بافر می‌کند پرهیز کنید):

```rust
use axum::{
    Router,
    extract::{DefaultBodyLimit, Multipart},
    http::StatusCode,
    routing::post,
    Json,
};
use serde::Serialize;
use tokio::io::AsyncWriteExt;

#[derive(Serialize)]
pub struct UploadReceipt {
    pub field_name: String,
    pub sanitized_filename: String,
    pub bytes_written: u64,
}

pub fn upload_routes() -> Router {
    Router::new().route(
        "/api/v1/uploads",
        post(upload_file).layer(DefaultBodyLimit::max(50 * 1024 * 1024)), // 50 MiB route-specific cap
    )
}

async fn upload_file(mut multipart: Multipart) -> Result<Json<Vec<UploadReceipt>>, (StatusCode, String)> {
    let mut receipts = Vec::new();

    while let Some(mut field) = multipart
        .next_field()
        .await
        .map_err(|err| (StatusCode::BAD_REQUEST, format!("malformed multipart: {err}")))?
    {
        let field_name = field.name().unwrap_or("file").to_owned();
        let raw_name = field.file_name().unwrap_or("upload.bin");

        // NEVER trust raw client filenames (prevents ../../etc/passwd path traversal)
        let safe_name = std::path::Path::new(raw_name)
            .file_name()
            .and_then(|n| n.to_str())
            .unwrap_or("upload.bin")
            .to_owned();

        let target_path = std::env::temp_dir().join(format!("{}_{}", uuid::Uuid::new_v4(), safe_name));
        let mut file = tokio::fs::File::create(&target_path)
            .await
            .map_err(|err| (StatusCode::INTERNAL_SERVER_ERROR, err.to_string()))?;

        let mut bytes_written = 0u64;
        while let Some(chunk) = field
            .chunk()
            .await
            .map_err(|err| (StatusCode::BAD_REQUEST, format!("chunk error: {err}")))?
        {
            file.write_all(&chunk)
                .await
                .map_err(|err| (StatusCode::INTERNAL_SERVER_ERROR, err.to_string()))?;
            bytes_written += chunk.len() as u64;
        }
        file.flush()
            .await
            .map_err(|err| (StatusCode::INTERNAL_SERVER_ERROR, err.to_string()))?;

        receipts.push(UploadReceipt {
            field_name,
            sanitized_filename: safe_name,
            bytes_written,
        });
    }

    Ok(Json(receipts))
}
```

---

## مثال اجرایی

مثال اجرایی این فصل را بررسی و اجرا کنید: [010_sse_and_streaming.rs](../examples/src/bin/010_sse_and_streaming.rs).

این مثال شامل موارد زیر است:
- استریم NDJSON با `Body::from_stream`.
- ارسال رویدادهای زنده Server-Sent Events (`Sse`) همراه با نام رویداد، شناسه و Keep-Alive.
- مسیر وب‌سوکت `WebSocketUpgrade` در Axum 0.8 با استفاده از `Message::Text(Utf8Bytes)`.

دستورات اجرا از داخل پوشه `096_Rust_Axum/`:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 010_sse_and_streaming
cmd /c cargo run --package axum-handbook-examples --bin 010_sse_and_streaming -- --serve
```

### لینوکس و مک (Linux / macOS)

```bash
cargo run --package axum-handbook-examples --bin 010_sse_and_streaming
cargo run --package axum-handbook-examples --bin 010_sse_and_streaming -- --serve
```

---

## اشتباهات رایج و دام‌های پرتکرار

1. **استفاده مستقیم از `String` یا `Vec<u8>` در `ws::Message` در Axum 0.8:** در نسخه 0.8 تایپ `Message::Text` به `Utf8Bytes` و `Message::Binary` به `Bytes` تغییر کرده است. از `Utf8Bytes::from(...)` یا `.as_str()` استفاده کنید.
2. **نشت Task ارسال وب‌سوکت هنگام قطع ارتباط کلاینت:** اگر `send_task` را بدون `tokio::select!` و `.abort()` رها کنید، پس از قطع ارتباط کلاینت همچنان در حافظه باقی می‌ماند.
3. **استفاده از `field.bytes().await` برای فایل‌های بزرگ:** این متد کل فایل را در RAM نگه می‌دارد و سرور را در معرض OOM قرار می‌دهد. همیشه با `field.chunk().await` تکه‌تکه بخوانید.
4. **اعتماد به `field.file_name()` به‌عنوان مسیر فایل:** کلاینت مهاجم می‌تواند نام `../../.ssh/authorized_keys` ارسال کند. همیشه نام فایل روی دیسک را با UUID تولید کنید و نام اصلی را فقط در متادیتای دیتابیس ذخیره نمایید.
5. **اعمال لایه Timeout سراسری روی مسیرهای SSE و WebSocket:** یک `TimeoutLayer` سی‌ثانیه‌ای که روی کل روتر قرار گرفته باشد، اتصالات زنده SSE را پس از ۳۰ ثانیه قطع می‌کند! مسیرهای استریمینگ را در شاخه روتر جداگانه بدون Timeout کوتاه قرار دهید.

---

## تمرین‌های کوتاه

1. **استریم CSV با Backpressure:** مسیر `GET /api/v1/reports/csv` را پیاده‌سازی کنید که یک ردیف هدر و ۱۰٬۰۰۰ ردیف CSV را با `Body::from_stream` و هدرهای `Content-Type: text/csv; charset=utf-8` و `Content-Disposition: attachment; filename="report.csv"` استریم کند.
2. **کانال Broadcast برای SSE:** مسیر `POST /api/v1/events/publish` اضافه کنید که یک پیام JSON را در `tokio::sync::broadcast::Sender<String>` منتشر کند و بررسی کنید که `GET /api/v1/events/stream` آن را فوری به مشترکین می‌رساند.
3. **Ping/Pong و تشخیص اتصال مرده در WebSocket:** به `handle_socket` یک `tokio::time::interval(Duration::from_secs(30))` اضافه کنید که `Message::Ping(Bytes::new())` ارسال کند و اگر ظرف ۶۰ ثانیه پاسخی از کلاینت دریافت نشد اتصال را ببندد.

</div>