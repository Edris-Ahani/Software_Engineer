# Installation and Execution Guide (`096_Rust_Axum`)

[Persian](RUNNING_Persian.md) · [Handbook Index](README_English.md) · [Validation Report](VALIDATION_English.md)

This guide explains how to install the Rust toolchain on Windows, Linux, and macOS, run every Axum 0.8 example binary (both in self-test mode and live `--serve` mode), and test the Capstone Project.

---

## 1. Official Rust & Axum Documentation Sources

- **Rustup Official Installer:** [https://rustup.rs/](https://rustup.rs/)
- **Axum 0.8 API Documentation:** [https://docs.rs/axum/latest/axum/](https://docs.rs/axum/latest/axum/)
- **Tokio Async Runtime Guide:** [https://tokio.rs/tokio/tutorial](https://tokio.rs/tokio/tutorial)
- **Tower-HTTP Middleware Docs:** [https://docs.rs/tower-http/latest/tower_http/](https://docs.rs/tower-http/latest/tower_http/)
- **SQLx (PostgreSQL):** [https://docs.rs/sqlx/latest/sqlx/](https://docs.rs/sqlx/latest/sqlx/)
- **SeaORM (PostgreSQL):** [https://www.sea-ql.org/SeaORM/](https://www.sea-ql.org/SeaORM/)

---

## 2. Installing Rust (`rustup` + `cargo`)

### Windows

1. Install Microsoft C++ Build Tools (Desktop development with C++ workload).
2. Download and run `rustup-init.exe` from [https://rustup.rs/](https://rustup.rs/), or install via `winget`:
   ```bat
   cmd /c winget install Rustlang.Rustup
   cmd /c rustc --version
   cmd /c cargo --version
   ```

### Linux / macOS

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version
cargo --version
```

*(Axum 0.8 + Rust Edition 2024 requires `rustc 1.85+`. Update anytime with `rustup update stable`.)*

---

## 3. Running Individual Axum 0.8 Examples

All 14 examples share a single Cargo workspace (`096_Rust_Axum/Cargo.toml`) so crates compile once.

### Non-Blocking Self-Test Mode (Default)

Run from `096_Rust_Axum/`:

```bat
cmd /c cargo run --package axum-handbook-examples --bin 001_hello_axum
cmd /c cargo run --package axum-handbook-examples --bin 003_extractors_and_custom
cmd /c cargo run --package axum-handbook-examples --bin 006_error_handling_and_validation
cmd /c cargo run --package axum-handbook-examples --bin 009_auth_extractor_jwt_and_rbac
cmd /c cargo run --package axum-handbook-examples --bin 010_sse_and_streaming
```

### Live HTTP Server Mode (`--serve`)

To experiment interactively with `curl` or Postman on `http://127.0.0.1:3000` (press `Ctrl+C` to stop gracefully):

```bash
cargo run --package axum-handbook-examples --bin 001_hello_axum -- --serve
```

---

## 4. Running the Full Workspace Test Suite & Capstone API

Run from `096_Rust_Axum/`:

### Windows (`cmd /c`)

```bat
cmd /c cargo test --workspace
cmd /c cargo test --package task-api -- --nocapture
```

### Linux / macOS

```bash
cargo test --workspace
cargo test --package task-api -- --nocapture
```

To launch the Capstone Task Management API live on `http://127.0.0.1:3000`:

```bash
APP_PORT=3000 APP_SECRET=change-me-in-production cargo run --package task-api
```
