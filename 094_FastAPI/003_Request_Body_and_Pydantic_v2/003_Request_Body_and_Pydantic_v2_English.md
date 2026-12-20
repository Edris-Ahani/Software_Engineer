# Chapter 003: Request Body Validation and Pydantic v2

[Persian](./003_Request_Body_and_Pydantic_v2_Persian.md) | [Course Index](../README_English.md) | [← Previous: Chapter 002](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_English.md) | [Next: Chapter 004 — Responses, Status Codes, and Headers →](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_English.md)

---

## 1. Why Pydantic v2 Is FastAPI's Data Engine

Every JSON request body in FastAPI is parsed and validated by **Pydantic v2** (`pydantic-core`, written in Rust). Compared to Pydantic v1, v2 delivers 5x–50x faster validation, strict schema compilation, cleaner serialization APIs (`model_dump()`, `model_validate()`, `model_dump_json()`), and first-class OpenAPI 3.1 / JSON Schema 2020-12 compatibility.

### Essential `ConfigDict` Settings for Production APIs

| Setting | Purpose | Recommended Use |
| :--- | :--- | :--- |
| `extra="forbid"` | Rejects undeclared JSON fields with `422` | Public write endpoints (`POST`/`PATCH`) to prevent mass-assignment bugs or client typos |
| `str_strip_whitespace=True` | Strips leading/trailing whitespace before length/pattern checks | User names, emails, addresses, and search terms |
| `populate_by_name=True` | Allows constructing a model by either Python field name or JSON `alias` | Internal unit tests + camelCase JSON APIs |
| `from_attributes=True` | Validates directly from ORM instances (e.g., SQLAlchemy models) | Response models returning database entities |
| `frozen=True` | Makes model instances immutable and hashable | Value objects and configuration snapshots |

---

## 2. Nested Models, Financial Types, and Optional Extras

Pydantic v2 recursively validates arbitrarily nested `BaseModel` hierarchies and lists (`list[OrderLineItem]`), reporting exact error paths like `["body", "items", 1, "unit_price"]`.

- **Monetary Amounts**: Always prefer `Decimal` (with `gt=Decimal("0")`, `max_digits`, `decimal_places`) or integer minor units (`amount_cents: int`) over binary `float` to avoid IEEE-754 rounding drift.
- **Email Validation Note**: Pydantic offers a built-in `EmailStr` type, which requires installing the optional `email-validator` package (`pip install email-validator` or `pip install "fastapi[standard]"`). When running in minimal environments without `email-validator`, use `Field(pattern=...)` or a custom `@field_validator`.
- **Forms & File Uploads Note**: While JSON bodies work out of the box, parsing HTML form fields (`Form(...)`) or multipart file uploads (`UploadFile`) requires installing `python-multipart` (`pip install python-multipart`).

---

## 3. Custom Validators, Aliases, and Computed Fields

### `@field_validator` (Single-Field Logic)

Use `@field_validator("field_name")` to normalize or verify an individual field. Notice that in Pydantic v2, validators are `@classmethod`s and `mode="after"` (default) runs *after* Pydantic's built-in type parsing, while `mode="before"` receives raw input before coercion.

### `@model_validator(mode="after")` (Cross-Field Invariants)

Whenever validity depends on two or more fields (such as `check_out > check_in` or `password == confirm_password`), enforce the invariant in `@model_validator(mode="after")`:

```python
@model_validator(mode="after")
def validate_stay_window(self) -> "BookingRequest":
    if self.check_out <= self.check_in:
        raise ValueError("checkOut must be strictly after checkIn")
    return self
```

### `@computed_field` (Derived Output Fields)

`@computed_field` decorates a `@property` so Pydantic includes the computed value in `model_dump()`, FastAPI JSON responses, and the generated OpenAPI schema (marked `readOnly: true`).

### Aliases for camelCase APIs

JavaScript/TypeScript frontends typically expect `camelCase` (`guestName`, `checkIn`), while Python code follows `snake_case` (`guest_name`, `check_in`). Using `Field(alias="guestName")` together with `ConfigDict(populate_by_name=True)` bridges both conventions cleanly.

---

## 4. Partial Updates (`PATCH`) with `exclude_unset=True`

A classic REST bug occurs when implementing `PATCH`: how do you tell the difference between:
1. The client **omitted** `"website"` (meaning: *do not modify it*), vs.
2. The client **explicitly sent** `"website": null` (meaning: *clear the existing website*)?

Pydantic v2 tracks every field actually present in the input inside `model.model_fields_set`. Calling:

```python
updates = patch.model_dump(exclude_unset=True)
```

returns *only* the keys supplied by the client—preserving explicit `None` values while excluding untouched defaults!

---

## 5. Discriminated Unions (Tagged Polymorphism)

When an endpoint accepts multiple distinct payload shapes (e.g., `CardPayment` vs. `BankPayment` or webhook event types), avoid plain unions (`CardPayment | BankPayment`), which force Pydantic to try each variant sequentially and produce confusing multi-branch error messages.

Instead, attach a `Literal` tag field and `Field(discriminator="method")`:

```python
PaymentPayload = Annotated[CardPayment | BankPayment, Field(discriminator="method")]
```

Benefits:
- **O(1) Tag Dispatch**: Pydantic inspects `"method"` once and validates only the matching schema.
- **Crisp Errors**: Invalid tags return `union_tag_invalid`, and missing fields report errors strictly for the chosen variant.
- **Clean OpenAPI 3.1**: Generates `oneOf` with an explicit `discriminator.mapping` object.

---

## 6. Runnable Examples

### Example 001: Nested Models and Strict `ConfigDict`
- **File**: [examples/001_pydantic_models_and_nested_bodies.py](./examples/001_pydantic_models_and_nested_bodies.py)
- **Purpose**: Validates a composite `CreateOrderRequest` with nested `ShippingAddress`, a list of `OrderLineItem`s using `Decimal`, automatic whitespace stripping, and `extra="forbid"`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples\001_pydantic_models_and_nested_bodies.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/003_Request_Body_and_Pydantic_v2/examples/001_pydantic_models_and_nested_bodies.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 001_pydantic_models_and_nested_bodies:app --app-dir 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples --reload
  ```
- **Expected Output**:
  ```text
  POST /orders (valid) -> 201 {'customer_email': 'ada@example.com', 'ship_to_city': 'Berlin', 'item_count': 2, 'subtotal': '2550.00'}
  POST /orders (extra field) -> 422 extra_forbidden
  POST /orders (empty items) -> 422 too_short
  All Chapter 003 Example 001 checks passed.
  ```
- **Limitations**: Uses regex pattern matching for `customer_email` so it runs without `email-validator`.

### Example 002: Custom Validators, Aliases, and `@computed_field`
- **File**: [examples/002_custom_validators_and_computed_fields.py](./examples/002_custom_validators_and_computed_fields.py)
- **Purpose**: Demonstrates `@field_validator` promo code normalization, `@model_validator(mode="after")` date-range invariants, camelCase JSON aliases, and `@computed_field` total calculation.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples\002_custom_validators_and_computed_fields.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/003_Request_Body_and_Pydantic_v2/examples/002_custom_validators_and_computed_fields.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 002_custom_validators_and_computed_fields:app --app-dir 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples --reload
  ```
- **Expected Output**:
  ```text
  POST /bookings (valid + promo) -> 200 {'guest_name': 'Grace Hopper', 'nights': 4, 'nightly_rate': 200.0, 'discount_percent': 15.0, 'total_price': 680.0}
  POST /bookings (invalid dates) -> 422 date invariant caught
  POST /bookings (invalid promo) -> 422 promo validator caught
  All Chapter 003 Example 002 checks passed.
  ```
- **Limitations**: Uses `float` for simplicity in the booking summary; production billing systems should use `Decimal` or integer cents.

### Example 003: Partial `PATCH` Updates & Discriminated Unions
- **File**: [examples/003_partial_updates_and_discriminated_unions.py](./examples/003_partial_updates_and_discriminated_unions.py)
- **Purpose**: Shows `PATCH` updating only fields present in JSON (`model_dump(exclude_unset=True)`) and a discriminated union (`CardPayment | BankPayment`) dispatched on `method`.
- **Run Command (Windows)**:
  ```bat
  cmd /c py -3.12 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples\003_partial_updates_and_discriminated_unions.py
  ```
- **Run Command (Linux/macOS)**:
  ```bash
  python3.12 094_FastAPI/003_Request_Body_and_Pydantic_v2/examples/003_partial_updates_and_discriminated_unions.py
  ```
- **Optional Live Server**:
  ```bat
  cmd /c py -3.12 -m uvicorn 003_partial_updates_and_discriminated_unions:app --app-dir 094_FastAPI\003_Request_Body_and_Pydantic_v2\examples --reload
  ```
- **Expected Output**:
  ```text
  PATCH /profiles/u-1 -> 200 {'updated_fields': ['bio', 'website'], 'profile': {'display_name': 'Sara', 'bio': 'Staff Systems Architect', 'website': None}}
  POST /payments (card) -> 202 {'status': 'queued', 'channel': 'card_gateway', 'reference': 'card-****4242', 'amount_cents': 2500}
  POST /payments (bank) -> 202 {'status': 'queued', 'channel': 'sepa_gateway', 'reference': 'iban-DE8937***', 'amount_cents': 9900}
  POST /payments (invalid tag) -> 422 union_tag_invalid
  All Chapter 003 Example 003 checks passed.
  ```
- **Limitations**: Mutates an in-memory dictionary for demonstration; real services persist changes inside transactional DB sessions.

---

## 7. Common Mistakes & Pitfalls

1. **Using `exclude_none=True` Instead of `exclude_unset=True` on `PATCH`**: `exclude_none=True` makes it impossible for a client to clear a nullable field by sending `{"website": null}`. Always use `exclude_unset=True`.
2. **Mixing Pydantic v1 and v2 APIs**: Methods like `.dict()`, `.json()`, `class Config:`, and `@validator` are deprecated v1 patterns. Always use `.model_dump()`, `.model_dump_json()`, `model_config = ConfigDict(...)`, and `@field_validator`.
3. **Mutable Default Arguments on Models**: Write `tags: list[str] = Field(default_factory=list)` rather than mutating shared list instances across requests.
4. **Performing Database Queries Inside Pydantic Validators**: Validators are synchronous and run during parsing. Keep validators pure (format, range, cross-field invariants) and perform I/O uniqueness checks in services or dependencies.

---

## 8. Practice Exercises

1. **Add Coupon Expiration Validation**: Extend `BookingRequest` in Example 002 so that `check_in` cannot be in the past relative to `date.today()` (or a fixed reference date for deterministic tests).
2. **Add a Third Payment Variant**: Add `WalletPayment` (`method: Literal["wallet"]`, `wallet_id: str`, `amount_cents: int`) to Example 003's `PaymentPayload` discriminated union and add a `TestClient` test case for it.
3. **Prevent Non-Nullable Fields from Being Cleared on `PATCH`**: Modify `patch_profile` in Example 003 so sending `{"display_name": null}` is rejected with `422` (hint: verify inside a `@model_validator` that if `"display_name"` is in `self.model_fields_set`, its value is not `None`).

---

[← Previous: Chapter 002](../002_Routing_Path_and_Query_Parameters/002_Routing_Path_and_Query_Parameters_English.md) | [Next: Chapter 004 — Responses, Status Codes, and Headers →](../004_Responses_Status_Codes_and_Headers/004_Responses_Status_Codes_and_Headers_English.md)
