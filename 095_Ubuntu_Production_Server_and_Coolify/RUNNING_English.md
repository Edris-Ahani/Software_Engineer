# Step-by-Step Execution, SSH Key Setup, and Operations Guide (`095_Ubuntu_Production_Server_and_Coolify`)

[Persian](RUNNING_Persian.md) · [Topic Overview](README_English.md) · [Validation Report](VALIDATION_English.md)

Follow this guide **in exact order from Step 1 to Step 9** whenever provisioning a fresh Ubuntu 22.04 / 24.04 LTS production server with Coolify, key-only SSH login, and zero-disconnect SSH port migration.

---

## Step 1: Generate an SSH Key Pair on Your Local Computer (Required for Key-Only Login)

Skip this step only if you already have an `ed25519` SSH key pair you want to reuse.

Run on your **local machine** (Windows PowerShell/CMD, Linux, or macOS):

```bash
ssh-keygen -t ed25519 -C "prod-coolify-admin"
```

This creates two files:
- **Private key (keep strictly secret, never upload):** `~/.ssh/id_ed25519` (Windows: `C:\Users\<USER>\.ssh\id_ed25519`)
- **Public key (safe to place on the server):** `~/.ssh/id_ed25519.pub`

Display and copy your **public key** (one line starting with `ssh-ed25519 ...`):

```bash
# Linux / macOS / Git Bash
cat ~/.ssh/id_ed25519.pub
```

```bat
REM Windows Command Prompt (CMD)
type %USERPROFILE%\.ssh\id_ed25519.pub
```

---

## Step 2: Check Target Server Prerequisites

- **OS:** Fresh **Ubuntu 22.04 LTS** or **Ubuntu 24.04 LTS** (`x86_64` or `aarch64`).
- **Minimum Resources (per official Coolify docs):** 2 CPU cores, 2 GB RAM, >=10 GB free disk (30+ GB recommended for production).
- **Initial Access:** Root or sudo SSH access (`ssh root@<SERVER_IP>`).

---

## Step 3: Transfer This Folder to Your Server (No Copy-Paste)

### Option A: Upload directly with `scp` from your local computer

```bash
scp -r 095_Ubuntu_Production_Server_and_Coolify root@<SERVER_IP>:/root/server-setup
ssh root@<SERVER_IP>
cd /root/server-setup
```

### Option B: Clone directly on the server with `git`

```bash
git clone <YOUR_REPO_URL> /root/handbook
cd /root/handbook/095_Ubuntu_Production_Server_and_Coolify
```

*(All `.sh` and `.env.example` files use Unix LF line endings, so they run immediately on Ubuntu without `dos2unix`.)*

---

## Step 4: Configure `config/server.env` (Including SSH Key & Custom SSH Port)

Create your local config from the template:

```bash
cp config/server.env.example config/server.env
nano config/server.env
```

Key settings to verify:

| Variable | Default | Purpose |
| :--- | :---: | :--- |
| `ADMIN_USER` | `deploy` | Non-root sudo user to create (also added to the `docker` group) |
| `ADMIN_SSH_PUBLIC_KEY` | `""` | Paste the `ssh-ed25519 ...` line from Step 1 here (installed for **both** `deploy` and `root`). If you already added your key in your VPS provider panel, you may leave this empty — Step `005` automatically copies `/root/.ssh/authorized_keys` to `deploy`! |
| `CURRENT_SSH_PORT` | `22` | Current SSH port before running setup |
| `NEW_SSH_PORT` | `2222` | Target SSH port applied **after** Coolify installation without disconnecting your active session |
| `SSH_CLOSE_OLD_PORT_IN_UFW` | `false` | `false` keeps old UFW port rule until you verify new SSH login + Coolify localhost sync; `true` deletes old UFW rule right away (active session stays alive) |
| `SWAP_SIZE_GB` | `2` | Swap file size in GB (`0` to skip) |
| `TIMEZONE` | `UTC` | Server timezone (e.g., `UTC`, `Asia/Tehran`, `Europe/Berlin`) |
| `INSTALL_COOLIFY` | `true` | Set `false` for hardened Ubuntu + Docker without Coolify |

### How Password Login Disabling & Lockout Protection Work

- Step `005` writes `/etc/ssh/sshd_config.d/00-production-hardening.conf` (named `00-` so OpenSSH's **first-match-wins** rule overrides cloud-init files like `50-cloud-init.conf` that often re-enable password auth!).
- It sets `PubkeyAuthentication yes`, `PermitRootLogin prohibit-password` (required by Coolify's internal `localhost` SSH connection), `PasswordAuthentication no`, and `KbdInteractiveAuthentication no`, then verifies the effective setting via `sshd -T`.
- **Anti-Lockout Guard:** If NO valid SSH public key exists in `ADMIN_SSH_PUBLIC_KEY`, `/root/.ssh/authorized_keys`, or `/home/$ADMIN_USER/.ssh/authorized_keys`, Step `005` **refuses to disable password login** and reports `WARN` so you cannot lock yourself out. Once you add your key, simply run:
  ```bash
  sudo bash bootstrap.sh --only 005
  ```

---

## Step 5: Preview Safely (`--dry-run`) and Execute Automatically

### 5.1 Dry-run preview (makes zero changes)

```bash
bash bootstrap.sh --dry-run
```

### 5.2 Full automated execution (one command)

```bash
sudo bash bootstrap.sh
```

Or override `NEW_SSH_PORT` directly from the command line (CLI always overrides `config/server.env`):

```bash
sudo NEW_SSH_PORT=2244 bash bootstrap.sh
# Equivalent flag syntax:
sudo bash bootstrap.sh --ssh-port 2244
```

### Useful Orchestrator Flags

```bash
# Run only specific steps (e.g., SSH hardening or SSH port migration)
sudo bash bootstrap.sh --only 005
sudo NEW_SSH_PORT=2244 bash bootstrap.sh --only 010

# Skip specific steps (e.g., Swap and Coolify)
sudo bash bootstrap.sh --skip 003,009

# Stop immediately on first error instead of running remaining steps and reporting all
sudo bash bootstrap.sh --stop-on-error
```

---

## Step 6: Read the Final Terminal Execution Report

When `bootstrap.sh` finishes, it prints a full color-coded summary table:

- **`PASS` (Green):** Module succeeded and passed verification.
- **`WARN` (Yellow):** Module succeeded with a required operator check (for example: reminding you to update Coolify's `localhost` SSH port after Step `010`, or alerting that no SSH key was present).
- **`SKIP` (Gray):** Intentionally skipped (config, `--skip`, or already installed).
- **`FAIL` (Red):** Module failed; exact cause is listed under `[ACTION REQUIRED — FAILED MODULES]` and full output is preserved in `/var/log/ubuntu-coolify-setup-<timestamp>.log`.

---

## Step 7: Verify Key-Only Login & Reject Password Login (BEFORE Closing Current Terminal!)

**Keep your current SSH terminal open!** Open a **second terminal** on your local computer and run both checks:

### 7.1 Verify SSH key login works on the new port

```bash
ssh -i ~/.ssh/id_ed25519 -p 2222 deploy@<SERVER_IP>
```

### 7.2 Verify password login is strictly rejected

```bash
ssh -o PubkeyAuthentication=no -p 2222 deploy@<SERVER_IP>
```

Expected output: `Permission denied (publickey).`

### 7.3 Optional: Add a local SSH shortcut (`~/.ssh/config`)

Add this block to `~/.ssh/config` on your local machine so you can connect anytime with `ssh coolify-prod`:

```text
Host coolify-prod
    HostName <SERVER_IP>
    Port 2222
    User deploy
    IdentityFile ~/.ssh/id_ed25519
```

---

## Step 8: Complete Coolify Initial Setup & Sync `localhost` SSH Port (CRITICAL)

1. Open `http://<SERVER_IP>:8000` in your browser and create your Coolify admin account.
2. In Coolify Dashboard, go to **Servers** -> **localhost** -> **General**.
3. Change **SSH Port** from `22` to `2222` (your `NEW_SSH_PORT`).
4. Click **Save**, then click **Validate Server** to confirm Coolify communicates with `localhost` over the new port.

---

## Step 9: Connecting a Custom Domain via CDN (Cloudflare / ArvanCloud) & Post-Domain Lockdown

To run Coolify cleanly behind HTTPS (`443`) and a CDN without hitting redirect loops or broken live logs, follow this exact order:

1. **Create DNS Record in DNS-Only Mode First:**
   - Point an `A` record (e.g., `coolify.yourdomain.com -> <SERVER_IP>`) with the CDN proxy **OFF (DNS-Only / gray cloud)** initially so Coolify's reverse proxy (Traefik) can complete the Let's Encrypt HTTP-01 challenge cleanly on ports `80/443`.
   - *(Optional for deployed apps: also create a wildcard `A` record such as `*.yourdomain.com -> <SERVER_IP>` so apps deployed in Coolify automatically get subdomains and HTTPS.)*
2. **Set the Domain in Coolify:**
   - In Coolify, go to **Settings -> Instance's Domain** and set `https://coolify.yourdomain.com`.
   - Verify the dashboard loads cleanly over HTTPS (port `443`) with a valid certificate.
3. **Enable CDN Proxy & Configure SSL + WebSockets Properly:**
   - Turn the CDN proxy **ON** for `coolify.yourdomain.com`.
   - Set CDN **SSL/TLS encryption mode** to **`Full (Strict)`** (NEVER `Flexible`, which causes `ERR_TOO_MANY_REDIRECTS`).
   - Verify **WebSockets** are enabled in the CDN network settings so Coolify's live build/deploy logs and Web Terminal work smoothly over port `443`.
4. **Important Rule for SSH Access Behind a CDN:**
   - CDNs only proxy HTTP/HTTPS web traffic (`80`/`443`), **not SSH**. Always connect to SSH on `<NEW_SSH_PORT>` using either `<SERVER_IP>` directly or a separate **DNS-Only (unproxied)** subdomain such as `ssh.yourdomain.com`.
5. **Run Final Firewall Lockdown (ONLY after HTTPS works):**
   ```bash
   sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh
   ```
   This closes direct-IP ports `8000`, `6001`, `6002` and removes old SSH port `22/tcp` from UFW, leaving only `<NEW_SSH_PORT>`, `80`, and `443` publicly exposed.

---

## Changing the SSH Port Again Later (Standalone)

```bash
sudo CURRENT_SSH_PORT=2222 NEW_SSH_PORT=2525 bash scripts/010_change_ssh_port.sh
```

---

## Local Pre-Flight Validation Tests (Windows / Linux / macOS)

Verify syntax (`bash -n`), Unix LF line endings, safety guards, and `--dry-run` orchestration locally before uploading:

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
```
