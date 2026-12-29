<div dir="rtl">

# راهنمای نصب و اجرا (`096_Rust_Axum`)

[نسخه انگلیسی](RUNNING_English.md) · [فهرست هندبوک](README_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این راهنما نحوه نصب Toolchain رسمی Rust روی ویندوز، لینوکس و مک، اجرای تمام ۱۴ مثال اجرایی Axum 0.8 (در حالت خودآزما و حالت سرور زنده `--serve`) و تست کردن پروژه جامع را توضیح می‌دهد.

---

## ۱. منابع رسمی مستندات Rust و Axum

- **نصب‌کننده رسمی Rustup:** [https://rustup.rs/](https://rustup.rs/)
- **مستندات رسمی Axum 0.8:** [https://docs.rs/axum/latest/axum/](https://docs.rs/axum/latest/axum/)
- **آموزش رسمی Tokio:** [https://tokio.rs/tokio/tutorial](https://tokio.rs/tokio/tutorial)
- **مستندات Tower-HTTP:** [https://docs.rs/tower-http/latest/tower_http/](https://docs.rs/tower-http/latest/tower_http/)
- **مستندات SQLx (برای PostgreSQL):** [https://docs.rs/sqlx/latest/sqlx/](https://docs.rs/sqlx/latest/sqlx/)
- **مستندات SeaORM (برای PostgreSQL):** [https://www.sea-ql.org/SeaORM/](https://www.sea-ql.org/SeaORM/)

---

## ۲. نصب Rust (`rustup` و `cargo`)

### ویندوز (Windows)

۱. ابزار Microsoft C++ Build Tools (بخش Desktop development with C++) را نصب کنید.
۲. فایل `rustup-init.exe` را از [https://rustup.rs/](https://rustup.rs/) دانلود و اجرا کنید یا با `winget` نصب کنید:
   ```bat
   cmd /c winget install Rustlang.Rustup
   cmd /c rustc --version
   cmd /c cargo --version
   ```

### لینوکس و مک (Linux / macOS)

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

*(Axum 0.8 همراه با Rust Edition 2024 نیازمند `rustc 1.85+` است. برای به‌روزرسانی از `rustup update stable` استفاده کنید.)*

---

## ۳. اجرای مثال‌های Axum 0.8

تمام ۱۴ مثال در یک Cargo Workspace واحد (`096_Rust_Axum/Cargo.toml`) قرار دارند تا وابستگی‌ها فقط یک‌بار کامپایل شوند.

### حالت خودآزمای غیرمسدودکننده (پیش‌فرض)

از داخل پوشه `096_Rust_Axum/` اجرا کنید:

```bat
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum
cmd /c cargo run --package axum-handbook-examples --bin 003_extractors_and_custom
cmd /c cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation
cmd /c cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac
cmd /c cargo run --package axum-handbook-examples --bin 010_sse_and_streaming
```

### حالت سرور HTTP زنده (`--serve`)

برای ارسال درخواست مستقیم با `curl` یا Postman روی `http://127.0.0.1:3000` (توقف امن با `Ctrl+C`):

```bash
cargo run --package axum-handbook-examples --bin 001_hello_axum -- --serve
```

---

## ۴. اجرای کل تست‌های Workspace و پروژه جامع

از داخل پوشه `096_Rust_Axum/` اجرا کنید:

### ویندوز (`cmd /c`)

```bat
cmd /c cargo test --workspace
cmd /c cargo test --package task-api -- --nocapture
```

### لینوکس و مک (Linux / macOS)

```bash
cargo test --workspace
cargo test --package task-api -- --nocapture
```

برای اجرای زنده پروژه جامع مدیریت تسک روی `http://127.0.0.1:3000`:

```bash
APP_PORT=3000 APP_SECRET=change-me-in-production cargo run --package task-api
```

</div>
