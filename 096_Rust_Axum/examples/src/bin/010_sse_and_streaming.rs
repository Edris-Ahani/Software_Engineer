use std::{convert::Infallible, net::SocketAddr, time::Duration};

use axum::{
    Router,
    body::Body,
    http::{HeaderValue, Request, StatusCode, header},
    response::{
        IntoResponse, Response,
        sse::{Event, KeepAlive, Sse},
    },
    routing::get,
};
use bytes::Bytes;
use futures_util::stream::Stream;
use http_body_util::BodyExt;
use serde_json::{Value, json};
use tokio::net::TcpListener;
use tokio_stream::StreamExt as _;
use tower::ServiceExt;

/// Streams 3 numbered Server-Sent Events and completes cleanly.
async fn sse_events() -> Sse<impl Stream<Item = Result<Event, Infallible>>> {
    let stream = tokio_stream::iter(1..=3).map(|seq| {
        let payload = json!({ "seq": seq, "status": "tick" }).to_string();
        Ok(Event::default()
            .id(seq.to_string())
            .event("heartbeat")
            .data(payload))
    });

    Sse::new(stream).keep_alive(KeepAlive::new().interval(Duration::from_secs(15)))
}

/// Streams chunked NDJSON lines via `Body::from_stream`.
async fn ndjson_stream() -> Response {
    let stream = tokio_stream::iter(1..=3).map(|idx| {
        let line = format!("{}\n", json!({ "record": idx, "ok": true }));
        Ok::<Bytes, Infallible>(Bytes::from(line))
    });

    let mut response = Body::from_stream(stream).into_response();
    response.headers_mut().insert(
        header::CONTENT_TYPE,
        HeaderValue::from_static("application/x-ndjson"),
    );
    response
}

pub fn build_router() -> Router {
    Router::new()
        .route("/events", get(sse_events))
        .route("/stream/ndjson", get(ndjson_stream))
}

async fn run_self_test() -> Result<(), Box<dyn std::error::Error>> {
    println!("=== 010_sse_and_streaming: In-Process Self-Test ===");
    let app = build_router();

    // 1. Server-Sent Events stream
    let res = app
        .clone()
        .oneshot(Request::builder().uri("/events").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    let ct = res
        .headers()
        .get(header::CONTENT_TYPE)
        .and_then(|v| v.to_str().ok())
        .unwrap_or("");
    assert!(ct.starts_with("text/event-stream"));
    let sse_text = String::from_utf8(res.into_body().collect().await?.to_bytes().to_vec())?;
    assert!(sse_text.contains("event: heartbeat"));
    assert!(sse_text.contains("id: 1"));
    assert!(sse_text.contains("id: 3"));
    println!("[PASS] GET /events -> 200 text/event-stream ({} bytes)", sse_text.len());

    // 2. Chunked NDJSON Body::from_stream
    let res = app
        .oneshot(Request::builder().uri("/stream/ndjson").body(Body::empty())?)
        .await?;
    assert_eq!(res.status(), StatusCode::OK);
    assert_eq!(
        res.headers().get(header::CONTENT_TYPE).unwrap(),
        "application/x-ndjson"
    );
    let ndjson_text = String::from_utf8(res.into_body().collect().await?.to_bytes().to_vec())?;
    let lines: Vec<&str> = ndjson_text.lines().collect();
    assert_eq!(lines.len(), 3);
    let parsed_last: Value = serde_json::from_str(lines[2])?;
    assert_eq!(parsed_last["record"], 3);
    println!("[PASS] GET /stream/ndjson -> 200 application/x-ndjson (3 records)");

    println!("All 010_sse_and_streaming checks passed.");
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
    async fn sse_and_ndjson_streams_work() {
        run_self_test().await.expect("self-test should pass");
    }
}
