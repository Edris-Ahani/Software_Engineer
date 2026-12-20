# Chapter 002: Routing, Path, and Query Parameters

[Persian](./002_Routing_Path_and_Query_Parameters_Persian.md) | [Course Index](../README_English.md) | [← Previous: Chapter 001](../001_Introduction_ASGI_and_Installation/001_Introduction_ASGI_and_Installation_English.md) | [Next: Chapter 003 — Request Body and Pydantic v2 →](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_English.md)

---

## 1. How FastAPI Routing Works

FastAPI delegates URL routing to **Starlette's router**, mapping HTTP methods (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`, `HEAD`) and path templates to Python callables. FastAPI inspects every function parameter and automatically classifies its source:

1. **Path parameter**: Name matches a `{placeholder}` in the route template.
2. **Body parameter**: Parameter type is a Pydantic `BaseModel` (or explicitly marked with `Body(...)`).
3. **Header / Cookie / Dependency**: Explicitly marked with `Header()`, `Cookie()`, or `Depends()`.
4. **Query parameter**: Any remaining scalar or sequence parameter (or Pydantic model wrapped in `Annotated[Model, Query()]`).

### Deterministic Route Ordering

Starlette evaluates routes **top-to-bottom in registration order**. If you declare `/users/{user_id}` *before* `/users/me`, a request to `GET /users/me` matches `/users/{user_id}` with `user_id="me"` and fails integer validation with `422 Unprocessable Entity` (or executes the wrong handler if `user_id: str`).

**Production Rule**: Always declare **specific/static routes before parameterized routes** sharing the same prefix:

```python
@app.get("/users/me")
def get_current_user() -> dict[str, str]:
    return {"user": "me"}


@app.get("/users/{user_id}")
def get_user_by_id(user_id: int) -> dict[str, int]:
    return {"user_id": user_id}
```

---

## 2. Path Parameters, Enums, and Path Converters

### Type Conversion & Validation

When you declare `user_id: int`, FastAPI parses the URL string using Pydantic v2. If parsing or numeric constraints fail, FastAPI automatically returns HTTP `422` with a structured JSON list of validation errors (`loc`, `msg`, `type`, `input`) before your endpoint body ever runs.

### Constrained Values with `str, Enum`

Inheriting from both `str` and `Enum` (or `StrEnum` in Python 3.11+) constrains path parameters to a closed set of values and renders an interactive dropdown in Swagger UI and an `"enum"` list in OpenAPI 3.1:

```python
from enum import Enum

class EnvironmentName(str, Enum):
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"
```

### Path Converters for File Paths

By default `{name}` stops at `/`. If a route needs to capture slashes (such as object-storage keys), use Starlette's `:path` converter:

```python
@app.get("/files/{file_path:path}")
def read_file_key(file_path: str) -> dict[str, str]:
    return {"key": file_path}
```

> **Security Warning**: Never join a `{file_path:path}` directly onto a filesystem path without resolving and verifying containment inside a base directory (`Path.resolve().is_relative_to(...)`), otherwise attackers can perform path traversal (`../../etc/passwd`).

---

## 3. Query Parameters: Required, Optional, Booleans, and Lists

- **Required Query Parameter**: No default value (`keyword: str`). Omitting `?keyword=...` yields `422`.
- **Optional Query Parameter**: Default value (`q: str | None = None`, `limit: int = 10`).
- **Boolean Coercion**: FastAPI parses `true`, `1`, `yes`, `on`, `t` as `True` and `false`, `0`, `no`, `off`, `f` as `False` (case-insensitive).
- **Repeated Query Lists**: Declaring `tag: Annotated[list[str] | None, Query()] = None` accepts `?tag=python&tag=async` and yields `["python", "async"]`. Without `Query()`, FastAPI would treat `list[str]` as a JSON request body!

### Designing Production Pagination & Filtering

1. Always enforce an upper bound on `limit` (e.g., `le=100`) to prevent accidental or malicious full-table dumps.
2. Restrict `sort_by` and `order` with `Literal[...]` or an `Enum` so user input is never interpolated into SQL `ORDER BY` clauses.
3. Return pagination metadata (`total`, `offset`, `limit`, `items`) or use cursor-based pagination for very large datasets where high `OFFSET` values degrade database performance.

---

## 4. Modern `Annotated` Style & Pydantic Query Models

FastAPI strongly recommends `typing.Annotated` over placing `Query(...)` or `Path(...)` as default values:

```python
# Recommended (FastAPI 0.95+ / Pydantic v2)
def get_item(
    item_id: Annotated[int, Path(gt=0)],
    q: Annotated[str | None, Query(min_length=2, max_length=50)] = None,
) -> dict[str, object]:
    ...
```

Why `Annotated` is superior:
- Works seamlessly when calling the Python function directly in unit tests (no `QueryInfo` object leaking as the default value).
- Enables reusable type aliases like `SkuQuery = Annotated[str, Query(alias="sku-code", pattern=r"^[A-Z]{3}-\d{4}$")]`.
- Eliminates parameter ordering issues (required vs. optional defaults) and keeps `mypy`/`pyright` completely happy.

### Pydantic Query Parameter Models (FastAPI 0.115+)

When an endpoint takes 5+ related query parameters, group them into a Pydantic `BaseModel` and bind it with `Annotated[ProductFilterParams, Query()]`:

```python
class ProductFilterParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, gt=0, le=100)
    offset: int = Field(default=0, ge=0)
    order_by: Literal["created_at", "updated_at", "price"] = "created_at"
    tags: list[str] = Field(default_factory=list)


@app.get("/products")
def list_products(filters: Annotated[ProductFilterParams, Query()]) -> dict[str, object]:
    return {"applied_filters": filters.model_dump()}
```

Setting `ConfigDict(extra="forbid")` is a powerful API hygiene technique: clients sending misspelled query keys like `?limt=5` immediately receive a `422` error instead of silently falling back to the default `limit=20`.

---

## 5. OpenAPI Representation Notes

- `Path(...)` and `Query(...)` metadata (`title`, `description`, `examples`, `deprecated=True`) flow straight into the OpenAPI 3.1 `parameters` array.
- Query parameter aliases such as `alias="sku-code"` expose `sku-code` in the URL and OpenAPI schema while keeping Pythonic `sku` inside your handler.
- `Literal` and `Enum` types generate strict JSON Schema `enum` definitions that code generators convert into typed union types.

---

## 6. Runnable Examples

### Example 001: Path Parameters, Enums, and Route Ordering
- **File**: [examples/001_path_params_enums_and_ordering.py](./examples/001_path_params_enums_and_ordering.py)
- **Purpose**: Demonstrates static route precedence (`/users/me` before `/users/{user_id}`), `Enum` path validation, numeric `Path(gt=0, le=1_000_000)` constraints, and `200` vs. `422` responses.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples\001_path_params_enums_and_ordering.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/002_Routing_Path_and_Query_Parameters/examples/001_path_params_enums_and_ordering.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_path_params_enums_and_ordering:app --app-dir 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /users/me -> 200 {'user': 'current_authenticated_user', 'role': 'engineer'}
  GET /users/42 -> 200 {'user_id': 42, 'profile': 'user-42'}
  GET /users/0 -> 422 greater_than
  GET /users/alice -> 422 int_parsing
  GET /deployments/staging -> 200 {'environment': 'staging', 'debug_enabled': False}
  GET /deployments/qa -> 422 enum
  All Chapter 002 Example 001 checks passed.
  ```
- **Limitations**: Uses static mock responses; authentication for `/users/me` is covered in later security chapters.

### Example 002: Query Filtering, Repeated Tags, Sorting, and Pagination
- **File**: [examples/002_query_params_filtering_and_pagination.py](./examples/002_query_params_filtering_and_pagination.py)
- **Purpose**: Shows optional and required query parameters, repeated `?tag=python&tag=async` parsing, `Literal` sort validation, and `offset`/`limit` pagination.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples\002_query_params_filtering_and_pagination.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/002_Routing_Path_and_Query_Parameters/examples/002_query_params_filtering_and_pagination.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_query_params_filtering_and_pagination:app --app-dir 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /books?tag=python&tag=async -> 200 2 matches
  GET /books (paginated) -> 200 [55, 45]
  GET /books/search?keyword=python -> 200 1
  GET /books/search (missing keyword) -> 422 missing
  All Chapter 002 Example 002 checks passed.
  ```
- **Limitations**: Filters an in-memory list; production services push filtering, sorting, and pagination down into SQL/search indexes.

### Example 003: Annotated Constraints & Pydantic Query Models
- **File**: [examples/003_annotated_constraints_and_models.py](./examples/003_annotated_constraints_and_models.py)
- **Purpose**: Demonstrates reusable `Annotated` aliases (`sku-code` with regex `pattern`) and FastAPI 0.115+ `Annotated[ProductFilterParams, Query()]` with `extra="forbid"`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples\003_annotated_constraints_and_models.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/002_Routing_Path_and_Query_Parameters/examples/003_annotated_constraints_and_models.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_annotated_constraints_and_models:app --app-dir 094_FastAPI\002_Routing_Path_and_Query_Parameters\examples --reload
  ```
- **Expected Output**:
  ```text
  GET /inventory/lookup?sku-code=LAP-2025 -> 200 {'sku': 'LAP-2025', 'warehouse': 'EU-CENTRAL-1'}
  GET /inventory/lookup?sku-code=invalid -> 422 string_pattern_mismatch
  GET /products (valid model) -> 200 {'limit': 5, 'offset': 10, 'order_by': 'price', 'tags': ['sale', 'new']}
  GET /products?unknown_param=1 -> 422 extra_forbidden
  All Chapter 002 Example 003 checks passed.
  ```
- **Limitations**: Query parameter models require FastAPI >= 0.115.0; older versions used `Depends(FilterModel)` with limited `extra="forbid"` support.

---

## 7. Common Mistakes & Pitfalls

1. **Forgetting `Query()` on `list[str]`**: Writing `tags: list[str] | None = None` without `Annotated[..., Query()]` makes FastAPI expect a JSON body instead of `?tags=a&tags=b`.
2. **Putting `default=...` Inside `Query()` Together with `Annotated`**: FastAPI forbids `Annotated[int, Query(default=10)] = 10`. Place the default value strictly outside `Annotated`: `Annotated[int, Query(ge=1)] = 10`.
3. **Dynamic Route Shadowing Static Route**: Registering `/items/{item_id}` before `/items/featured` breaks `/items/featured`.
4. **Silent Misspelled Query Parameters**: By default, extra query parameters are ignored. Use a Pydantic Query Model with `ConfigDict(extra="forbid")` on strict public endpoints to catch client bugs early.

---

## 8. Practice Exercises

1. **Add Range Validation**: Extend Example 002's `/books` endpoint with `min_price` and `max_price` parameters; if `min_price > max_price`, raise an `HTTPException(status_code=400, ...)` (or validate via a Pydantic Query Model!).
2. **Add an `include_archived` Boolean Filter**: Add a boolean query parameter to `ProductFilterParams` in Example 003 and test `?include_archived=yes`, `?include_archived=0`, and `?include_archived=maybe` (expecting `422`).
3. **Path Converter Practice**: Create a route `GET /assets/{asset_path:path}` that returns the filename and extension parsed with `pathlib.PurePosixPath`, while rejecting any path containing `..` segments.

---

[← Previous: Chapter 001](../001_Introduction_ASGI_and_Installation/001_Introduction_ASGI_and_Installation_English.md) | [Next: Chapter 003 — Request Body and Pydantic v2 →](../003_Request_Body_and_Pydantic_v2/003_Request_Body_and_Pydantic_v2_English.md)
