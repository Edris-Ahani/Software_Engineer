# Chapter 006: Dependency Injection Deep Dive

[Persian](./006_Dependency_Injection_Deep_Dive_Persian.md) | [Course Index](../README_English.md) | [← Previous: Chapter 005](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_English.md) | [Next: Chapter 007 — Async, Background Tasks, and Lifespan →](../007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_English.md)

---

## 1. Why FastAPI's Dependency Injection System Is a Game-Changer

FastAPI's **Dependency Injection (DI)** system is far more than a helper for sharing query parameters—it is a declarative, statically inspectable **Directed Acyclic Graph (DAG)** solver built directly into the request pipeline.

Every dependency declared with `Depends(...)` can:
- Read path, query, header, cookie, or body parameters—and automatically merge them into the endpoint's **OpenAPI 3.1** documentation.
- Depend recursively on other dependencies (sub-dependencies).
- Manage scoped resource lifecycles (`yield` setup/teardown) for database sessions, HTTP clients, and distributed locks.
- Be swapped cleanly at test time via `app.dependency_overrides` with zero monkey-patching.

---

## 2. Three Ways to Define and Attach Dependencies

### 2.1 Function Dependencies + `Annotated` Type Aliases

Define a focused function and wrap it in a reusable `Annotated` alias so dozens of endpoints stay DRY:

```python
PaginationDep = Annotated[PaginationParams, Depends(get_pagination)]

@app.get("/articles")
def list_articles(pagination: PaginationDep) -> dict[str, object]:
    ...
```

### 2.2 Parameterized Callable Class Dependencies

When a dependency needs configuration (such as required roles, rate limits, or feature-flag names), implement `__init__` + `__call__`:

```python
class RoleChecker:
    def __init__(self, allowed_roles: set[str]) -> None:
        self.allowed_roles = allowed_roles

    def __call__(self, x_user_role: Annotated[str, Header()] = "guest") -> str:
        if x_user_role not in self.allowed_roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return x_user_role

require_admin = RoleChecker(allowed_roles={"admin", "superadmin"})
```

Each instance (`require_admin`, `require_editor`) is a valid callable for `Depends(...)`!

### 2.3 Path-, Router-, and App-Level Dependencies (`dependencies=[...]`)

When a dependency performs a side effect or security check whose return value is not needed inside the route handler (such as verifying an API key or enforcing rate limits), attach it via `dependencies=[Depends(...)]`:
- **Single route**: `@app.get("/secret", dependencies=[Depends(verify_api_key)])`
- **Entire router**: `APIRouter(prefix="/admin", dependencies=[Depends(verify_api_key)])`
- **Entire application**: `FastAPI(dependencies=[Depends(verify_global_header)])`

---

## 3. Sub-Dependency DAGs & Per-Request Caching

Suppose an endpoint depends on both `get_audit_context` and `get_billing_context`, and *both* depend on `generate_request_token` (or `get_current_user` / `get_db_session`):

```text
          generate_request_token
             /              \
  get_audit_context    get_billing_context
             \              /
            cached_dag_endpoint
```

- **Default (`use_cache=True`)**: FastAPI caches the result of `generate_request_token` **for the duration of that single HTTP request**. Both branches receive the exact same token/user/DB session, avoiding redundant JWT decoding or duplicate DB connections. On the next HTTP request, the cache starts fresh.
- **Opt-Out (`use_cache=False`)**: Forces FastAPI to re-execute the dependency every single time it appears in the graph (useful for generating distinct nonces, fresh cursors, or independent transactions).

---

## 4. Resource Lifecycles with `yield` Dependencies

Generator dependencies (`yield`) let you pair resource acquisition and guaranteed cleanup in one function using `try / yield / except / finally`:

```python
def get_db_session() -> Iterator[FakeTransactionSession]:
    session = FakeTransactionSession(label="prod_db")
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
```

### Exact Execution Timeline of `yield` Cleanup

1. Code **before `yield`** runs before the endpoint handler.
2. FastAPI passes the yielded object to the endpoint (and any sibling dependencies sharing it).
3. If the endpoint returns normally, execution resumes right after `yield` (committing cleanly), then runs `finally` (closing the session).
4. If the endpoint (or a downstream dependency) raises an exception (including `HTTPException`), FastAPI throws that exception *into* the generator at the `yield` point—triggering `except` (`rollback()`) and `finally` (`close()`).
5. Always re-raise inside `except` unless you deliberately want to suppress or translate the exception!

> **Subtle Production Detail (FastAPI 0.106+)**: Cleanup after `yield` executes *before* sending the HTTP response body for regular endpoints (or after streaming finishes for `StreamingResponse`), meaning errors raised during `session.commit()` can still be caught and converted into HTTP error responses.

---

## 5. Testing Without Monkey-Patching: `app.dependency_overrides`

Instead of fragile `unittest.mock.patch` string paths, FastAPI exposes a dictionary `app.dependency_overrides[original_callable] = fake_callable`:

```python
app.dependency_overrides[get_db_session] = override_get_db_session
try:
    response = client.post("/transfers?amount=250")
    assert response.status_code == 200
finally:
    app.dependency_overrides.clear()
```

Always clear overrides in a `finally` block (or a `pytest` fixture teardown) so test doubles never leak between test cases.

---

## 6. Runnable Examples

### Example 001: Function, Callable Class, and Router-Level Dependencies
- **File**: [examples/001_function_and_class_dependencies.py](./examples/001_function_and_class_dependencies.py)
- **Purpose**: Combines a reusable pagination function dependency, a callable `RoleChecker` class dependency, and an `APIRouter` protected by `dependencies=[Depends(verify_api_key)]`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples\001_function_and_class_dependencies.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/006_Dependency_Injection_Deep_Dive/examples/001_function_and_class_dependencies.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_function_and_class_dependencies:app --app-dir 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /articles?offset=5&limit=3 -> 200 ['article-6', 'article-7', 'article-8']
  GET /admin/audit-logs (no API key) -> 401 {'detail': 'Invalid or missing X-API-Key header'}
  GET /admin/audit-logs (viewer role) -> 403 {'detail': "Role 'viewer' is not permitted; requires ['admin', 'superadmin']"}
  GET /admin/audit-logs (admin) -> 200 {'actor_role': 'admin', 'offset': 0, 'limit': 5, 'logs': ['deploy:v1.2', 'rotate:key']}
  All Chapter 006 Example 001 checks passed.
  ```
- **Limitations**: Uses a static header API key and role header for clarity; production systems extract roles from signed JWTs or OAuth2 tokens.

### Example 002: Sub-Dependency DAG & Per-Request Caching
- **File**: [examples/002_sub_dependencies_and_caching.py](./examples/002_sub_dependencies_and_caching.py)
- **Purpose**: Demonstrates diamond-shaped sub-dependencies proving `use_cache=True` invokes a shared dependency once per request while `use_cache=False` invokes it at every injection point.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples\002_sub_dependencies_and_caching.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/006_Dependency_Injection_Deep_Dive/examples/002_sub_dependencies_and_caching.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_sub_dependencies_and_caching:app --app-dir 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /dag/cached (1st request) -> 200 {'audit': {'audit_token': 'tok-1'}, 'billing': {'billing_token': 'tok-1'}, 'token_calls_so_far': 1}
  GET /dag/cached (2nd request) -> 200 {'audit': {'audit_token': 'tok-2'}, 'billing': {'billing_token': 'tok-2'}, 'token_calls_so_far': 2}
  GET /dag/uncached -> 200 {'first_nonce': 'nonce-1', 'second_nonce': 'nonce-2', 'nonce_calls_so_far': 2}
  All Chapter 006 Example 002 checks passed.
  ```
- **Limitations**: Uses module-level counters strictly to observe invocation counts during single-threaded testing; never rely on mutable module globals for multi-worker state.

### Example 003: `yield` Resource Lifecycle & `app.dependency_overrides`
- **File**: [examples/003_yield_dependencies_and_overrides.py](./examples/003_yield_dependencies_and_overrides.py)
- **Purpose**: Demonstrates transactional `open -> execute -> commit/rollback -> close` cleanup via a `yield` dependency and swapping the dependency cleanly with `app.dependency_overrides`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples\003_yield_dependencies_and_overrides.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/006_Dependency_Injection_Deep_Dive/examples/003_yield_dependencies_and_overrides.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_yield_dependencies_and_overrides:app --app-dir 094_FastAPI\006_Dependency_Injection_Deep_Dive\examples --reload
  ```
- **Expected Output**:
  ```text
  Success lifecycle -> ['prod_db:open', 'prod_db:execute:TRANSFER 500', 'prod_db:commit', 'prod_db:close']
  Failure lifecycle -> ['prod_db:open', 'prod_db:rollback', 'prod_db:close']
  Override lifecycle -> ['in_memory_test_db:open', 'in_memory_test_db:execute:TRANSFER 250', 'in_memory_test_db:commit', 'in_memory_test_db:close']
  All Chapter 006 Example 003 checks passed.
  ```
- **Limitations**: Simulates a database session in memory; real SQLAlchemy 2.0 session integration is covered in the Database & SQLAlchemy chapter.

---

## 7. Common Mistakes & Pitfalls

1. **Swallowing Exceptions Inside a `yield` Dependency**: Writing `except Exception: session.rollback()` *without* `raise` silently swallows the error and leaves FastAPI confused or returning a `500` generator error. Always re-raise after rolling back.
2. **Forgetting to Clear `app.dependency_overrides`**: Leaving test overrides registered causes later tests in the same process to accidentally run against mocks instead of real code.
3. **Confusing `Depends(MyClass)` with `Depends(MyClass())`**:
   - `Depends(MyClass)` asks FastAPI to call `MyClass.__init__(...)` per request using FastAPI's parameter resolution.
   - `Depends(MyClass(config=...))` asks FastAPI to call `instance.__call__(...)` per request.
4. **Assuming Dependency Cache Persists Across Requests**: `use_cache=True` caches *only within a single request*. For cross-request caching (e.g., configuration or JWKS keys), use `functools.lru_cache` or `app.state` initialized in Lifespan.

---

## 8. Practice Exercises

1. **Multi-Tenant Header Dependency**: Add a `get_tenant_id(x_tenant_id: Annotated[str, Header()]) -> str` dependency to Example 001 and inject it into `read_audit_logs` so audit logs include `"tenant_id"`.
2. **Override a Sub-Dependency**: In Example 002, use `app.dependency_overrides[generate_request_token] = lambda: "fixed-test-token"` to verify that overriding the root node automatically affects both `get_audit_context` and `get_billing_context`.
3. **Async `yield` Dependency**: Convert `get_db_session` in Example 003 into an `async def` async generator (`AsyncIterator[FakeTransactionSession]`) and verify that all three lifecycle tests still pass identically.

---

[← Previous: Chapter 005](../005_Error_Handling_and_Validation_Customization/005_Error_Handling_and_Validation_Customization_English.md) | [Next: Chapter 007 — Async, Background Tasks, and Lifespan →](../007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_English.md)
