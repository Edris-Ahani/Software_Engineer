<div dir="rtl">

[English](./011_WebSockets_SSE_and_Streaming_English.md) | [فهرست سرفصل‌ها](../README_Persian.md) | [فصل قبلی: فصل ۰۱۰ - میان‌افزار، APIRouter و معماری تمیز](../010_Middleware_APIRouter_and_Clean_Architecture/010_Middleware_APIRouter_and_Clean_Architecture_Persian.md) | [فصل بعدی: فصل ۰۱۲ - تست‌نویسی، پیکربندی و مشاهده‌پذیری](../012_Testing_Configuration_and_Observability/012_Testing_Configuration_and_Observability_Persian.md)

# فصل ۰۱۱: WebSockets، رویدادهای ارسالی سرور (SSE) و استریمینگ HTTP

مسیرهای سنتی درخواست-پاسخ REST هنگام ساخت اتاق‌های گفت‌وگوی زنده، ویرایشگرهای مشارکتی، استریم توکن‌های مدل‌های زبانی بزرگ (LLM)، نمایش لحظه‌ای پیشرفت کارها یا خروجی‌های چندگیگابایتی لاگ و تله‌متری پاسخگو نیستند. از آنجا که FastAPI بر پایه ASGI اجرا می‌شود، به‌طور بومی از **WebSockets**، **رویدادهای ارسالی سرور (SSE)** و **استریمینگ قطعه‌ای HTTP (`StreamingResponse` / NDJSON)** بدون نیاز به سرویس‌های جانبی اضافی پشتیبانی می‌کند.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. بر اساس جهت ارتباط، مکانیسم اتصال مجدد مرورگر و محدودیت‌های زیرساختی، انتخاب درستی بین **WebSockets**، **Server-Sent Events (SSE)** و **استریمینگ NDJSON** انجام دهید.
2. یک `ConnectionManager` احراز هویت‌شده و مبتنی بر اتاق (Room) برای WebSocket بسازید که سوکت‌های قطع‌شده را ایمن پاک‌سازی کند و الگوی مقیاس‌پذیری افقی آن با Redis Pub/Sub را بشناسید.
3. مسیرهای استاندارد **Server-Sent Events** (`text/event-stream`) را با فریم‌های `id:`، `event:` و `data:`، قابلیت ادامه از نقطه قطع (`Last-Event-ID`) و هدرهای ضدبافرینگ پروکسی پیاده‌سازی کنید.
4. مجموعه داده‌های بزرگ را با حافظه ثابت `O(1)` در سرور از طریق `StreamingResponse` و فرمت **JSON جداشده با خط جدید (`application/x-ndjson`)** استریم نمایید.
5. مسیرهای WebSocket (`client.websocket_connect(...)`) و پاسخ‌های استریم HTTP (`client.stream(...)`) را به‌شکل قطعی با `TestClient` تست کنید.

---

## ۱. انتخاب پروتکل بی‌درنگ (Real-Time) مناسب

| ویژگی | WebSockets (`ws://` / `wss://`) | Server-Sent Events (SSE) | استریمینگ NDJSON / `StreamingResponse` |
| :--- | :--- | :--- | :--- |
| جهت ارتباط | دوسویه کامل (Full-Duplex) | یک‌سویه (سرور ← کلاینت) | یک‌سویه (سرور ← کلاینت) |
| بستر انتقال | ارتقای اتصال پایدار TCP | HTTP/1.1 یا HTTP/2 استاندارد (`text/event-stream`) | انتقال قطعه‌ای HTTP (`application/x-ndjson`) |
| اتصال مجدد خودکار در مرورگر | دستی (نیاز به پیاده‌سازی Backoff) | داخلی در `EventSource` همراه با هدر `Last-Event-ID` | دستی یا با `fetch()` و `ReadableStream` |
| داده‌های باینری | پشتیبانی بومی از فریم باینری | فقط متن UTF-8 (برای باینری نیاز به Base64 است) | خطوط JSON با UTF-8 (یا بایت خام برای فایل) |
| سازگاری با پروکسی و فایروال | نیازمند پشتیبانی از هدر Upgrade | بدون دردسر از پروکسی‌های استاندارد HTTP عبور می‌کند | بدون دردسر از پروکسی‌های استاندارد HTTP عبور می‌کند |
| بهترین کاربردها | چت زنده، بازی چندنفره، ویرایش هم‌زمان، معاملات زنده | استریم توکن‌های LLM، اعلان زنده، پیشرفت Job، داشبوردها | خروجی حجیم پایگاه‌داده/لاگ، پایپ‌لاین ETL، تحلیل استریمی |

---

## ۲. WebSockets و `ConnectionManager` مبتنی بر اتاق

یک مسیر WebSocket در FastAPI از چهار مرحله مشخص پیروی می‌کند:

```text
1. Handshake / Auth Check ──▶ Reject with `websocket.close(code=1008)` if unauthorized
2. Accept Connection      ──▶ `await websocket.accept()` and register in ConnectionManager
3. Message Loop           ──▶ `while True: data = await websocket.receive_text()` / `send_json()`
4. Cleanup                ──▶ Catch `WebSocketDisconnect`, unregister socket, notify peers
```

### نکته کلیدی درباره احراز هویت WebSocket

رابط استاندارد مرورگر `new WebSocket(url)` **امکان** ارسال هدرهای دلخواه مانند `Authorization: Bearer ...` را ندارد. سیستم‌های تولیدی احراز هویت WebSocket را با یکی از سه روش زیر انجام می‌دهند:

1. **بلیت یک‌بارمصرف کوتاه‌عمر در Query String:** کلاینت ابتدا با HTTPS و توکن Bearer مسیر `POST /auth/ws-ticket` را صدا می‌زند تا یک بلیت ۳۰ ثانیه‌ای بگیرد و سپس به `wss://api.example.com/ws/rooms/general?token=<ticket>` متصل می‌شود. *(هرگز JWT بلندمدت را در URL قرار ندهید چون پروکسی‌ها URL را لاگ می‌کنند!)*
2. **کوکی نشست `HttpOnly` هم‌دامنه:** هنگام Handshake مرورگر خودکار ارسال می‌شود (حتماً هدر `Origin` را بررسی کنید تا از Cross-Site WebSocket Hijacking جلوگیری شود).
3. **احراز هویت در اولین پیام:** سوکت پذیرفته می‌شود و کلاینت باید ظرف ۵ ثانیه اولین فریم JSON حاوی اعتبارنامه را بفرستد، وگرنه اتصال با کد `1008` بسته می‌شود.

### مقیاس‌پذیری WebSockets روی چندین Worker

یک `ConnectionManager` درون‌حافظه‌ای تنها از سوکت‌های متصل به **همان یک فرایند Uvicorn** اطلاع دارد. اگر ۴ کارگر Uvicorn (یا ۳ پاد Kubernetes) اجرا کنید، ممکن است آلیس روی کارگر ۱ و باب روی کارگر ۲ قرار گیرند:

```text
Client Alice ──▶ Worker 1 ──┐                    ┌──▶ Worker 2 ──▶ Client Bob
                            ├──▶ Redis Pub/Sub ──┤
                            └── (room:engineering)┘
```

برای مقیاس‌پذیری افقی، هر کارگر به کانال متناظر اتاق در Redis Pub/Sub (یا NATS/Kafka) مشترک می‌شود و پیام‌های منتشرشده را برای اعضای محلی همان اتاق ارسال می‌کند.

---

## ۳. رویدادهای ارسالی سرور (Server-Sent Events / SSE)

پروتکل SSE بلوک‌های متنی UTF-8 جداشده با یک خط خالی (`\n\n`) را روی بستر HTTP با نوع رسانه `Content-Type: text/event-stream` ارسال می‌کند:

```text
id: 1
event: progress
data: {"job_id":"build-42","step":"download","percent":25}

id: 2
event: completed
data: {"job_id":"build-42","step":"done","percent":100}

```

### چک‌لیست تولیدی SSE

1. **غیرفعال‌کردن بافرینگ پروکسی معکوس:** Nginx و برخی CDNها قطعات کوچک HTTP را تا پر شدن بافر ۴ کیلوبایتی نگه می‌دارند و باعث یخ‌زدن استریم SSE می‌شوند! همیشه این هدرها را برگردانید:
   - `Cache-Control: no-cache`
   - `X-Accel-Buffering: no` (به‌طور ویژه به Nginx دستور می‌دهد هر قطعه را بلافاصله ارسال کند)
2. **پشتیبانی از ادامه مسیر با `Last-Event-ID`:** هنگامی که اتصال `EventSource` مرورگر قطع و دوباره برقرار می‌شود، مرورگر به‌صورت خودکار آخرین `id:` دریافت‌شده را در هدر `Last-Event-ID` می‌فرستد تا سرور فقط رویدادهای ازدست‌رفته را ارسال کند.
3. **بررسی قطع اتصال کلاینت و ارسال Heartbeat:** در مولدهای طولانی SSE به‌طور دوره‌ای `if await request.is_disconnected(): break` را بررسی کنید و هر ۱۵ تا ۳۰ ثانیه یک خط کامنت زنده نگه‌دارنده (`: ping\n\n`) بفرستید تا Load Balancer اتصال بیکار را نبندد.

---

## ۴. `StreamingResponse` و فرمت NDJSON

برگرداندن یک `list[dict]` معمولی، FastAPI را مجبور می‌کند کل لیست را در حافظه بسازد، یک رشته JSON غول‌پیکر تولید کند و تنها پس از اتمام آن اولین بایت را به کلاینت بفرستد. برای ۵۰۰٬۰۰۰ ردیف لاگ یا تله‌متری، این کار مصرف RAM را منفجر کرده و باعث Timeout دروازه می‌شود.

در فرمت **NDJSON (`application/x-ndjson`)** هر خط یک شیء JSON کامل و مستقل است که با `\n` پایان می‌یابد:

```json
{"seq":1,"sensor":"cluster-west-3","temperature_c":48.4,"utilization_pct":33}
{"seq":2,"sensor":"cluster-west-3","temperature_c":48.8,"utilization_pct":36}
```

- **مصرف حافظه سرور:** ثابت `O(1)` صرف‌نظر از اینکه ۵۰ رکورد استریم کنید یا ۵٬۰۰۰٬۰۰۰ رکورد.
- **زمان تا اولین بایت (TTFB):** آنی—کلاینت پردازش خط ۱ را آغاز می‌کند در حالی که سرور هنوز در حال خواندن ردیف ۲ از پایگاه‌داده است!
- **زمان‌بندی مشارکتی:** در حلقه‌های فشرده داخل مولدهای `async def`، به‌صورت دوره‌ای `await asyncio.sleep(0)` صدا بزنید تا سایر درخواست‌های هم‌زمان روی Event Loop دچار گرسنگی نشوند.

> **تله مدیریت خطا در استریمینگ:** به‌محض شروع تولید اولین قطعه در `StreamingResponse`، خط وضعیت HTTP (`200 OK`) و هدرها **قبلاً به کلاینت ارسال شده‌اند**! اگر در میانه کار استثنایی رخ دهد، FastAPI دیگر نمی‌تواند کد وضعیت را به `500` تغییر دهد. تمام بررسی‌های احراز هویت، پارامترها و وجود منبع را *پیش از* برگرداندن `StreamingResponse` انجام دهید و در صورت خطای میانه استریم، یک فریم خطای ساختاریافته (`event: error` در SSE یا `{"error": "..."}` در NDJSON) ارسال کرده یا جریان را تمیز خاتمه دهید و خطا را لاگ کنید.

---

## ۵. مثال‌های قابل اجرا

| شماره | فایل | موضوع و هدف مثال | دستور اجرا (ویندوز) |
| :--- | :--- | :--- | :--- |
| ۰۰۱ | [`001_websocket_echo_and_rooms.py`](./examples/001_websocket_echo_and_rooms.py) | مسیر `/ws/echo` + اتاق‌های چت احراز هویت‌شده `/ws/rooms/{room_id}` با `ConnectionManager`، رد توکن نامعتبر با کد `1008` و تست رویدادهای ورود/پیام/خروج با `TestClient.websocket_connect`. | `cmd /c py -3.12 094_FastAPI/011_WebSockets_SSE_and_Streaming/examples/001_websocket_echo_and_rooms.py` |
| ۰۰۲ | [`002_sse_server_sent_events.py`](./examples/002_sse_server_sent_events.py) | مسیر استاندارد `text/event-stream` برای SSE با فریم‌های `id:`، `event:` و `data:`، هدر `X-Accel-Buffering: no` و تست ادامه استریم با `Last-Event-ID` از طریق `client.stream(...)`. | `cmd /c py -3.12 094_FastAPI/011_WebSockets_SSE_and_Streaming/examples/002_sse_server_sent_events.py` |
| ۰۰۳ | [`003_ndjson_streaming_response.py`](./examples/003_ndjson_streaming_response.py) | استفاده از `StreamingResponse` با نوع `application/x-ndjson` برای استریم تدریجی ۵۰ رکورد تله‌متری و خواندن خط‌به‌خط آن‌ها با `response.iter_lines()`. | `cmd /c py -3.12 094_FastAPI/011_WebSockets_SSE_and_Streaming/examples/003_ndjson_streaming_response.py` |

### خروجی مورد انتظار و محدودیت‌ها

- **خروجی مورد انتظار:** هر اسکریپت فریم‌های دوسویه WebSocket، تجزیه فریم‌های SSE و ادامه از `Last-Event-ID` و همچنین دریافت خط‌به‌خط NDJSON را از طریق `TestClient` بررسی می‌کند و با کد خروج `0` پایان می‌یابد.
- **محدودیت‌ها:** مثال ۰۰۱ از یک `ConnectionManager` درون‌حافظه‌ای استفاده می‌کند که برای تک‌کارگر مناسب است؛ استقرارهای چندکارگری نیازمند یک Broker مشترک (مانند Redis Pub/Sub) هستند. مثال ۰۰۲ برای سرعت بالای اجرای خودآزمایی از مکث ۵ میلی‌ثانیه‌ای استفاده می‌کند.

---

## ۶. اشتباهات رایج و تله‌ها

1. **فراموش کردن حذف سوکت‌های قطع‌شده هنگام `WebSocketDisconnect`:** باعث نشت حافظه در `ConnectionManager` و بروز `RuntimeError` در پخش‌های بعدی می‌شود. همیشه سوکت را در `except WebSocketDisconnect` (یا `finally`) حذف کنید و حلقه `send_*` را در برابر سوکت‌های مرده محافظت نمایید.
2. **استفاده از `BaseHTTPMiddleware` روی مسیرهای SSE و NDJSON:** می‌تواند قطعات استریم را بافر کند یا قطع اتصال کلاینت را معلق نگه دارد. در برنامه‌های دارای استریمینگ همیشه از میان‌افزار ASGI خالص (فصل ۰۱۰) استفاده کنید.
3. **اعتبارسنجی دسترسی *داخل* مولد ناهمگام به‌جای *پیش از* برگرداندن `StreamingResponse`:** پس از شروع مولد کد `200` ارسال شده است و دیگر نمی‌توان `401` یا `404` برگرداند!
4. **مسدودکردن Event Loop داخل WebSocket یا مولد استریمینگ:** فراخوانی `time.sleep()` یا کوئری همگام پایگاه‌داده داخل مولد `async def` تمامی اتصالات WebSocket و SSE آن کارگر را قفل می‌کند.
5. **فراموش کردن `X-Accel-Buffering: no` پشت Nginx:** باعث می‌شود استریم SSE بیش از ۳۰ ثانیه خالی بماند تا بافر Nginx پر شود.
6. **نادیده گرفتن محدودیت اتصال HTTP/1.1 مرورگر برای SSE:** مرورگرها روی HTTP/1.1 تنها ۶ اتصال هم‌زمان به هر دامنه مجاز می‌دانند. برای پشتیبانی از چندین تب هم‌زمان، SSE را حتماً روی **HTTP/2** ارائه دهید.

---

## ۷. تمرین‌های عملی

1. **ضربان قلب (Heartbeat) و پیام خصوصی WebSocket:** فایل `001_websocket_echo_and_rooms.py` را طوری گسترش دهید که کلاینت‌ها پیام JSON با ساختار `{"type": "chat", "text": "..."}` یا `{"type": "ping"}` بفرستند (در پاسخ به `ping` فقط برای خود فرستنده `{"type": "pong"}` ارسال شود و در اتاق پخش نگردد).
2. **دستور `retry` و کامنت زنده نگه‌دارنده در SSE:** فایل `002_sse_server_sent_events.py` را به‌روزرسانی کنید تا در ابتدای استریم خط `retry: 3000\n\n` (زمان انتظار ۳ ثانیه‌ای برای اتصال مجدد مرورگر) و میان مراحل خط کامنت `: keep-alive\n\n` ارسال کند؛ سپس پارسر خود را طوری اصلاح کنید که خطوط کامنت شروع‌شده با `:` را نادیده بگیرد.
3. **خروجی استریمی CSV:** مسیر دومی با نام `/streams/telemetry.csv` به فایل `003_ndjson_streaming_response.py` بیفزایید که با نوع `text/csv` و هدر `Content-Disposition: attachment; filename="telemetry.csv"` ردیف سرتیتر و سپس هر ردیف تله‌متری را بدون ساخت کل فایل در حافظه به‌شکل تدریجی استریم کند.

---

## منابع رسمی

- [مستندات رسمی WebSockets در FastAPI](https://fastapi.tiangolo.com/advanced/websockets/)
- [مستندات رسمی `StreamingResponse` در FastAPI](https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse)
- [راهنمای MDN درباره Server-Sent Events و `EventSource`](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [مشخصات استاندارد NDJSON](https://github.com/ndjson/ndjson-spec)

</div>
