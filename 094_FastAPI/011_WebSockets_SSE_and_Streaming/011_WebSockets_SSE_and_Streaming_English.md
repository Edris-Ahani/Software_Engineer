[Persian](./011_WebSockets_SSE_and_Streaming_Persian.md) | [Topic Index](../README_English.md) | [Previous: Ch 010 - Middleware, APIRouter, and Clean Architecture](../010_Middleware_APIRouter_and_Clean_Architecture/010_Middleware_APIRouter_and_Clean_Architecture_English.md) | [Next: Ch 012 - Testing, Configuration, and Observability](../012_Testing_Configuration_and_Observability/012_Testing_Configuration_and_Observability_English.md)

# Chapter 011: WebSockets, Server-Sent Events (SSE), and HTTP Streaming

Traditional request-response REST endpoints fall short when building live chat rooms, collaborative editors, LLM token streams, real-time job progress monitors, or multi-gigabyte telemetry exports. Because FastAPI runs on ASGI, it natively supports **WebSockets**, **Server-Sent Events (SSE)**, and **chunked HTTP streaming (`StreamingResponse` / NDJSON)** without bolted-on sidecars.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Choose accurately between **WebSockets**, **Server-Sent Events (SSE)**, and **NDJSON Streaming** based on directionality, browser reconnect semantics, and infrastructure constraints.
2. Build an authenticated, room-scoped WebSocket `ConnectionManager` that cleans up disconnected sockets safely and understand how to scale it across multiple workers with Redis Pub/Sub.
3. Implement spec-compliant **Server-Sent Events** (`text/event-stream`) with `id:`, `event:`, `data:` frames, `Last-Event-ID` resumption, and anti-buffering proxy headers.
4. Stream large datasets in O(1) server memory using `StreamingResponse` and **Newline-Delimited JSON (`application/x-ndjson`)**.
5. Test WebSockets (`client.websocket_connect(...)`) and streaming HTTP responses (`client.stream(...)`) deterministically with `TestClient`.

---

## 1. Choosing the Right Real-Time Protocol

| Feature | WebSockets (`ws://` / `wss://`) | Server-Sent Events (SSE) | NDJSON / Chunked `StreamingResponse` |
| :--- | :--- | :--- | :--- |
| Direction | Full-duplex (bidirectional) | Server → Client (unidirectional) | Server → Client (unidirectional) |
| Transport | Upgraded persistent TCP framing | Standard HTTP/1.1 or HTTP/2 (`text/event-stream`) | Standard HTTP chunked transfer (`application/x-ndjson`) |
| Browser Native Reconnect | Manual (custom backoff logic) | Built-in via `EventSource` + `Last-Event-ID` header | Manual / `fetch()` `ReadableStream` |
| Binary Payloads | Native binary frames | UTF-8 text only (Base64 needed for binary) | UTF-8 JSON lines (or raw bytes for file streaming) |
| Reverse Proxy / Firewall Friendliness | Requires Upgrade header support | Works effortlessly through standard HTTP proxies | Works effortlessly through standard HTTP proxies |
| Best Use Cases | Chat, multiplayer state, collaborative docs, live trading | LLM token streaming, live notifications, job progress, dashboards | Large DB/log exports, ETL feeds, streaming analytics |

---

## 2. WebSockets & Room-Based `ConnectionManager`

A FastAPI WebSocket endpoint follows a clear four-stage lifecycle:

```text
1. Handshake / Auth Check ──▶ Reject with `websocket.close(code=1008)` if unauthorized
2. Accept Connection      ──▶ `await websocket.accept()` and register in ConnectionManager
3. Message Loop           ──▶ `while True: data = await websocket.receive_text()` / `send_json()`
4. Cleanup                ──▶ Catch `WebSocketDisconnect`, unregister socket, notify peers
```

### WebSocket Authentication Nuance

The browser's native `new WebSocket(url)` API **cannot** attach arbitrary custom headers like `Authorization: Bearer ...`. Production systems handle WebSocket authentication using one of three approaches:

1. **Short-Lived Single-Use Ticket in Query String:** Client calls `POST /auth/ws-ticket` (over normal HTTPS with Bearer auth) to obtain a 30-second opaque ticket, then connects to `wss://api.example.com/ws/rooms/general?token=<ticket>`. *(Never put long-lived JWTs in URLs if proxies log query strings!)*
2. **Same-Site `HttpOnly` Session Cookie:** Sent automatically during the browser WebSocket handshake (pair with `Origin` header verification to stop Cross-Site WebSocket Hijacking).
3. **First-Message Auth Protocol:** Accept the socket, require the first JSON frame within 5 seconds to carry credentials, and close with `1008` otherwise.

### Scaling WebSockets Across Multiple Workers

An in-memory `ConnectionManager` only knows about sockets connected to **that single Uvicorn worker process**. If you run 4 Uvicorn workers (or 3 Kubernetes pods), Alice may land on Worker 1 while Bob lands on Worker 2:

```text
Client Alice ──▶ Worker 1 ──┐                    ┌──▶ Worker 2 ──▶ Client Bob
                            ├──▶ Redis Pub/Sub ──┤
                            └── (room:engineering)┘
```

To scale horizontally, each worker subscribes to the relevant Redis Pub/Sub (or NATS/Kafka) channel for active rooms and forwards published messages to its local `ConnectionManager`.

---

## 3. Server-Sent Events (SSE)

SSE streams UTF-8 text blocks separated by a blank line (`\n\n`) over HTTP using `Content-Type: text/event-stream`:

```text
id: 1
event: progress
data: {"job_id":"build-42","step":"download","percent":25}

id: 2
event: completed
data: {"job_id":"build-42","step":"done","percent":100}

```

### Production SSE Checklist

1. **Disable Reverse Proxy Buffering:** Nginx and some CDNs buffer small HTTP chunks until a 4 KB buffer fills—causing SSE events to freeze and arrive in bursts! Always return:
   - `Cache-Control: no-cache`
   - `X-Accel-Buffering: no` (specifically tells Nginx to flush every chunk immediately)
2. **Support `Last-Event-ID` Resume:** When a browser's `EventSource` drops and reconnects, it automatically sends the last received `id:` inside the `Last-Event-ID` HTTP header. Reading that header lets your server replay only missed events.
3. **Check Client Disconnects & Heartbeats:** Inside long-running SSE generators, periodically check `if await request.is_disconnected(): break` and emit comment keep-alive lines (`: ping\n\n`) every 15–30 seconds so idle load balancers do not terminate the TCP connection.

---

## 4. `StreamingResponse` and Newline-Delimited JSON (NDJSON)

Returning a standard `list[dict]` forces FastAPI to build the entire Python list in memory, serialize one giant JSON string, and only then send the first byte to the client. For 500,000 log entries or telemetry rows, that spikes RAM and triggers gateway timeouts.

With **NDJSON (`application/x-ndjson`)**, each line is a complete, independent JSON object terminated by `\n`:

```json
{"seq":1,"sensor":"cluster-west-3","temperature_c":48.4,"utilization_pct":33}
{"seq":2,"sensor":"cluster-west-3","temperature_c":48.8,"utilization_pct":36}
```

- **Server memory:** Constant `O(1)` regardless of whether you stream 50 records or 5,000,000 records.
- **Time-to-First-Byte (TTFB):** Immediate—the client starts parsing line 1 while the server is still reading row 2 from the database cursor!
- **Cooperative Scheduling:** For CPU-heavy or tight generator loops inside `async def`, periodically `await asyncio.sleep(0)` so other concurrent requests on the event loop are not starved.

> **Streaming Error Caveat:** Once a `StreamingResponse` starts yielding chunks, the HTTP status line (`200 OK`) and response headers have **already been transmitted** to the client! If an exception happens halfway through the generator, FastAPI **cannot** retroactively change the status code to `500`. Validate permissions, query parameters, and resource existence *before* returning `StreamingResponse`, and if an error occurs mid-stream, either emit a structured error frame (e.g., `event: error` in SSE or `{"error": "..."}` in NDJSON) or terminate the stream cleanly and log the failure.

---

## 5. Runnable Examples

| # | File | What It Demonstrates | Run Command (Windows) |
| :--- | :--- | :--- | :--- |
| 001 | [`001_websocket_echo_and_rooms.py`](./examples/001_websocket_echo_and_rooms.py) | WebSocket `/ws/echo` + authenticated room broadcast `/ws/rooms/{room_id}` with `ConnectionManager`, close code `1008` rejection, and join/message/leave verification via `TestClient.websocket_connect`. | `cmd /c py -3.12 094_FastAPI/011_WebSockets_SSE_and_Streaming/examples/001_websocket_echo_and_rooms.py` |
| 002 | [`002_sse_server_sent_events.py`](./examples/002_sse_server_sent_events.py) | Spec-compliant `text/event-stream` SSE endpoint with `id:`, `event:`, `data:` frames, `X-Accel-Buffering: no`, and `Last-Event-ID` resume verification via `client.stream(...)`. | `cmd /c py -3.12 094_FastAPI/011_WebSockets_SSE_and_Streaming/examples/002_sse_server_sent_events.py` |
| 003 | [`003_ndjson_streaming_response.py`](./examples/003_ndjson_streaming_response.py) | `application/x-ndjson` `StreamingResponse` streaming 50 telemetry records incrementally and parsing them line-by-line via `response.iter_lines()`. | `cmd /c py -3.12 094_FastAPI/011_WebSockets_SSE_and_Streaming/examples/003_ndjson_streaming_response.py` |

### Expected Output & Limitations

- **Expected Output:** Each script verifies live bidirectional WebSocket frames, SSE frame parsing + `Last-Event-ID` resume, and line-by-line NDJSON streaming via `TestClient`, printing concise diagnostics and exiting with code `0`.
- **Limitations:** Example 001 uses an in-memory `ConnectionManager` suitable for a single worker process; multi-worker deployments require a shared pub/sub broker (such as Redis Pub/Sub). Example 002 uses short 5 ms sleeps so the automated test finishes quickly.

---

## 6. Common Mistakes & Pitfalls

1. **Forgetting to remove dead sockets on `WebSocketDisconnect`:** Leaks memory in `ConnectionManager` and causes `RuntimeError` during future broadcasts. Always remove the socket in `except WebSocketDisconnect` (or `finally`) and guard `send_*` loops against stale sockets.
2. **Wrapping SSE/NDJSON routes with `BaseHTTPMiddleware`:** Can buffer streamed chunks or hang disconnects. Always use pure ASGI middleware (Chapter 010) on apps that serve streams.
3. **Validating auth *inside* an async generator instead of *before* returning `StreamingResponse`:** Once the generator starts, HTTP `200` is already sent—you can no longer return `401` or `404`!
4. **Blocking the event loop inside a WebSocket or streaming generator:** Calling synchronous `time.sleep()` or sync DB queries inside an `async def` generator freezes every open WebSocket and SSE client on that worker.
5. **Forgetting `X-Accel-Buffering: no` behind Nginx:** Causes SSE streams to sit blank for 30+ seconds until Nginx's buffer fills up.
6. **Ignoring HTTP/1.1 browser connection limits for SSE:** Browsers limit HTTP/1.1 to 6 concurrent connections per domain. Serve SSE over **HTTP/2** (which multiplexes 100+ streams over one TCP connection) whenever multiple tabs may stay open.

---

## 7. Practice Exercises

1. **WebSocket Heartbeat & Direct Messaging:** Extend `001_websocket_echo_and_rooms.py` so clients send JSON payloads `{"type": "chat", "text": "..."}` or `{"type": "ping"}` (responding with `{"type": "pong"}` only to the sender instead of broadcasting).
2. **SSE Retry Directive & Keep-Alive Comments:** Update `002_sse_server_sent_events.py` to emit an initial `retry: 3000\n\n` instruction telling browsers to wait 3 seconds before reconnecting, plus a `: keep-alive\n\n` SSE comment line between steps, and ensure your parser ignores comment lines starting with `:`.
3. **CSV Streaming Export:** Create a second endpoint `/streams/telemetry.csv` in `003_ndjson_streaming_response.py` returning `text/csv` with a `Content-Disposition: attachment; filename="telemetry.csv"` header, streaming the CSV header row followed by each telemetry row incrementally without building the full CSV string in memory.

---

## References

- [FastAPI WebSockets Documentation](https://fastapi.tiangolo.com/advanced/websockets/)
- [FastAPI Custom Response — `StreamingResponse`](https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse)
- [MDN — Using Server-Sent Events (`EventSource`)](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [NDJSON Specification](https://github.com/ndjson/ndjson-spec)
