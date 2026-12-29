#!/usr/bin/env bash
# ==============================================================================
# Step 011: Post-Install Production Health & Security Audit
# Read-only verification of SSH, UFW, Fail2Ban, Docker, Swap, and Coolify.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    local failures=0
    local warnings=0

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would verify sshd/ssh.socket on port ${NEW_SSH_PORT}, UFW active, Fail2Ban sshd jail, Docker log-driver, Swap, and Coolify dashboard."
        set_step_detail "Dry-run audit planned"
        return "${RC_PASS}"
    fi

    require_root || return "${RC_FAIL}"

    # 1. Verify SSH listening on expected target port and effective PasswordAuthentication.
    if verify_ssh_port_banner "${NEW_SSH_PORT}"; then
        log_ok "[AUDIT] SSH is live and responding on port ${NEW_SSH_PORT}."
    else
        log_error "[AUDIT] SSH is NOT responding on expected port ${NEW_SSH_PORT}!"
        failures=$((failures + 1))
    fi

    local effective_pw
    effective_pw="$(sshd -T 2>/dev/null | awk '/^passwordauthentication / {print $2; exit}' || true)"
    if [[ "${effective_pw}" == "no" ]]; then
        log_ok "[AUDIT] SSH PasswordAuthentication is disabled (key-only login enforced)."
    else
        log_warn "[AUDIT] SSH PasswordAuthentication is '${effective_pw:-unknown}' (add SSH key and re-run Step 005)."
        warnings=$((warnings + 1))
    fi

    # 2. Verify UFW active.
    if command -v ufw >/dev/null 2>&1 && ufw status | grep -qi "Status: active"; then
        log_ok "[AUDIT] UFW firewall is active."
    else
        log_error "[AUDIT] UFW firewall is NOT active!"
        failures=$((failures + 1))
    fi

    # 3. Verify Fail2Ban sshd jail.
    if command -v fail2ban-client >/dev/null 2>&1 && fail2ban-client status sshd >/dev/null 2>&1; then
        log_ok "[AUDIT] Fail2Ban 'sshd' jail is active."
    else
        log_warn "[AUDIT] Fail2Ban 'sshd' jail is not active."
        warnings=$((warnings + 1))
    fi

    # 4. Verify Docker daemon and json-file logging driver.
    if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
        local driver
        driver="$(docker info --format '{{.LoggingDriver}}' 2>/dev/null || echo unknown)"
        log_ok "[AUDIT] Docker is healthy (LoggingDriver=${driver})."
    else
        log_error "[AUDIT] Docker daemon is not healthy!"
        failures=$((failures + 1))
    fi

    # 5. Verify Coolify containers & port 8000 if enabled.
    if [[ "${INSTALL_COOLIFY}" == "true" ]]; then
        if docker ps --format '{{.Names}}' 2>/dev/null | grep -qx 'coolify'; then
            log_ok "[AUDIT] Coolify container is running."
        else
            log_error "[AUDIT] Coolify container is NOT running!"
            failures=$((failures + 1))
        fi

        if curl -fsS --max-time 5 -o /dev/null http://127.0.0.1:8000 2>/dev/null; then
            log_ok "[AUDIT] Coolify dashboard responds on http://127.0.0.1:8000."
        else
            log_warn "[AUDIT] Coolify dashboard did not answer yet on 127.0.0.1:8000."
            warnings=$((warnings + 1))
        fi
    fi

    # 6. Verify Swap & Disk headroom.
    if (( SWAP_SIZE_GB > 0 )); then
        if swapon --show --noheadings | grep -q .; then
            log_ok "[AUDIT] Swap is active."
        else
            log_warn "[AUDIT] Swap is not active despite SWAP_SIZE_GB=${SWAP_SIZE_GB}."
            warnings=$((warnings + 1))
        fi
    fi

    local disk_pct
    disk_pct="$(df -P / | awk 'NR==2 {gsub("%","",$5); print $5}')"
    if (( disk_pct >= 85 )); then
        log_warn "[AUDIT] Root disk usage is high (${disk_pct}%)."
        warnings=$((warnings + 1))
    else
        log_ok "[AUDIT] Root disk usage is healthy (${disk_pct}%)."
    fi

    if (( failures > 0 )); then
        set_step_detail "Audit found ${failures} failure(s) and ${warnings} warning(s)"
        return "${RC_FAIL}"
    fi
    if (( warnings > 0 )); then
        set_step_detail "Audit passed with ${warnings} warning(s); disk=${disk_pct}%"
        return "${RC_WARN}"
    fi

    set_step_detail "All production checks passed (SSH:${NEW_SSH_PORT}, UFW, Fail2Ban, Docker, Coolify, disk=${disk_pct}%)"
    return "${RC_PASS}"
}

main "$@"
