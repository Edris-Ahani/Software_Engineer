#!/usr/bin/env bash
# ==============================================================================
# Step 009: Automated Coolify Installation
# Uses the official Coolify installer (https://cdn.coollabs.io/coolify/install.sh)
# idempotently and verifies that Coolify containers come up cleanly.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    if [[ "${INSTALL_COOLIFY}" != "true" ]]; then
        log_info "INSTALL_COOLIFY=${INSTALL_COOLIFY}; skipping Coolify installation."
        set_step_detail "Skipped (INSTALL_COOLIFY=false)"
        return "${RC_SKIP}"
    fi

    require_root || return "${RC_FAIL}"

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would download and execute official Coolify installer from ${COOLIFY_INSTALL_URL}."
        log_info "[DRY-RUN] Would verify coolify container health and HTTP response on 127.0.0.1:8000."
        set_step_detail "Dry-run Coolify installation planned"
        return "${RC_PASS}"
    fi

    # Idempotency check: skip re-running installer if Coolify is already up.
    if [[ -d /data/coolify ]] && docker ps --format '{{.Names}}' 2>/dev/null | grep -qx 'coolify'; then
        log_ok "Coolify is already installed and running (/data/coolify + container 'coolify')."
        set_step_detail "Coolify already installed and running"
        return "${RC_SKIP}"
    fi

    log_info "Downloading official Coolify installer from ${COOLIFY_INSTALL_URL}..."
    local installer_tmp
    installer_tmp="$(mktemp /tmp/coolify-install.XXXXXX.sh)"
    trap 'rm -f "${installer_tmp}"' RETURN

    if ! curl -fsSL --max-time 60 "${COOLIFY_INSTALL_URL}" -o "${installer_tmp}"; then
        log_error "Failed to download Coolify installer from ${COOLIFY_INSTALL_URL}."
        set_step_detail "Failed to download Coolify installer"
        return "${RC_FAIL}"
    fi

    if [[ ! -s "${installer_tmp}" ]]; then
        log_error "Downloaded Coolify installer is empty."
        set_step_detail "Empty Coolify installer script"
        return "${RC_FAIL}"
    fi

    log_info "Executing official Coolify installer (this may take 2-5 minutes)..."
    if ! bash "${installer_tmp}" >> "${LOG_FILE}" 2>&1; then
        log_error "Coolify installer exited with a non-zero status. Inspect ${LOG_FILE}."
        set_step_detail "Coolify installer failed (see log)"
        return "${RC_FAIL}"
    fi

    # Wait briefly for Coolify container and HTTP port 8000 to respond.
    local ready=0 attempt
    for attempt in 1 2 3 4 5 6 7 8 9 10 11 12; do
        if docker ps --format '{{.Names}}' 2>/dev/null | grep -qx 'coolify'; then
            if curl -fsS --max-time 3 -o /dev/null http://127.0.0.1:8000 2>/dev/null; then
                ready=1
                break
            fi
        fi
        sleep 5
    done

    if (( ready == 1 )); then
        local ip
        ip="$(detect_primary_ip)"
        log_ok "Coolify installed and answering on http://${ip}:8000"
        set_step_detail "Coolify running on http://${ip}:8000"
        return "${RC_PASS}"
    fi

    log_warn "Coolify installation completed, but port 8000 is still warming up. Check: docker ps"
    set_step_detail "Coolify installed (dashboard still warming up on :8000)"
    return "${RC_WARN}"
}

main "$@"
