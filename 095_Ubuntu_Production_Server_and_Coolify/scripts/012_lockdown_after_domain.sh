#!/usr/bin/env bash
# ==============================================================================
# Step 012 (Manual Post-Domain Lockdown): Close Direct-IP Coolify Ports
#
# Run this script ONLY AFTER:
#   1. You configured a custom HTTPS domain for Coolify (e.g. https://coolify.example.com)
#      and verified it loads cleanly over port 443.
#   2. You verified SSH login works on NEW_SSH_PORT and updated Coolify localhost SSH port.
#
# Usage:
#   sudo bash scripts/012_lockdown_after_domain.sh
#   sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh
#   bash scripts/012_lockdown_after_domain.sh --dry-run
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

CLOSE_OLD_SSH="false"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --close-old-ssh)
            CLOSE_OLD_SSH="true"
            shift
            ;;
        --dry-run)
            export DRY_RUN="true"
            shift
            ;;
        -h|--help)
            cat <<'EOF'
Post-Domain Coolify Firewall Lockdown

Closes direct-IP Coolify ports (8000, 6001, 6002) once Coolify is served over HTTPS (443).

Options:
  --close-old-ssh   Also remove CURRENT_SSH_PORT from UFW after verifying NEW_SSH_PORT is live
  --dry-run         Preview actions without changing UFW rules
EOF
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

init_logging
load_config

main() {
    require_root || return "${RC_FAIL}"

    log_section "Post-Domain Firewall Lockdown (Coolify Production)"

    # Safety check: verify SSH is listening on NEW_SSH_PORT before touching firewall rules.
    if [[ "${DRY_RUN}" != "true" ]]; then
        if ! verify_ssh_port_banner "${NEW_SSH_PORT}"; then
            log_error "Refusing lockdown: SSH is not responding on NEW_SSH_PORT=${NEW_SSH_PORT}."
            return "${RC_FAIL}"
        fi
    fi

    # Keep required production ports explicitly allowed.
    run_cmd ufw allow "${NEW_SSH_PORT}/tcp" comment "SSH custom port"
    run_cmd ufw allow 80/tcp comment "HTTP / ACME SSL"
    run_cmd ufw allow 443/tcp comment "HTTPS"

    # Remove initial direct-IP Coolify ports now handled behind HTTPS reverse proxy.
    local port
    for port in 8000 6001 6002; do
        log_info "Removing public UFW allow rule for port ${port}/tcp..."
        run_cmd ufw delete allow "${port}/tcp" || true
    done

    if [[ "${CLOSE_OLD_SSH}" == "true" && "${CURRENT_SSH_PORT}" != "${NEW_SSH_PORT}" ]]; then
        log_info "Removing old SSH port ${CURRENT_SSH_PORT}/tcp from UFW..."
        run_cmd ufw delete allow "${CURRENT_SSH_PORT}/tcp" || true
    fi

    run_cmd ufw reload
    log_ok "Lockdown complete. Public inbound ports now restricted to SSH(${NEW_SSH_PORT}), 80, and 443."
    if [[ "${DRY_RUN}" != "true" ]]; then
        ufw status numbered
    fi
    return "${RC_PASS}"
}

main "$@"
