# Ubuntu Production Server Hardening & Coolify Automation

[Persian](README_Persian.md) · [Language Selector](README.md) · [Execution & Operations Guide](RUNNING_English.md) · [Validation Report](VALIDATION_English.md)

This self-contained topic provides a **production-ready, modular, lightweight, and fully automated toolkit** to harden an **Ubuntu 22.04 / 24.04 LTS** server, install **Docker Engine** and **Coolify**, migrate the **SSH port after installation without dropping your active connection**, and print a **complete color-coded terminal execution report** showing every module's outcome (`PASS`, `WARN`, `SKIP`, or `FAIL`).

---

## Architecture & Design Goals

- **Zero Copy-Paste Execution:** Upload/clone this directory once, set your variables in `config/server.env` (or pass `--ssh-port`), and run a single command: `sudo bash bootstrap.sh`.
- **Modular & Idempotent:** Each responsibility lives in its own numbered script (`scripts/001_*.sh` through `scripts/012_*.sh`) so you can run the full pipeline or execute/re-run any individual step (`--only`, `--skip`, `--dry-run`).
- **Lightweight Security Only (~30–50 MB RAM total):** Uses native Linux/Ubuntu security layers (`unattended-upgrades`, `sysctl`, key-only OpenSSH, `UFW`, `Fail2Ban` with `systemd` backend, Docker log rotation, and `journald` limits). Intentionally avoids resource-heavy daemons such as ClamAV, Wazuh, Suricata, or custom SELinux/AppArmor profiles that bloat memory or break containers.
- **100% Coolify-Compatible SSH Hardening:** Coolify manages `localhost` over SSH as `root` with a key. Setting `PermitRootLogin no` breaks Coolify. These scripts enforce `PermitRootLogin prohibit-password` + `PubkeyAuthentication yes` and apply a **lockout guard** that only disables password login once a verified SSH public key is present.
- **Zero-Disconnect Post-Install SSH Port Migration (`010_change_ssh_port.sh`):**
  - Driven by the `NEW_SSH_PORT` variable (in `config/server.env` or CLI `--ssh-port 2244` / `NEW_SSH_PORT=2244`).
  - Handles **both Ubuntu 22.04 (`ssh.service`) and Ubuntu 24.04 (`ssh.socket` systemd socket activation with mandatory blank `ListenStream=`)**.
  - Uses a **two-phase cutover** (Phase A binds both old + new ports and probes the live `SSH-2.0-` banner on `NEW_SSH_PORT`; Phase B cuts over exclusively to `NEW_SSH_PORT` and re-verifies the banner) with **automatic rollback** on any error.
  - Reloading `sshd` / `ssh.socket` **never kills your already-established SSH TCP session**.

---

## Directory Structure & Ordered Modules

| File / Module | Purpose | Runs in `bootstrap.sh`? |
| :--- | :--- | :---: |
| [config/server.env.example](config/server.env.example) | Single declarative configuration template (SSH ports, admin user, Swap, timezone, Fail2Ban, Docker logs, Coolify) | Loaded automatically |
| [lib/common.sh](lib/common.sh) | Shared logging, `DRY_RUN`, backups, config loader, Ubuntu 22.04/24.04 SSH reload, banner probe, and terminal report renderer | Sourced by all scripts |
| [bootstrap.sh](bootstrap.sh) | Master orchestrator running steps `001`–`011` with `--dry-run`, `--only`, `--skip`, `--ssh-port`, and final terminal summary table | Entry point |
| [scripts/001_preflight_check.sh](scripts/001_preflight_check.sh) | Validates root privileges, Ubuntu LTS version, CPU/RAM/disk capacity, port conflicts, and outbound HTTPS connectivity | Step 001 |
| [scripts/002_system_base.sh](scripts/002_system_base.sh) | System upgrades, lightweight ops tools (`curl`, `git`, `jq`, `htop`, `ncdu`, `tmux`, `ufw`, `fail2ban`), NTP sync, timezone, and security-only `unattended-upgrades` (no auto-reboot) | Step 002 |
| [scripts/003_swap_and_journald.sh](scripts/003_swap_and_journald.sh) | Idempotent Swap safety net (`vm.swappiness=10`) + `systemd-journald` disk cap (`200M`) | Step 003 |
| [scripts/004_kernel_sysctl.sh](scripts/004_kernel_sysctl.sh) | Zero-RAM kernel/network hardening (SYN cookies, `rp_filter=2`, disable redirects/source-routing, TCP BBR, `inotify` & `nofile` limits; preserves `ip_forward=1` for Docker) | Step 004 |
| [scripts/005_user_and_ssh_hardening.sh](scripts/005_user_and_ssh_hardening.sh) | Creates sudo admin user, installs SSH key, enforces Coolify-safe `PermitRootLogin prohibit-password`, lockout-guarded `PasswordAuthentication no`, `sshd -t` check | Step 005 |
| [scripts/006_firewall_ufw.sh](scripts/006_firewall_ufw.sh) | Default deny incoming; opens `CURRENT_SSH_PORT`, `NEW_SSH_PORT`, `80`, `443`, and initial Coolify ports (`8000`, `6001`, `6002`) | Step 006 |
| [scripts/007_fail2ban_setup.sh](scripts/007_fail2ban_setup.sh) | Lightweight `fail2ban` SSH jail using `backend = systemd` + `banaction = ufw` | Step 007 |
| [scripts/008_docker_setup.sh](scripts/008_docker_setup.sh) | Official Docker Engine (`docker-ce`) + `/etc/docker/daemon.json` log rotation (`10m` x `3`) and `live-restore: true` | Step 008 |
| [scripts/009_install_coolify.sh](scripts/009_install_coolify.sh) | Idempotent installation via official Coolify script (`cdn.coollabs.io/coolify/install.sh`) + container/port `8000` health check | Step 009 |
| [scripts/010_change_ssh_port.sh](scripts/010_change_ssh_port.sh) | Post-install zero-disconnect SSH port migration (`NEW_SSH_PORT`) with dual-port `SSH-2.0-` banner verification, Ubuntu 24.04 `ssh.socket` override, Fail2Ban sync, and automatic rollback | Step 010 |
| [scripts/011_post_install_audit.sh](scripts/011_post_install_audit.sh) | Read-only production health & security audit of SSH, UFW, Fail2Ban, Docker, Swap, disk, and Coolify | Step 011 |
| [scripts/012_lockdown_after_domain.sh](scripts/012_lockdown_after_domain.sh) | Manual post-domain lockdown: closes `8000`, `6001`, `6002` (and optionally old SSH port `22`) once Coolify runs on HTTPS (`443`) | Manual post-domain |

---

## Quick Start (Single Command)

```bash
# 1. Copy the config template and customize NEW_SSH_PORT / ADMIN_SSH_PUBLIC_KEY
cp config/server.env.example config/server.env
nano config/server.env

# 2. Preview everything safely without making changes
bash bootstrap.sh --dry-run

# 3. Execute the full automated setup (or override SSH port directly via CLI)
sudo bash bootstrap.sh
# Or override NEW_SSH_PORT directly:
sudo NEW_SSH_PORT=2244 bash bootstrap.sh
```

> **CRITICAL POST-INSTALL STEP WHEN CHANGING SSH PORT:**
> 1. Keep your existing terminal open and verify login in a **new** terminal: `ssh -p <NEW_SSH_PORT> <user>@<server-ip>`.
> 2. Open Coolify (`http://<server-ip>:8000`) -> **Servers** -> **localhost** -> **General** -> set **SSH Port** to `<NEW_SSH_PORT>` -> **Save** -> **Validate Server**.
> 3. After attaching your HTTPS domain to Coolify, run `sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh`.

---

## Official Documentation References

- **Coolify Official Docs & Installation:** [https://coolify.io/docs/installation](https://coolify.io/docs/installation)
- **Coolify Firewall & Server SSH Configuration:** [https://coolify.io/docs/knowledge-base/server/openssh](https://coolify.io/docs/knowledge-base/server/openssh)
- **Docker Engine on Ubuntu:** [https://docs.docker.com/engine/install/ubuntu/](https://docs.docker.com/engine/install/ubuntu/)
- **Ubuntu Server Security & UFW:** [https://ubuntu.com/server/docs/security-firewall](https://ubuntu.com/server/docs/security-firewall)

See [RUNNING_English.md](RUNNING_English.md) for detailed operational procedures, rollback instructions, and troubleshooting, and [VALIDATION_English.md](VALIDATION_English.md) for the verified test log.
