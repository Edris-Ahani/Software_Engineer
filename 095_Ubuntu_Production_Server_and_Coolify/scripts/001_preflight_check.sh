#!/usr/bin/env bash
# ==============================================================================
# Step 001: Preflight Environment & Resource Validation
# Verifies root privileges, Ubuntu LTS version, CPU/RAM/disk capacity, port
# configuration validity, and outbound connectivity before making changes.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    local has_warn=0

    if ! validate_port_number "${CURRENT_SSH_PORT}"; then
        log_error "Invalid CURRENT_SSH_PORT: ${CURRENT_SSH_PORT}"
        set_step_detail "Invalid CURRENT_SSH_PORT (${CURRENT_SSH_PORT})"
        return "${RC_FAIL}"
    fi

    if ! validate_port_number "${NEW_SSH_PORT}"; then
        log_error "Invalid NEW_SSH_PORT: ${NEW_SSH_PORT}"
        set_step_detail "Invalid NEW_SSH_PORT (${NEW_SSH_PORT})"
        return "${RC_FAIL}"
    fi

    if is_reserved_coolify_port "${NEW_SSH_PORT}"; then
        log_error "NEW_SSH_PORT (${NEW_SSH_PORT}) conflicts with reserved Coolify/proxy ports (80, 443, 8000, 6001, 6002)."
        set_step_detail "NEW_SSH_PORT conflicts with reserved port ${NEW_SSH_PORT}"
        return "${RC_FAIL}"
    fi

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Preflight port validation passed (CURRENT_SSH_PORT=${CURRENT_SSH_PORT}, NEW_SSH_PORT=${NEW_SSH_PORT})."
        log_info "[DRY-RUN] Would verify root, Ubuntu 22.04/24.04 LTS, >=2 CPU, >=2GB RAM, >=10GB free disk, and internet access."
        set_step_detail "Dry-run preflight checks passed"
        return "${RC_PASS}"
    fi

    require_root || return "${RC_FAIL}"

    # Verify Ubuntu OS.
    if [[ -f /etc/os-release ]]; then
        # shellcheck disable=SC1091
        source /etc/os-release
        log_info "Detected OS: ${PRETTY_NAME:-unknown}"
        if [[ "${ID:-}" != "ubuntu" ]]; then
            log_error "Unsupported OS (${ID:-unknown}). These scripts target Ubuntu 22.04/24.04 LTS."
            set_step_detail "Unsupported OS: ${ID:-unknown}"
            return "${RC_FAIL}"
        fi
        case "${VERSION_ID:-}" in
            22.04|24.04)
                log_ok "Ubuntu ${VERSION_ID} LTS is supported."
                ;;
            *)
                log_warn "Ubuntu ${VERSION_ID:-unknown} detected; tested targets are 22.04 and 24.04 LTS."
                has_warn=1
                ;;
        esac
    else
        log_error "/etc/os-release missing; cannot identify OS."
        set_step_detail "Cannot detect OS"
        return "${RC_FAIL}"
    fi

    # Check architecture.
    local arch
    arch="$(uname -m)"
    if [[ "${arch}" != "x86_64" && "${arch}" != "aarch64" ]]; then
        log_error "Unsupported CPU architecture: ${arch} (expected x86_64 or aarch64)."
        set_step_detail "Unsupported architecture: ${arch}"
        return "${RC_FAIL}"
    fi

    # Check CPU, RAM, and root filesystem free space.
    local cpus mem_mb disk_gb
    cpus="$(nproc 2>/dev/null || echo 1)"
    mem_mb="$(awk '/MemTotal/ {printf "%d", $2/1024}' /proc/meminfo 2>/dev/null || echo 0)"
    disk_gb="$(df -BG / | awk 'NR==2 {gsub("G","",$4); print $4}')"

    log_info "Host resources: CPU=${cpus} cores, RAM=${mem_mb} MB, Free Disk=${disk_gb} GB"

    if (( cpus < 2 )); then
        log_warn "CPU cores (${cpus}) below Coolify recommended minimum (2 cores)."
        has_warn=1
    fi
    if (( mem_mb < 1800 )); then
        log_warn "RAM (${mem_mb} MB) below Coolify recommended minimum (2048 MB); Swap will be important."
        has_warn=1
    fi
    if (( disk_gb < 10 )); then
        log_error "Free disk space (${disk_gb} GB) is below minimum 10 GB required for Docker + Coolify."
        set_step_detail "Insufficient disk space (${disk_gb} GB free)"
        return "${RC_FAIL}"
    elif (( disk_gb < 20 )); then
        log_warn "Free disk space (${disk_gb} GB) is tight; >=30 GB is recommended for production workloads."
        has_warn=1
    fi

    # Check DNS / outbound HTTPS connectivity.
    if command -v curl >/dev/null 2>&1; then
        if ! curl -fsSI --max-time 10 https://cdn.coollabs.io >/dev/null 2>&1; then
            log_warn "Could not reach https://cdn.coollabs.io during preflight check; Coolify install may fail if offline."
            has_warn=1
        else
            log_ok "Outbound HTTPS connectivity verified."
        fi
    fi

    if (( has_warn == 1 )); then
        set_step_detail "Preflight passed with warnings (CPU=${cpus}, RAM=${mem_mb}MB, Disk=${disk_gb}GB)"
        return "${RC_WARN}"
    fi

    set_step_detail "Ubuntu ${VERSION_ID} (${arch}), ${cpus} CPU, ${mem_mb}MB RAM, ${disk_gb}GB free"
    return "${RC_PASS}"
}

main "$@"
