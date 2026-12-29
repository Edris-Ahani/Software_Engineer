# Chapter 010: Streaming, SSE, WebSockets, and File Uploads

[Persian](010_Streaming_SSE_WebSockets_and_Uploads_Persian.md) · [Handbook Home](../README_English.md) · [Previous: Chapter 009](../009_Authentication_JWT_RBAC_and_Security/009_Authentication_JWT_RBAC_and_Security_English.md) · [Next: Chapter 011](../011_Observability_Tracing_Logging_and_Metrics/011_Observability_Tracing_Logging_and_Metrics_English.md)

Traditional request/response JSON APIs buffer the entire request and response in RAM. When you need to stream 5 GB database exports, push live AI token completions or stock tickers to thousands of browsers, maintain bidirectional chat sockets, or accept large file uploads without OOM-killing your container, you must switch from buffered payloads to **backpressure-aware streaming**. Because Axum sits directly on Hyper 1 and `http-body`, streaming is a first-class, zero-copy abstraction.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Stream arbitrarily large HTTP responses with constant memory using `axum::body::Body::from_stream` and `tokio_util::io::ReaderStream`.
2. Push real-time server-to-client updates using **Server-Sent Events (`axum::response::Sse`)**, keep-alives, `Last-Event-ID` reconnection, and `tokio::sync::broadcast`.
3. Build full-duplex **WebSocket** servers in **Axum 0.8**, handling the breaking change to **`Utf8Bytes`** and **`Bytes`**, splitting sockets into concurrent read/write tasks, and handling heartbeats and disconnects cleanly.
4. Stream large **Multipart file uploads** directly to disk or object storage without buffering into RAM, while overriding `DefaultBodyLimit` per-route safely.

---

## 1. HTTP Response Streaming (`Body::from_stream`)

Loading a 500 MB CSV export into a `String` before returning it spikes memory usage linearly per concurrent download. Instead, turn any `futures_util::Stream<Item = Result<Bytes, E>>` into a streaming HTTP response body using `Body::from_stream`:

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

### Streaming Files from Disk with `ReaderStream`

When serving large files from disk, open the file asynchronously with `tokio::fs::File` and wrap it in `tokio_util::io::ReaderStream::new(file)`. Hyper automatically applies TCP backpressure: if the client reads slowly over a mobile link, `ReaderStream` pauses reading from disk rather than buffering unbounded chunks in RAM.

---

## 2. Server-Sent Events (SSE) for Real-Time One-Way Streams

When you only need **server-to-client** real-time updates (LLM token streaming, build logs, live notifications, progress bars), **SSE** is simpler, firewall-friendlier, and auto-reconnecting compared to WebSockets. It works over standard HTTP/1.1 and HTTP/2, supports standard headers/cookies, and natively transmits `Last-Event-ID` on reconnect.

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

> **Reverse Proxy Tip (Nginx / Traefik):** Proxies often buffer responses by default, which delays SSE events until the buffer fills. Always set response header `X-Accel-Buffering: no` for Nginx or configure zero-flush buffering on your ingress proxy.

---

## 3. WebSockets in Axum 0.8 (`Utf8Bytes` & `Bytes`)

Enable the `ws` feature in `Cargo.toml`:

```toml
axum = { version = "0.8", features = ["ws"] }
```

### Important Axum 0.8 Breaking Change

In Axum 0.7, `ws::Message::Text` wrapped `String` and `ws::Message::Binary` wrapped `Vec<u8>`. In **Axum 0.8** (upgrading to `tungstenite 0.24+`), they now wrap:
- **`Message::Text(Utf8Bytes)`** (`axum::extract::ws::Utf8Bytes`) — cheap zero-copy cloneable UTF-8 buffer (`Utf8Bytes::from("hello")`, derefs to `&str`).
- **`Message::Binary(Bytes)`** (`bytes::Bytes`) — cheap reference-counted byte slice (`Bytes::from_static(b"...")`).

### Full-Duplex Split Socket Pattern (Production Chat/Room)

A production WebSocket handler splits the socket via `futures_util::StreamExt::split()` into a `sender` and `receiver`, spawning concurrent send/receive tasks and aborting the sibling task as soon as either side closes so you **never leak zombie tasks**:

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

### Authenticating WebSockets

Browsers cannot attach a custom `Authorization` header to `new WebSocket(url)`. In production, authenticate WebSockets via:
1. **`HttpOnly; Secure; SameSite=Strict` session cookies** (sent automatically during the HTTP Upgrade handshake, with strict `Origin` header validation to prevent Cross-Site WebSocket Hijacking), OR
2. **Short-lived one-time WebSocket tickets** (`POST /api/v1/ws-ticket` with normal Bearer auth returns a 30-second single-use ticket passed as `?ticket=...` on the upgrade URL, avoiding leaking long-lived JWTs into proxy access logs).

---

## 4. Streaming Multipart File Uploads

Enable the `multipart` feature on `axum` (`axum = { version = "0.8", features = ["multipart"] }`).

By default, Axum caps request bodies at **2 MiB** (`DefaultBodyLimit`). For an upload endpoint, override the limit **only on that specific route** instead of raising it globally, and stream each `field.chunk().await` straight to disk or S3 instead of calling `field.bytes().await` (which buffers the whole file in memory!):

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

## Runnable Example

Inspect and run the chapter's executable example: [010_sse_and_streaming.rs](../examples/src/bin/010_sse_and_streaming.rs).

This example demonstrates:
- NDJSON streaming via `Body::from_stream`.
- Live Server-Sent Events (`Sse`) with event names, IDs, and keep-alive comments.
- Axum 0.8 `WebSocketUpgrade` route using `Message::Text(Utf8Bytes)`.

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo run --package axum-handbook-examples --bin 010_sse_and_streaming
cmd /c cargo run --package axum-handbook-examples --bin 010_sse_and_streaming -- --serve
```

### Linux / macOS

```bash
cargo run --package axum-handbook-examples --bin 010_sse_and_streaming
cargo run --package axum-handbook-examples --bin 010_sse_and_streaming -- --serve
```

---

## Common Mistakes & Pitfalls

1. **Using `String` or `Vec<u8>` directly in Axum 0.8 `ws::Message`:** Axum 0.8 changed `Message::Text` to `Utf8Bytes` and `Message::Binary` to `Bytes`. Convert with `Utf8Bytes::from(my_string)` or `.as_str()`.
2. **Leaking spawned WebSocket send tasks on disconnect:** If you spawn a `send_task` reading from a `broadcast::Receiver` and only `await` the receive loop without aborting `send_task` when the client drops, the task stays alive forever until the channel closes. Always pair them with `tokio::select!` + `.abort()`.
3. **Calling `field.bytes().await` on large uploads:** That buffers the entire uploaded file into heap RAM before you can inspect or save it. Stream chunk-by-chunk with `field.chunk().await`.
4. **Trusting `field.file_name()` for filesystem paths:** A malicious client can send `filename="../../.ssh/authorized_keys"`. Always generate a random UUID filename on disk and store the original filename only as database metadata.
5. **Global timeout layers killing SSE/WebSocket connections:** A `tower_http::timeout::TimeoutLayer::new(Duration::from_secs(30))` applied to the whole router will forcibly terminate long-lived SSE streams after 30 seconds! Mount streaming endpoints on a separate router branch without the short request timeout.

---

## Mini Practice Exercises

1. **Backpressure-Aware CSV Stream:** Create `GET /api/v1/reports/csv` that streams a header row followed by 10,000 CSV rows via `Body::from_stream` with `Content-Type: text/csv; charset=utf-8` and `Content-Disposition: attachment; filename="report.csv"`.
2. **Broadcast SSE Channel:** Add a `POST /api/v1/events/publish` endpoint that publishes a JSON payload into a shared `tokio::sync::broadcast::Sender<String>`, and verify that `GET /api/v1/events/stream` delivers it immediately to connected SSE subscribers.
3. **WebSocket Ping/Pong Timeout:** Enhance `handle_socket` with a `tokio::time::interval(Duration::from_secs(30))` that sends `Message::Ping(Bytes::new())` and closes dead half-open TCP connections if no client traffic arrives within 60 seconds.
