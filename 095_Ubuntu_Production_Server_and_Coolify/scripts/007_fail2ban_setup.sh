#!/usr/bin/env bash
# ==============================================================================
# Step 007: Lightweight SSH Brute-Force Protection (Fail2Ban)
# Uses the lightweight systemd journal backend and protects active SSH port(s).
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    require_root || return "${RC_FAIL}"

    local jail_file="/etc/fail2ban/jail.d/99-sshd-production.local"
    local ports_csv="${CURRENT_SSH_PORT}"
    if [[ "${NEW_SSH_PORT}" != "${CURRENT_SSH_PORT}" ]]; then
        ports_csv="${CURRENT_SSH_PORT},${NEW_SSH_PORT}"
    fi

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would write ${jail_file} (ports=${ports_csv}, maxretry=${FAIL2BAN_MAXRETRY}, bantime=${FAIL2BAN_BANTIME}) and enable fail2ban."
        set_step_detail "Dry-run Fail2Ban sshd jail planned (ports=${ports_csv})"
        return "${RC_PASS}"
    fi

    if ! command -v fail2ban-client >/dev/null 2>&1; then
        log_error "fail2ban is not installed. Run Step 002 first."
        set_step_detail "fail2ban-client not found"
        return "${RC_FAIL}"
    fi

    mkdir -p /etc/fail2ban/jail.d
    backup_file "${jail_file}"

    cat > "${jail_file}" <<EOF
# ==============================================================================
# Lightweight Production Fail2Ban Configuration (SSH Only)
# ==============================================================================
[DEFAULT]
ignoreip = 127.0.0.1/8 ::1
bantime  = ${FAIL2BAN_BANTIME}
findtime = ${FAIL2BAN_FINDTIME}
maxretry = ${FAIL2BAN_MAXRETRY}
banaction = ufw

[sshd]
enabled = true
mode    = normal
backend = systemd
port    = ${ports_csv}
EOF

    systemctl enable fail2ban >> "${LOG_FILE}" 2>&1
    systemctl restart fail2ban >> "${LOG_FILE}" 2>&1

    if ! systemctl is-active --quiet fail2ban; then
        log_error "fail2ban failed to start. Check: journalctl -u fail2ban -n 30"
        set_step_detail "fail2ban service failed to start"
        return "${RC_FAIL}"
    fi

    log_ok "Fail2Ban is active protecting SSH port(s): ${ports_csv}"
    set_step_detail "Fail2Ban sshd jail active (ports=${ports_csv}, bantime=${FAIL2BAN_BANTIME})"
    return "${RC_PASS}"
}

main "$@"
