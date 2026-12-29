# Validation and Verification Report (`095_Ubuntu_Production_Server_and_Coolify`)

[Persian](VALIDATION_Persian.md) · [Topic Overview](README_English.md) · [Execution Guide](RUNNING_English.md)

This report records the exact verification commands executed on this machine and clearly separates what was verified locally from live Ubuntu server actions that were not executed from this Windows host.

---

## 1. Environment Verified

- **Host OS:** Windows (`cmd /c` execution)
- **Python Runtime:** `Python 3.12.4` (`py -3.12`)
- **Bash Interpreter Used for Syntax & Dry-Run Checks:** Git for Windows Bash (`C:\Program Files\Git\usr\bin\bash.exe`)

---

## 2. Commands Executed and Verified

All commands below were executed from `095_Ubuntu_Production_Server_and_Coolify/`:

| Check | Exact Command Executed | Result |
| :--- | :--- | :--- |
| Full Automated Test Suite (`bash -n` on all 14 `.sh` files, Unix LF line endings, English-only code, safety guards, `bootstrap.sh --dry-run --ssh-port 2244`, reserved port `8000` rejection, `012_lockdown_after_domain.sh --dry-run`) | `cmd /c py -3.12 -m unittest discover -s tests -v` | **PASS** — `Ran 4 tests in 14.077s — OK` |
| Bilingual Documentation & Hygiene Audit | Automated audit of all 7 Markdown files, 14 Bash scripts, 1 env template, and 1 Python test file | **PASS** — `0` missing bilingual pairs, `0` missing `<div dir="rtl">` wrappers on Persian files, `0` Persian characters in scripts/config/code blocks, `0` broken relative links, `0` CRLF line endings in `.sh`/`.env.example` |

---

## 3. Checks Not Executed Locally

The following live server operations require a real Ubuntu 22.04 / 24.04 LTS root host and were **not executed** on this Windows development machine:

- **Live `sudo bash bootstrap.sh` execution on Ubuntu 22.04 / 24.04 LTS:** Actual `apt-get upgrade`, `swapfile` allocation, `sysctl --system`, `sshd` / `ssh.socket` port cutover, `ufw --force enable`, `fail2ban` activation, Docker Engine installation, and Coolify container provisioning (`https://cdn.coollabs.io/coolify/install.sh`) were validated statically (`bash -n`), structurally (safety guards & rollback paths), and via `--dry-run` orchestration.
- **Live Coolify Dashboard `localhost` SSH port update & `012_lockdown_after_domain.sh`:** Must be executed on your live Ubuntu server after configuring your custom HTTPS domain in Coolify.
