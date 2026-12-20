[Persian](./009_Authentication_Authorization_and_Security_Persian.md) | [Topic Index](../README_English.md) | [Previous: Ch 008 - Databases, SQLAlchemy 2, and Migrations](../008_Databases_SQLAlchemy_2_and_Migrations/008_Databases_SQLAlchemy_2_and_Migrations_English.md) | [Next: Ch 010 - Middleware, APIRouter, and Clean Architecture](../010_Middleware_APIRouter_and_Clean_Architecture/010_Middleware_APIRouter_and_Clean_Architecture_English.md)

# Chapter 009: Authentication, Authorization, and Security Hardening

Security in a web API rests on two distinct pillars: **Authentication** (proving *who* the caller is — returning HTTP `401 Unauthorized` when missing or invalid) and **Authorization** (deciding *what* an authenticated caller is allowed to do — returning HTTP `403 Forbidden` when permissions are insufficient). FastAPI's dependency injection system and `fastapi.security` utilities integrate cleanly with OpenAPI (Swagger UI's "Authorize" button) while letting you compose fine-grained guards without duplicating checks across endpoints.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Distinguish Authentication (`401`) from Authorization (`403`) and implement constant-time secret verification with `secrets.compare_digest`.
2. Protect endpoints with `APIKeyHeader`, `HTTPBearer`, and understand standard OAuth2 password flows (`OAuth2PasswordBearer` + `OAuth2PasswordRequestForm`).
3. Hash and verify user passwords safely using `bcrypt` (understanding salting, cost factors, and why raw SHA-256 is insecure).
4. Issue, verify, and refresh signed JWTs (`PyJWT`) using short-lived access tokens and long-lived refresh tokens with explicit claim validation (`exp`, `iat`, `sub`, `type`, `role`).
5. Implement reusable **RBAC** dependency factories (`require_roles(...)`), strict **CORS** rules, and defensive HTTP security headers.

---

## 1. Authentication Schemes in FastAPI

FastAPI provides OpenAPI-aware security extractors inside `fastapi.security`:

| Scheme Class | HTTP Location | Typical Use Case | Notes |
| :--- | :--- | :--- | :--- |
| `APIKeyHeader(name="X-API-Key")` | Custom HTTP header | Service-to-service calls, webhooks, partner APIs | Always compare keys with `secrets.compare_digest` to prevent timing attacks. |
| `HTTPBearer()` | `Authorization: Bearer <token>` | JSON login APIs, JWT tokens, opaque session tokens | Cleanest choice when your login endpoint accepts `application/json`. |
| `OAuth2PasswordBearer(tokenUrl="/token")` | `Authorization: Bearer <token>` + Swagger password form | OAuth2 Password Flow with interactive Swagger UI login | Pairs with `OAuth2PasswordRequestForm` (`application/x-www-form-urlencoded`), which requires installing **`python-multipart`**. |

### Note on `OAuth2PasswordBearer` & `OAuth2PasswordRequestForm`

When using the classic OAuth2 form-encoded login endpoint in production (requiring `pip install python-multipart`):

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

Because `python-multipart` is optional and not installed in this offline workspace, our runnable Example 002 uses a standard JSON `LoginRequest` Pydantic model paired with `HTTPBearer`—which is also the preferred pattern for modern SPA/mobile clients.

---

## 2. Password Hashing with `bcrypt`

Never store plaintext passwords—and **never** hash passwords with fast cryptographic digests like MD5, SHA-1, or SHA-256. Modern GPUs compute billions of unsalted SHA-256 hashes per second.

Password hashes must use a **slow, salted, memory/work-factor-tuned Key Derivation Function (KDF)** such as **Argon2id** or **bcrypt**:

```python
import bcrypt


def hash_password(plain_password: str) -> str:
    # Work factor (rounds): 10-12 is typical in production (~60-250ms per check).
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), stored_hash.encode("utf-8"))
```

### Critical Bcrypt Details

- **Per-User Random Salt:** `bcrypt.gensalt()` embeds a unique cryptographic salt right inside the output string (`$2b$12$<22-char-salt><31-char-hash>`), defeating rainbow tables.
- **72-Byte Input Limit:** Classic bcrypt truncates inputs longer than 72 UTF-8 bytes (and newer `bcrypt` versions raise `ValueError`). Enforce `max_length=72` on password validation schemas or pre-hash with HMAC-SHA256 + base64 if you must allow arbitrary-length passphrases.
- **CPU Cost & Event Loop:** Bcrypt intentionally burns CPU time. Call it inside `def` endpoints (so it runs on AnyIO's worker thread pool) or offload it with `await asyncio.to_thread(...)` inside `async def` routes!

---

## 3. Stateless JWTs: Access vs. Refresh Tokens

A JSON Web Token (JWT) consists of three Base64URL-encoded segments: `Header.Payload.Signature`. **Important:** JWT payloads are **signed, NOT encrypted**—anyone holding the token can Base64-decode its claims! Never place secrets, passwords, or sensitive PII inside JWT claims.

### Access + Refresh Architecture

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

### Mandatory JWT Verification Rules

1. **Always pass an explicit algorithm whitelist:** `jwt.decode(token, SECRET, algorithms=["HS256"])`. Never derive the algorithm from the untrusted token header (which invites `alg: none` or asymmetric-to-symmetric key-confusion attacks).
2. **Enforce `type` claim separation:** Without checking `payload["type"] == "access"`, an attacker who steals a long-lived refresh token could use it directly on API endpoints (and vice versa).
3. **Plan for Revocation:** Pure stateless JWTs cannot be instantly invalidated before `exp`. Keep access tokens short-lived (5–15 minutes) and store refresh token `jti` (JWT ID) hashes in PostgreSQL or Redis so logout/compromise can revoke sessions immediately.

---

## 4. Authorization (RBAC), CORS, and Security Headers

### Role-Based Access Control (RBAC) via Dependency Factory

Instead of scattering `if user.role != "admin": raise ...` throughout route handlers, build a parameterized dependency factory:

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

### CORS Configuration (`CORSMiddleware`)

Browsers enforce the Same-Origin Policy. When a frontend at `https://app.example.com` calls an API at `https://api.example.com`, browsers send an `OPTIONS` preflight request before non-simple requests (e.g., requests carrying `Authorization` or JSON `Content-Type`).

- **Never** combine `allow_origins=["*"]` with `allow_credentials=True`! Not only is it unsafe, browsers explicitly reject wildcard origins when credentials (cookies/Authorization) are enabled.
- Always enumerate exact trusted origins (`["https://app.example.com"]`), allowed HTTP methods, and allowed headers.

### Defensive HTTP Security Headers

Attach baseline browser protections to every HTTP response via pure ASGI middleware (or at your reverse proxy like Nginx/Cloudflare):

- `X-Content-Type-Options: nosniff` — stops MIME-sniffing XSS attacks.
- `X-Frame-Options: DENY` (or CSP `frame-ancestors 'none'`) — prevents clickjacking.
- `Referrer-Policy: strict-origin-when-cross-origin` — limits URL leakage to third parties.
- `Strict-Transport-Security: max-age=31536000; includeSubDomains` — enforce HTTPS in production behind TLS.

---

## 5. Runnable Examples

| # | File | What It Demonstrates | Run Command (Windows) |
| :--- | :--- | :--- | :--- |
| 001 | [`001_api_key_and_bearer_auth.py`](./examples/001_api_key_and_bearer_auth.py) | `APIKeyHeader` with constant-time `secrets.compare_digest` + `HTTPBearer` token validation and proper `WWW-Authenticate` 401 headers. | `cmd /c py -3.12 094_FastAPI/009_Authentication_Authorization_and_Security/examples/001_api_key_and_bearer_auth.py` |
| 002 | [`002_jwt_auth_and_bcrypt_hashing.py`](./examples/002_jwt_auth_and_bcrypt_hashing.py) | Complete `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me` flow using `bcrypt` + `PyJWT` (`sub`, `iat`, `exp`, `type`, `role`), verifying expired, tampered, and wrong-type tokens all return `401`. | `cmd /c py -3.12 094_FastAPI/009_Authentication_Authorization_and_Security/examples/002_jwt_auth_and_bcrypt_hashing.py` |
| 003 | [`003_rbac_permissions_and_cors.py`](./examples/003_rbac_permissions_and_cors.py) | Reusable `require_roles(...)` RBAC guard (`401` vs `403` vs `200`), strict `CORSMiddleware` preflight verification, and pure ASGI security headers middleware. | `cmd /c py -3.12 094_FastAPI/009_Authentication_Authorization_and_Security/examples/003_rbac_permissions_and_cors.py` |

### Expected Output & Limitations

- **Expected Output:** Each script verifies both positive and negative security paths (missing credentials, wrong password, expired token, tampered signature, insufficient role, blocked CORS origin) via `TestClient` and exits with code `0`.
- **Limitations:** Secrets and user stores are defined in-memory for offline reproducibility. Never hardcode `JWT_SECRET_KEY` in source control; load 256-bit+ keys from environment variables or a secret manager (AWS Secrets Manager, GCP Secret Manager, HashiCorp Vault) and store users/revoked JTIs in a database or Redis.

---

## 6. Common Mistakes & Pitfalls

1. **Comparing API keys or HMAC signatures with `==`:** Vulnerable to timing side-channel attacks. Always use `secrets.compare_digest`.
2. **Returning `401` instead of `403` (or vice versa):** `401 Unauthorized` means "who are you?" (missing/invalid credentials). `403 Forbidden` means "I know who you are, and you don't have permission."
3. **Leaking account existence on login:** Returning `"User not found"` vs. `"Wrong password"` enables user enumeration. Always return one uniform message (`"Invalid username or password"`).
4. **Hardcoding weak JWT secrets like `"secret"` or `"dev"`:** Easily brute-forced offline against captured JWTs. Generate secrets with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
5. **Storing JWTs in `localStorage` without XSS defenses:** Any XSS bug can exfiltrate `localStorage`. Prefer `HttpOnly; Secure; SameSite=Lax` cookies (with CSRF protection) for browser SPAs when possible.
6. **Using `allow_origins=["*"]` with `allow_credentials=True`:** Breaks browser CORS rules and weakens cross-origin security.

---

## 7. Practice Exercises

1. **Token Revocation List (`jti`):** Extend `002_jwt_auth_and_bcrypt_hashing.py` to include a UUID `jti` claim in every refresh token, add a `POST /auth/logout` endpoint that adds the refresh token's `jti` to a `REVOKED_JTIS` set, and verify that a logged-out refresh token can no longer mint new access tokens.
2. **Resource-Ownership Authorization (ABAC/Ownership):** Extend `003_rbac_permissions_and_cors.py` with a `DELETE /articles/{article_id}` route that allows an `admin` to delete any article, while an `editor` may only delete articles where `article.author == user.username` (returning `403` otherwise).
3. **Dual-Auth Dependency:** Modify `001_api_key_and_bearer_auth.py` to add an endpoint `/hybrid/status` that accepts **either** a valid `X-API-Key` **or** a valid `Authorization: Bearer` token, returning which authentication mechanism succeeded.

---

## References

- [FastAPI Security Tutorial](https://fastapi.tiangolo.com/tutorial/security/)
- [PyJWT Official Documentation](https://pyjwt.readthedocs.io/en/stable/)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [OWASP JSON Web Token Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [FastAPI CORS Documentation](https://fastapi.tiangolo.com/tutorial/cors/)
