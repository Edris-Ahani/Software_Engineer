#!/usr/bin/env bash
# ==============================================================================
# Step 006: Lightweight Firewall Setup (UFW)
# Opens CURRENT_SSH_PORT (plus NEW_SSH_PORT ahead of time if different), 80/443,
# and Coolify's initial IP-access ports (8000, 6001, 6002).
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    require_root || return "${RC_FAIL}"

    if [[ "${DRY_RUN}" != "true" ]] && ! command -v ufw >/dev/null 2>&1; then
        log_error "ufw is not installed. Run Step 002 first."
        set_step_detail "ufw binary not found"
        return "${RC_FAIL}"
    fi

    log_info "Configuring UFW default policies (deny incoming, allow outgoing)..."
    run_cmd ufw default deny incoming
    run_cmd ufw default allow outgoing

    # Always allow CURRENT_SSH_PORT BEFORE enabling UFW so the active session is never blocked!
    log_info "Allowing current SSH port ${CURRENT_SSH_PORT}/tcp..."
    run_cmd ufw allow "${CURRENT_SSH_PORT}/tcp" comment "SSH current port"

    if [[ "${NEW_SSH_PORT}" != "${CURRENT_SSH_PORT}" ]]; then
        log_info "Pre-allowing target SSH port ${NEW_SSH_PORT}/tcp for zero-disconnect migration..."
        run_cmd ufw allow "${NEW_SSH_PORT}/tcp" comment "SSH target port"
    fi

    # Standard HTTP/HTTPS ports for Coolify's reverse proxy (Traefik/Caddy) and Let's Encrypt.
    run_cmd ufw allow 80/tcp comment "HTTP / ACME SSL"
    run_cmd ufw allow 443/tcp comment "HTTPS"

    if [[ "${OPEN_COOLIFY_INITIAL_PORTS}" == "true" ]]; then
        run_cmd ufw allow 8000/tcp comment "Coolify Dashboard (initial IP access)"
        run_cmd ufw allow 6001/tcp comment "Coolify Realtime WebSocket (initial IP access)"
        run_cmd ufw allow 6002/tcp comment "Coolify Web Terminal (initial IP access)"
    fi

    log_info "Enabling UFW firewall..."
    run_cmd ufw --force enable
    run_cmd ufw reload

    local ports_note="SSH(${CURRENT_SSH_PORT}"
    if [[ "${NEW_SSH_PORT}" != "${CURRENT_SSH_PORT}" ]]; then
        ports_note="${ports_note},${NEW_SSH_PORT}"
    fi
    ports_note="${ports_note}), 80, 443"
    if [[ "${OPEN_COOLIFY_INITIAL_PORTS}" == "true" ]]; then
        ports_note="${ports_note}, 8000, 6001, 6002"
    fi

    set_step_detail "UFW active; allowed: ${ports_note}"
    return "${RC_PASS}"
}

main "$@"
