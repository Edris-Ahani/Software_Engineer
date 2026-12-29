# Execution, Operations, and Troubleshooting Guide (`095_Ubuntu_Production_Server_and_Coolify`)

[Persian](RUNNING_Persian.md) · [Topic Overview](README_English.md) · [Validation Report](VALIDATION_English.md)

This guide explains how to deploy the scripts onto a fresh Ubuntu 22.04 / 24.04 LTS server with zero copy-paste, customize configuration variables, change the SSH port safely without disconnecting, read the final terminal report, and lock down Coolify after connecting your HTTPS domain.

---

## 1. Prerequisites on the Target Ubuntu Server

- **Operating System:** Fresh Ubuntu **22.04 LTS** or **24.04 LTS** (64-bit `x86_64` or `aarch64`).
- **Minimum Hardware (per official Coolify docs):** 2 CPU cores, 2 GB RAM, and at least 10 GB free disk space (30+ GB recommended for production container images and databases).
- **Access:** Root or sudo SSH access (`ssh root@<SERVER_IP>`). Having your SSH public key already added to `/root/.ssh/authorized_keys` (or setting `ADMIN_SSH_PUBLIC_KEY` in `config/server.env`) is strongly recommended.

---

## 2. Transferring the Folder to Your Server (No Copy-Paste)

### Option A: Copy Directly from Windows/macOS/Linux with `scp`

```bash
scp -r 095_Ubuntu_Production_Server_and_Coolify root@<SERVER_IP>:/root/server-setup
ssh root@<SERVER_IP>
cd /root/server-setup
```

### Option B: Clone Directly on the Server with `git`

```bash
git clone <YOUR_REPO_URL> /root/handbook
cd /root/handbook/095_Ubuntu_Production_Server_and_Coolify
```

*(Note: All `.sh` scripts in this directory are stored with Unix LF line endings so they run immediately on Ubuntu without needing `dos2unix`.)*

---

## 3. Configuring `config/server.env`

Create your local config file from the template:

```bash
cp config/server.env.example config/server.env
nano config/server.env
```

Key variables to review:

| Variable | Default | Purpose |
| :--- | :---: | :--- |
| `ADMIN_USER` | `deploy` | Non-root sudo user to create (also added to `docker` group) |
| `ADMIN_SSH_PUBLIC_KEY` | `""` | Public SSH key installed for both `ADMIN_USER` and `root` (leave empty if VPS already added it) |
| `CURRENT_SSH_PORT` | `22` | SSH port currently active before running the setup |
| `NEW_SSH_PORT` | `2222` | Target SSH port applied **after** Coolify installation without dropping your connection |
| `SSH_CLOSE_OLD_PORT_IN_UFW` | `false` | `false` keeps old UFW port rule until you verify new SSH login + Coolify localhost sync; `true` deletes old UFW rule right away |
| `SWAP_SIZE_GB` | `2` | Swap file size in GB (`0` to skip) |
| `TIMEZONE` | `UTC` | Server timezone (e.g., `UTC`, `Asia/Tehran`, `Europe/Berlin`) |
| `INSTALL_COOLIFY` | `true` | Set `false` if you only want hardened Ubuntu + Docker without Coolify |

> **CLI Override Rule:** Any variable passed directly on the command line **overrides** `config/server.env`. For example:
> ```bash
> sudo NEW_SSH_PORT=2422 bash bootstrap.sh
> # Or using the flag:
> sudo bash bootstrap.sh --ssh-port 2422
> ```

---

## 4. Dry-Run Preview & Full Automated Execution

### Step 1: Preview safely (`--dry-run`)

```bash
bash bootstrap.sh --dry-run
```

### Step 2: Run the complete automated pipeline

```bash
sudo bash bootstrap.sh
```

### Useful Orchestrator Options

```bash
# Run only specific steps (e.g., preflight and SSH port migration)
sudo NEW_SSH_PORT=2422 bash bootstrap.sh --only 010

# Skip Swap creation and Coolify installation
sudo bash bootstrap.sh --skip 003,009

# Stop immediately on the first failed step instead of continuing and reporting all
sudo bash bootstrap.sh --stop-on-error
```

---

## 5. Understanding the Final Terminal Report

At the end of `bootstrap.sh`, a full status table is printed in your terminal:

- **`PASS` (Green):** Module completed and passed all checks.
- **`WARN` (Yellow):** Module succeeded with an important operator action required (for example: no SSH key found so password login was preserved, or reminder to update Coolify's localhost SSH port after Step `010`).
- **`SKIP` (Gray):** Intentionally skipped (via config, `--skip`, or idempotent check because the component is already installed).
- **`FAIL` (Red):** Module failed; exact error summary is shown in the `[ACTION REQUIRED — FAILED MODULES]` section and full command output is saved in `/var/log/ubuntu-coolify-setup-<timestamp>.log`.

---

## 6. Post-Install Verification & Coolify SSH Port Sync (CRITICAL)

Whenever `NEW_SSH_PORT` differs from `CURRENT_SSH_PORT`:

1. **Keep your current terminal open** (it stays connected even after Step `010` finishes!).
2. Open a **second terminal** on your local machine and verify login on the new port:
   ```bash
   ssh -p 2222 deploy@<SERVER_IP>
   ```
3. Open the Coolify dashboard in your browser: `http://<SERVER_IP>:8000` and create your admin account.
4. Sync Coolify's internal `localhost` SSH port:
   - Go to **Servers** -> **localhost** -> **General**.
   - Change **SSH Port** from `22` to `2222` (your `NEW_SSH_PORT`).
   - Click **Save** and then **Validate Server**.
5. Once you bind a custom HTTPS domain (e.g., `https://coolify.yourdomain.com`) in Coolify's Settings and confirm it works over port `443`, run the final firewall lockdown:
   ```bash
   sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh
   ```
   This closes direct-IP ports `8000`, `6001`, `6002` and removes old SSH port `22/tcp` from UFW, leaving only `<NEW_SSH_PORT>`, `80`, and `443` publicly exposed.

---

## 7. Changing the SSH Port Again Later (Standalone)

You can migrate the SSH port at any future time with one command:

```bash
sudo CURRENT_SSH_PORT=2222 NEW_SSH_PORT=2525 bash scripts/010_change_ssh_port.sh
```

---

## 8. Local Validation Tests (Run on Windows/Linux/macOS)

To verify script syntax, LF line endings, safety guards, and `--dry-run` behavior before uploading to a server:

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
```
