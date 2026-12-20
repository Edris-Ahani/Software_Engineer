<div dir="rtl">

[English](./009_Authentication_Authorization_and_Security_English.md) | [فهرست سرفصل‌ها](../README_Persian.md) | [فصل قبلی: فصل ۰۰۸ - پایگاه‌داده، SQLAlchemy 2 و مهاجرت‌ها](../008_Databases_SQLAlchemy_2_and_Migrations/008_Databases_SQLAlchemy_2_and_Migrations_Persian.md) | [فصل بعدی: فصل ۰۱۰ - میان‌افزار، APIRouter و معماری تمیز](../010_Middleware_APIRouter_and_Clean_Architecture/010_Middleware_APIRouter_and_Clean_Architecture_Persian.md)

# فصل ۰۰۹: احراز هویت (Authentication)، مجوزدهی (Authorization) و مقاوم‌سازی امنیتی

امنیت در یک Web API بر دو ستون متمایز استوار است: **احراز هویت (Authentication)** یعنی اثبات اینکه فراخواننده *کیست* (و برگرداندن کد `401 Unauthorized` در صورت نبود یا نامعتبر بودن اعتبارنامه)، و **مجوزدهی (Authorization)** یعنی تصمیم‌گیری درباره اینکه کاربر احراز هویت‌شده اجازه انجام *چه کاری* را دارد (و برگرداندن کد `403 Forbidden` در صورت کمبود دسترسی). سیستم تزریق وابستگی FastAPI و ابزارهای ماژول `fastapi.security` به‌صورت یکپارچه با OpenAPI (دکمه Authorize در Swagger UI) کار می‌کنند و امکان ساخت گاردهای دقیق و قابل استفاده مجدد را بدون تکرار کد فراهم می‌سازند.

---

## اهداف یادگیری

در پایان این فصل قادر خواهید بود:

1. تفاوت احراز هویت (`401`) و مجوزدهی (`403`) را پیاده‌سازی کنید و مقایسه کلیدهای محرمانه را در زمان ثابت با `secrets.compare_digest` انجام دهید.
2. مسیرها را با `APIKeyHeader` و `HTTPBearer` ایمن کنید و با جریان استاندارد OAuth2 (`OAuth2PasswordBearer` و `OAuth2PasswordRequestForm`) آشنا شوید.
3. گذرواژه کاربران را با `bcrypt` ایمن هش و راستی‌آزمایی کنید (با درک Salt، ضریب هزینه و دلیل ناامن‌بودن SHA-256).
4. توکن‌های امضاشده JWT را با `PyJWT` در قالب جفت توکن دسترسی کوتاه‌مدت (Access Token) و تازه‌سازی بلندمدت (Refresh Token) همراه با اعتبارسنجی دقیق ادعاها (`exp`، `iat`، `sub`، `type`، `role`) صادر و بررسی نمایید.
5. کارخانه‌های وابستگی **RBAC** (`require_roles(...)`)، سیاست سخت‌گیرانه **CORS** و هدرهای دفاعی امنیتی HTTP را پیاده‌سازی کنید.

---

## ۱. طرح‌های احراز هویت در FastAPI

ماژول `fastapi.security` استخراج‌کننده‌های امنیتی هماهنگ با OpenAPI را در اختیار شما می‌گذارد:

| کلاس طرح امنیتی | محل قرارگیری در HTTP | کاربرد متداول | نکات مهم |
| :--- | :--- | :--- | :--- |
| `APIKeyHeader(name="X-API-Key")` | هدر سفارشی HTTP | ارتباط سرویس‌به‌سرویس، Webhookها، API شرکا | کلیدها را همیشه با `secrets.compare_digest` مقایسه کنید تا از حمله زمان‌بندی (Timing Attack) جلوگیری شود. |
| `HTTPBearer()` | `Authorization: Bearer <token>` | APIهای ورود مبتنی بر JSON، توکن‌های JWT و توکن‌های Opaque | تمیزترین انتخاب زمانی که مسیر ورود شما بدنه `application/json` دریافت می‌کند. |
| `OAuth2PasswordBearer(tokenUrl="/token")` | `Authorization: Bearer <token>` + فرم ورود Swagger | جریان Password در OAuth2 با ورود تعاملی در Swagger UI | همراه با `OAuth2PasswordRequestForm` (`application/x-www-form-urlencoded`) استفاده می‌شود و نیازمند نصب **`python-multipart`** است. |

### نکته درباره `OAuth2PasswordBearer` و `OAuth2PasswordRequestForm`

در محیط تولید هنگام استفاده از فرم استاندارد OAuth2 (نیازمند `pip install python-multipart`):

```python
from fastapi import Depends, FastAPI
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

app = FastAPI()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


# Requires `python-multipart` because OAuth2 spec sends form-data, not JSON.
@app.post("/auth/token")
def issue_token(form_data: OAuth2PasswordRequestForm = Depends()):
    # Verify form_data.username and form_data.password against bcrypt hash
    return {"access_token": "...", "token_type": "bearer"}
```

از آنجا که بسته اختیاری `python-multipart` در این محیط آفلاین نصب نیست، مثال قابل اجرای ۰۰۲ از مدل Pydantic با بدنه JSON (`LoginRequest`) همراه با `HTTPBearer` استفاده می‌کند—الگویی که برای کلاینت‌های مدرن SPA و موبایل نیز رایج و استاندارد است.

---

## ۲. هش‌کردن گذرواژه‌ها با `bcrypt`

هرگز گذرواژه را به‌صورت متن ساده ذخیره نکنید—و **هرگز** از توابع هش سریع مانند MD5، SHA-1 یا SHA-256 برای گذرواژه استفاده نکنید. کارت‌های گرافیک مدرن میلیاردها هش SHA-256 در ثانیه محاسبه می‌کنند.

گذرواژه‌ها باید با یک **تابع مشتق‌سازی کلید (KDF) کند، دارای Salt و قابل تنظیم از نظر هزینه پردازشی/حافظه** مانند **Argon2id** یا **bcrypt** ذخیره شوند:

```python
import bcrypt


def hash_password(plain_password: str) -> str:
    # Work factor (rounds): 10-12 is typical in production (~60-250ms per check).
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), stored_hash.encode("utf-8"))
```

### جزئیات حیاتی درباره Bcrypt

- **Salt تصادفی به‌ازای هر کاربر:** تابع `bcrypt.gensalt()` یک Salt رمزنگاری منحصربه‌فرد را درون خود رشته خروجی (`$2b$12$<22-char-salt><31-char-hash>`) می‌گنجاند و حملات Rainbow Table را بی‌اثر می‌کند.
- **محدودیت ۷۲ بایتی ورودی:** الگوریتم کلاسیک bcrypt ورودی‌های بلندتر از ۷۲ بایت UTF-8 را برش می‌دهد (و نسخه‌های جدیدتر `bcrypt` خطای `ValueError` می‌دهند). روی مدل اعتبارسنجی گذرواژه `max_length=72` بگذارید یا برای عبارت‌های بسیار بلند پیش‌هش HMAC-SHA256 + base64 اعمال کنید.
- **هزینه CPU و حلقه رویداد:** الگوریتم bcrypt عمداً زمان CPU مصرف می‌کند. آن را داخل مسیرهای `def` فراخوانی کنید (تا روی استخر ترد AnyIO اجرا شود) یا در مسیرهای `async def` با `await asyncio.to_thread(...)` به ترد کاری منتقل نمایید!

---

## ۳. توکن‌های JWT بدون حالت: Access در برابر Refresh

یک JSON Web Token از سه بخش Base64URL جداشده با نقطه تشکیل می‌شود: `Header.Payload.Signature`. **نکته حیاتی:** بدنه (Payload) توکن JWT فقط **امضا شده است، نه رمزنگاری**—هر کسی که توکن را در دست دارد می‌تواند ادعاهای آن را با Base64 بخواند! هرگز اسرار، گذرواژه یا داده‌های محرمانه حساس را داخل JWT قرار ندهید.

### معماری جفت Access + Refresh

```text
1. Client sends credentials -> POST /auth/login
2. Server verifies bcrypt hash -> issues:
     - access_token  (short TTL: 5-15 min, type="access", role="editor")
     - refresh_token (long TTL: 7-30 days, type="refresh")
3. Client calls API -> Authorization: Bearer <access_token>
     - Server verifies signature, exp, and asserts payload["type"] == "access"
4. Access token expires -> Client posts refresh_token to POST /auth/refresh
     - Server verifies signature, exp, asserts payload["type"] == "refresh"
     - Server rotates & issues a fresh token pair
```

### قوانین الزامی راستی‌آزمایی JWT

1. **همیشه لیست سفید صریح الگوریتم بدهید:** `jwt.decode(token, SECRET, algorithms=["HS256"])`. هرگز الگوریتم را از هدر نامطمئن توکن نخوانید (که راه را برای حمله `alg: none` یا اشتباه گرفتن کلید عمومی RS256 به‌جای کلید HS256 باز می‌کند).
2. **جداسازی اجباری فیلد `type`:** بدون بررسی `payload["type"] == "access"`، مهاجمی که Refresh Token بلندمدت را به سرقت ببرد می‌تواند مستقیماً از آن برای فراخوانی مسیرهای API استفاده کند.
3. **طراحی برای ابطال (Revocation):** توکن‌های کاملاً Stateless پیش از `exp` به‌سادگی باطل نمی‌شوند. عمر Access Token را کوتاه (۵ تا ۱۵ دقیقه) نگه دارید و هش `jti` (شناسه توکن) مربوط به Refresh Tokenها را در PostgreSQL یا Redis ذخیره کنید تا خروج کاربر یا سرقت توکن فوراً نشست را باطل کند.

---

## ۴. مجوزدهی (RBAC)، سیاست CORS و هدرهای امنیتی

### کنترل دسترسی مبتنی بر نقش (RBAC) با کارخانه وابستگی

به‌جای پراکنده کردن شرط‌های `if user.role != "admin": raise ...` درون توابع مسیر، یک کارخانه وابستگی پارامتری بسازید:

```python
def require_roles(*allowed_roles: str):
    allowed = frozenset(allowed_roles)

    def role_guard(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return role_guard


@app.delete("/admin/audit-reset")
def reset_audit(user: AuthenticatedUser = Depends(require_roles("admin"))):
    return {"admin": user.username}
```

### پیکربندی CORS (`CORSMiddleware`)

مرورگرها سیاست Same-Origin Policy را اعمال می‌کنند. هنگامی که فرانت‌اند در دامنه `https://app.example.com` به API در `https://api.example.com` درخواست می‌فرستد، مرورگر پیش از درخواست‌های غیرساده (مانند درخواست‌های دارای هدر `Authorization` یا `Content-Type: application/json`) یک درخواست Preflight از نوع `OPTIONS` ارسال می‌کند.

- **هرگز** مقدار `allow_origins=["*"]` را با `allow_credentials=True` ترکیب نکنید! افزون بر ناامن‌بودن، مرورگرها صراحتاً پاسخ wildcard را در حضور credentials رد می‌کنند.
- همیشه دامنه‌های مجاز (`["https://app.example.com"]`)، متدهای HTTP و هدرهای مجاز را صریحاً فهرست کنید.

### هدرهای دفاعی امنیتی HTTP

با یک میان‌افزار ASGI خالص (یا در لایه Reverse Proxy مانند Nginx/Cloudflare) حفاظت‌های پایه مرورگر را به تمام پاسخ‌ها بیفزایید:

- `X-Content-Type-Options: nosniff` — جلوگیری از حملات MIME-Sniffing XSS.
- `X-Frame-Options: DENY` (یا دستور `frame-ancestors 'none'` در CSP) — جلوگیری از Clickjacking.
- `Referrer-Policy: strict-origin-when-cross-origin` — محدود کردن نشت آدرس‌ها به سایت‌های ثالث.
- `Strict-Transport-Security: max-age=31536000; includeSubDomains` — اجبار استفاده از HTTPS در محیط تولید پشت TLS.

---

## ۵. مثال‌های قابل اجرا

| شماره | فایل | موضوع و هدف مثال | دستور اجرا (ویندوز) |
| :--- | :--- | :--- | :--- |
| ۰۰۱ | [`001_api_key_and_bearer_auth.py`](./examples/001_api_key_and_bearer_auth.py) | اعتبارسنجی `APIKeyHeader` در زمان ثابت با `secrets.compare_digest` + بررسی توکن با `HTTPBearer` و برگرداندن هدر استاندارد `WWW-Authenticate` در پاسخ `401`. | `cmd /c py -3.12 094_FastAPI/009_Authentication_Authorization_and_Security/examples/001_api_key_and_bearer_auth.py` |
| ۰۰۲ | [`002_jwt_auth_and_bcrypt_hashing.py`](./examples/002_jwt_auth_and_bcrypt_hashing.py) | جریان کامل `/auth/register`، `/auth/login`، `/auth/refresh` و `/auth/me` با `bcrypt` و `PyJWT` (`sub`، `iat`، `exp`، `type`، `role`) همراه با تست ردشدن توکن‌های منقضی، دستکاری‌شده و نوع اشتباه با کد `401`. | `cmd /c py -3.12 094_FastAPI/009_Authentication_Authorization_and_Security/examples/002_jwt_auth_and_bcrypt_hashing.py` |
| ۰۰۳ | [`003_rbac_permissions_and_cors.py`](./examples/003_rbac_permissions_and_cors.py) | گارد RBAC با `require_roles(...)` (تفکیک `401`، `403` و `200`)، بررسی درخواست Preflight در `CORSMiddleware` و تزریق هدرهای امنیتی با میان‌افزار ASGI خالص. | `cmd /c py -3.12 094_FastAPI/009_Authentication_Authorization_and_Security/examples/003_rbac_permissions_and_cors.py` |

### خروجی مورد انتظار و محدودیت‌ها

- **خروجی مورد انتظار:** هر اسکریپت مسیرهای موفق و ناموفق امنیتی (اعتبارنامه غایب، گذرواژه اشتباه، توکن منقضی، امضای دستکاری‌شده، نقش غیرمجاز و دامنه CORS نامعتبر) را با `TestClient` بررسی می‌کند و با کد خروج `0` پایان می‌یابد.
- **محدودیت‌ها:** کلیدها و جدول کاربران برای اجرای آفلاین در حافظه تعریف شده‌اند. در پروژه‌های واقعی هرگز `JWT_SECRET_KEY` را داخل سورس‌کد قرار ندهید؛ کلیدهای ۲۵۶ بیتی و بالاتر را از متغیرهای محیطی یا Secret Manager بخوانید و کاربران/توکن‌های باطل‌شده را در پایگاه‌داده یا Redis نگه دارید.

---

## ۶. اشتباهات رایج و تله‌ها

1. **مقایسه کلیدهای API یا امضاهای HMAC با `==`:** آسیب‌پذیر در برابر حملات Timing Side-Channel است. همیشه از `secrets.compare_digest` استفاده کنید.
2. **برگرداندن `401` به‌جای `403` (یا برعکس):** کد `401 Unauthorized` یعنی «شما چه کسی هستید؟» (احراز هویت ناموفق). کد `403 Forbidden` یعنی «هویت شما مشخص است اما اجازه این عمل را ندارید.»
3. **افشای وجود حساب کاربری در ورود:** برگرداندن پیام‌های متفاوت مانند `"User not found"` در برابر `"Wrong password"` امکان شمارش کاربران (User Enumeration) را می‌دهد. همیشه یک پیام یکسان (`"Invalid username or password"`) برگردانید.
4. **قراردادن کلید ضعیف JWT مانند `"secret"` یا `"dev"`:** مهاجم می‌تواند توکن ره‌گیری‌شده را به‌صورت آفلاین Brute-Force کند. کلید را با دستور `python -c "import secrets; print(secrets.token_urlsafe(32))"` تولید کنید.
5. **ذخیره JWT در `localStorage` بدون دفاع XSS:** هر آسیب‌پذیری XSS می‌تواند تمام محتوای `localStorage` را سرقت کند. برای برنامه‌های وب مرجح است در صورت امکان از کوکی‌های `HttpOnly; Secure; SameSite=Lax` (همراه با محافظت CSRF) استفاده کنید.
6. **ترکیب `allow_origins=["*"]` با `allow_credentials=True`:** قوانین CORS مرورگر را نقض می‌کند و امنیت Cross-Origin را تضعیف می‌نماید.

---

## ۷. تمرین‌های عملی

1. **لیست ابطال توکن (`jti`):** فایل `002_jwt_auth_and_bcrypt_hashing.py` را طوری گسترش دهید که هر Refresh Token دارای ادعای یکتای `jti` (از نوع UUID) باشد؛ مسیر `POST /auth/logout` را اضافه کنید که `jti` را به مجموعه `REVOKED_JTIS` بیفزاید و اثبات کنید پس از خروج، آن Refresh Token دیگر قادر به صدور Access Token جدید نیست.
2. **مجوزدهی مبتنی بر مالکیت منبع (Ownership/ABAC):** فایل `003_rbac_permissions_and_cors.py` را با مسیر `DELETE /articles/{article_id}` گسترش دهید به‌گونه‌ای که نقش `admin` بتواند هر مقاله‌ای را حذف کند، اما نقش `editor` تنها مجاز به حذف مقاله‌هایی باشد که `article.author == user.username` است (در غیر این صورت `403` برگردد).
3. **وابستگی احراز هویت دوگانه:** فایل `001_api_key_and_bearer_auth.py` را با مسیر `/hybrid/status` گسترش دهید که **یا** یک `X-API-Key` معتبر **یا** یک توکن `Authorization: Bearer` معتبر را بپذیرد و در پاسخ اعلام کند کدام مکانیسم احراز هویت موفق شده است.

---

## منابع رسمی

- [آموزش رسمی امنیت در FastAPI](https://fastapi.tiangolo.com/tutorial/security/)
- [مستندات رسمی PyJWT](https://pyjwt.readthedocs.io/en/stable/)
- [راهنمای OWASP درباره ذخیره گذرواژه‌ها](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [راهنمای OWASP درباره JSON Web Token](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [مستندات رسمی CORS در FastAPI](https://fastapi.tiangolo.com/tutorial/cors/)

</div>
