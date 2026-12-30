#!/usr/bin/env bash
# ==============================================================================
# Step 010: Zero-Disconnect Post-Install SSH Port Migration
#
# Can run automatically at the end of bootstrap.sh OR standalone anytime:
#   sudo NEW_SSH_PORT=2244 bash scripts/010_change_ssh_port.sh
#
# HOW ZERO-DISCONNECT SAFETY WORKS:
#   1. Validates NEW_SSH_PORT (must not collide with 80, 443, 8000, 6001, 6002,
#      or any non-SSH listening socket).
#   2. Allows NEW_SSH_PORT/tcp in UFW FIRST while keeping CURRENT_SSH_PORT open.
#   3. Handles BOTH Ubuntu 22.04 (ssh.service) AND Ubuntu 24.04 (ssh.socket with
#      systemd override + mandatory blank `ListenStream=` reset).
#   4. Phase A (Dual-Port Probe): Binds BOTH CURRENT_SSH_PORT and NEW_SSH_PORT,
#      validates `sshd -t`, reloads safely (forked active SSH session stays alive),
#      and verifies `127.0.0.1:NEW_SSH_PORT` answers with an `SSH-2.0-` banner.
#   5. Phase B (Single-Port Cutover): Switches listener exclusively to NEW_SSH_PORT,
#      re-verifies `SSH-2.0-` banner, and automatically ROLLS BACK on any failure.
#   6. Updates Fail2Ban sshd jail to protect NEW_SSH_PORT.
#   7. Existing active SSH TCP sessions NEVER disconnect during reload or cutover.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

SSH_PORT_DROPIN="/etc/ssh/sshd_config.d/00-ssh-port.conf"
SOCKET_OVERRIDE_DIR="/etc/systemd/system/ssh.socket.d"
SOCKET_OVERRIDE_FILE="${SOCKET_OVERRIDE_DIR}/override.conf"

TMP_BACKUP_PORT=""
TMP_BACKUP_SOCKET=""

write_ssh_ports_config() {
    local mode="$1"
    shift
    local ports=("$@")

    mkdir -p /etc/ssh/sshd_config.d
    {
        printf "# Managed by 010_change_ssh_port.sh\n"
        local p
        for p in "${ports[@]}"; do
            printf "Port %s\n" "${p}"
        done
    } > "${SSH_PORT_DROPIN}"

    if [[ "${mode}" == "socket" ]]; then
        mkdir -p "${SOCKET_OVERRIDE_DIR}"
        {
            printf "[Socket]\n"
            # Blank ListenStream= is MANDATORY on Ubuntu 24.04 to clear the default port 22.
            printf "ListenStream=\n"
            local p
            for p in "${ports[@]}"; do
                printf "ListenStream=0.0.0.0:%s\n" "${p}"
                printf "ListenStream=[::]:%s\n" "${p}"
            done
        } > "${SOCKET_OVERRIDE_FILE}"
    fi
}

rollback_ssh_port_config() {
    local mode="$1"
    log_warn "Rolling back SSH port configuration to previous working state..."

    if [[ -n "${TMP_BACKUP_PORT}" && -f "${TMP_BACKUP_PORT}" ]]; then
        cp -a "${TMP_BACKUP_PORT}" "${SSH_PORT_DROPIN}"
    else
        rm -f "${SSH_PORT_DROPIN}"
    fi

    if [[ "${mode}" == "socket" ]]; then
        if [[ -n "${TMP_BACKUP_SOCKET}" && -f "${TMP_BACKUP_SOCKET}" ]]; then
            mkdir -p "${SOCKET_OVERRIDE_DIR}"
            cp -a "${TMP_BACKUP_SOCKET}" "${SOCKET_OVERRIDE_FILE}"
        else
            rm -f "${SOCKET_OVERRIDE_FILE}"
        fi
    fi

    reload_ssh_safely || true
    log_warn "Rollback completed; original SSH port remains active."
}

port_used_by_non_ssh() {
    local port="$1"
    local line
    line="$(ss -tlnp 2>/dev/null | grep -E "[:.]${port}[[:space:]]" || true)"
    if [[ -z "${line}" ]]; then
        return 1
    fi
    if printf "%s" "${line}" | grep -Eq '(sshd|"systemd")'; then
        return 1
    fi
    return 0
}

main() {
    require_root || return "${RC_FAIL}"

    if ! validate_port_number "${NEW_SSH_PORT}"; then
        log_error "Invalid NEW_SSH_PORT='${NEW_SSH_PORT}'. Must be an integer 1..65535."
        set_step_detail "Invalid NEW_SSH_PORT (${NEW_SSH_PORT})"
        return "${RC_FAIL}"
    fi

    if (( NEW_SSH_PORT != 22 && NEW_SSH_PORT < 1024 )); then
        log_error "NEW_SSH_PORT=${NEW_SSH_PORT} is a privileged port (<1024). Choose 1024-65535 or 22."
        set_step_detail "Privileged port rejected (${NEW_SSH_PORT})"
        return "${RC_FAIL}"
    fi

    if is_reserved_coolify_port "${NEW_SSH_PORT}"; then
        log_error "NEW_SSH_PORT=${NEW_SSH_PORT} conflicts with Coolify/proxy ports (80, 443, 8000, 6001, 6002)."
        set_step_detail "Port ${NEW_SSH_PORT} reserved for Coolify/proxy"
        return "${RC_FAIL}"
    fi

    if [[ "${NEW_SSH_PORT}" == "${CURRENT_SSH_PORT}" ]]; then
        log_info "NEW_SSH_PORT (${NEW_SSH_PORT}) equals CURRENT_SSH_PORT (${CURRENT_SSH_PORT}); no port migration needed."
        set_step_detail "SSH port unchanged (${CURRENT_SSH_PORT})"
        return "${RC_SKIP}"
    fi

    local ssh_mode
    ssh_mode="$(detect_ssh_mode)"

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Detected SSH activation mode: ${ssh_mode}"
        log_info "[DRY-RUN] Would open UFW ${NEW_SSH_PORT}/tcp before touching SSH."
        log_info "[DRY-RUN] Phase A: Would temporarily listen on BOTH ${CURRENT_SSH_PORT} and ${NEW_SSH_PORT}, validate sshd -t, reload safely, and probe SSH-2.0 banner on ${NEW_SSH_PORT}."
        log_info "[DRY-RUN] Phase B: Would switch exclusively to ${NEW_SSH_PORT}, re-verify SSH-2.0 banner (auto-rollback on error), and update Fail2Ban."
        log_info "[DRY-RUN] SSH_CLOSE_OLD_PORT_IN_UFW=${SSH_CLOSE_OLD_PORT_IN_UFW} (active SSH session stays connected)."
        set_step_detail "Dry-run zero-disconnect SSH port migration (${CURRENT_SSH_PORT} -> ${NEW_SSH_PORT})"
        return "${RC_PASS}"
    fi

    # Idempotency: if SSH is ALREADY serving exclusively on NEW_SSH_PORT and not on CURRENT_SSH_PORT.
    if ss -tln 2>/dev/null | grep -Eq "[:.]${NEW_SSH_PORT}[[:space:]]" && ! ss -tln 2>/dev/null | grep -Eq "[:.]${CURRENT_SSH_PORT}[[:space:]]"; then
        if verify_ssh_port_banner "${NEW_SSH_PORT}"; then
            log_ok "SSH is already migrated and serving on port ${NEW_SSH_PORT}."
            set_step_detail "SSH already active on port ${NEW_SSH_PORT}"
            return "${RC_SKIP}"
        fi
    fi

    if port_used_by_non_ssh "${NEW_SSH_PORT}"; then
        log_error "Port ${NEW_SSH_PORT} is already in use by another non-SSH service!"
        set_step_detail "Port ${NEW_SSH_PORT} already in use"
        return "${RC_FAIL}"
    fi

    # Take temporary rollback copies + persistent backups.
    backup_file "${SSH_PORT_DROPIN}"
    backup_file "${SOCKET_OVERRIDE_FILE}"

    if [[ -f "${SSH_PORT_DROPIN}" ]]; then
        TMP_BACKUP_PORT="$(mktemp)"
        cp -a "${SSH_PORT_DROPIN}" "${TMP_BACKUP_PORT}"
    fi
    if [[ -f "${SOCKET_OVERRIDE_FILE}" ]]; then
        TMP_BACKUP_SOCKET="$(mktemp)"
        cp -a "${SOCKET_OVERRIDE_FILE}" "${TMP_BACKUP_SOCKET}"
    fi
    trap 'rm -f "${TMP_BACKUP_PORT:-}" "${TMP_BACKUP_SOCKET:-}"' RETURN

    # Step 1: Ensure NEW_SSH_PORT is allowed in UFW BEFORE touching sshd/ssh.socket.
    if command -v ufw >/dev/null 2>&1; then
        log_info "Ensuring UFW allows ${NEW_SSH_PORT}/tcp before cutover..."
        run_cmd ufw allow "${NEW_SSH_PORT}/tcp" comment "SSH custom port"
    fi

    # Comment out any uncommented bare `Port ...` lines in main /etc/ssh/sshd_config so
    # 00-ssh-port.conf is the single source of truth (Port is multi-valued in OpenSSH).
    if grep -Eq '^[[:space:]]*Port[[:space:]]+' /etc/ssh/sshd_config; then
        backup_file /etc/ssh/sshd_config
        sed -i -E 's/^([[:space:]]*Port[[:space:]]+)/# \1/' /etc/ssh/sshd_config
        log_info "Commented out legacy Port directive(s) in /etc/ssh/sshd_config."
    fi

    # On Ubuntu 24.04 LTS, switch cleanly from ssh.socket to classic ssh.service before
    # cutover so sshd explicitly binds both IPv4 (0.0.0.0) and IPv6 ([::]) without
    # sshd-socket-generator or BindIPv6Only conflicts. Active SSH sessions stay alive.
    if [[ "${ssh_mode}" == "socket" ]]; then
        local svc
        svc="$(detect_ssh_service_name)"
        log_info "Transitioning Ubuntu 24.04 ssh.socket -> classic ${svc}.service for reliable IPv4+IPv6 port binding..."
        systemctl disable --now ssh.socket >> "${LOG_FILE}" 2>&1 || true
        rm -f "${SOCKET_OVERRIDE_FILE}"
        systemctl daemon-reload
        systemctl enable "${svc}.service" >> "${LOG_FILE}" 2>&1 || true
        ssh_mode="service"
    fi

    # Step 2 (Phase A): Dual-port transition (CURRENT_SSH_PORT + NEW_SSH_PORT).
    log_info "Phase A: Binding SSH to BOTH ${CURRENT_SSH_PORT} and ${NEW_SSH_PORT} for zero-disconnect verification..."
    write_ssh_ports_config "${ssh_mode}" "${CURRENT_SSH_PORT}" "${NEW_SSH_PORT}"

    if ! reload_ssh_safely || ! verify_ssh_port_banner "${NEW_SSH_PORT}"; then
        rollback_ssh_port_config "${ssh_mode}"
        set_step_detail "Phase A failed on port ${NEW_SSH_PORT}; rolled back safely to ${CURRENT_SSH_PORT}"
        return "${RC_FAIL}"
    fi

    # Step 3 (Phase B): Cut over exclusively to NEW_SSH_PORT (existing SSH session stays connected!).
    log_info "Phase B: Cutting over SSH listener exclusively to port ${NEW_SSH_PORT}..."
    write_ssh_ports_config "${ssh_mode}" "${NEW_SSH_PORT}"

    if ! reload_ssh_safely || ! verify_ssh_port_banner "${NEW_SSH_PORT}"; then
        rollback_ssh_port_config "${ssh_mode}"
        set_step_detail "Phase B failed on port ${NEW_SSH_PORT}; rolled back safely to ${CURRENT_SSH_PORT}"
        return "${RC_FAIL}"
    fi

    # Step 4: Update Fail2Ban to protect NEW_SSH_PORT.
    local jail_file="/etc/fail2ban/jail.d/99-sshd-production.local"
    if [[ -f "${jail_file}" ]] && command -v fail2ban-client >/dev/null 2>&1; then
        sed -i -E "s/^port[[:space:]]*=.*/port    = ${NEW_SSH_PORT}/" "${jail_file}"
        systemctl restart fail2ban >> "${LOG_FILE}" 2>&1 || true
        log_ok "Updated Fail2Ban sshd jail to monitor port ${NEW_SSH_PORT}."
    fi

    # Step 5: Optionally remove CURRENT_SSH_PORT from UFW (existing ESTABLISHED session remains alive).
    if [[ "${SSH_CLOSE_OLD_PORT_IN_UFW}" == "true" ]] && command -v ufw >/dev/null 2>&1; then
        log_info "Closing old SSH port ${CURRENT_SSH_PORT}/tcp in UFW (active session remains alive)..."
        run_cmd ufw delete allow "${CURRENT_SSH_PORT}/tcp" || true
        run_cmd ufw reload || true
    else
        log_info "Keeping UFW rule for old port ${CURRENT_SSH_PORT}/tcp until you verify new SSH login (sshd only listens on ${NEW_SSH_PORT})."
    fi

    local ip
    ip="$(detect_primary_ip)"
    log_ok "SSH port successfully migrated: ${CURRENT_SSH_PORT} -> ${NEW_SSH_PORT} (without disconnecting active session)."
    log_warn "IMPORTANT: Open a NEW terminal and test: ssh -p ${NEW_SSH_PORT} ${ADMIN_USER:-root}@${ip}"
    log_warn "IMPORTANT FOR COOLIFY: Update Coolify UI -> Servers -> localhost -> General -> SSH Port = ${NEW_SSH_PORT} -> Save -> Validate Server."

    set_step_detail "SSH live on ${NEW_SSH_PORT} (verified SSH-2.0); update Coolify localhost port to ${NEW_SSH_PORT}"
    return "${RC_WARN}"
}

main "$@"
