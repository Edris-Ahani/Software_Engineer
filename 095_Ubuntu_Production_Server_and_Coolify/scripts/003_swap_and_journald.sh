#!/usr/bin/env bash
# ==============================================================================
# Step 003: Swap File Safety Net & Systemd Journald Disk Cap
# Prevents OOM crashes during Docker image builds and caps OS log disk growth.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    require_root || return "${RC_FAIL}"

    local swap_summary="Swap skipped"

    # 1. Configure Swap file idempotently when SWAP_SIZE_GB > 0.
    if [[ "${SWAP_SIZE_GB}" =~ ^[0-9]+$ ]] && (( SWAP_SIZE_GB > 0 )); then
        if [[ "${DRY_RUN}" == "true" ]]; then
            log_info "[DRY-RUN] Would ensure ${SWAP_SIZE_GB}G /swapfile exists with mode 600, fstab entry, and swappiness=${SWAP_SWAPPINESS}"
            swap_summary="Swap ${SWAP_SIZE_GB}G planned"
        elif swapon --show --noheadings | grep -q .; then
            log_info "Active swap already detected on host; keeping existing swap configuration."
            swap_summary="Existing swap preserved"
        else
            log_info "Creating ${SWAP_SIZE_GB}G swap file at /swapfile..."
            if ! fallocate -l "${SWAP_SIZE_GB}G" /swapfile 2>/dev/null; then
                dd if=/dev/zero of=/swapfile bs=1M count=$((SWAP_SIZE_GB * 1024)) status=none
            fi
            chmod 600 /swapfile
            mkswap /swapfile >> "${LOG_FILE}" 2>&1
            swapon /swapfile
            if ! grep -Eq '^[[:space:]]*/swapfile[[:space:]]' /etc/fstab; then
                printf "/swapfile none swap sw 0 0\n" >> /etc/fstab
            fi
            log_ok "Swap file (${SWAP_SIZE_GB}G) activated and persisted in /etc/fstab."
            swap_summary="Swap ${SWAP_SIZE_GB}G active"
        fi

        # Low swappiness so RAM is preferred and Swap acts purely as an OOM safety net.
        if [[ "${DRY_RUN}" == "true" ]]; then
            log_info "[DRY-RUN] Would write /etc/sysctl.d/98-swap-tuning.conf (vm.swappiness=${SWAP_SWAPPINESS})"
        else
            cat > /etc/sysctl.d/98-swap-tuning.conf <<EOF
vm.swappiness = ${SWAP_SWAPPINESS}
vm.vfs_cache_pressure = 50
EOF
            sysctl -p /etc/sysctl.d/98-swap-tuning.conf >> "${LOG_FILE}" 2>&1 || true
        fi
    else
        log_info "SWAP_SIZE_GB=${SWAP_SIZE_GB}; skipping swap creation."
    fi

    # 2. Cap systemd-journald disk consumption to avoid root disk exhaustion.
    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would configure /etc/systemd/journald.conf.d/99-production-limit.conf (SystemMaxUse=${JOURNAL_MAX_SIZE})"
    else
        mkdir -p /etc/systemd/journald.conf.d
        cat > /etc/systemd/journald.conf.d/99-production-limit.conf <<EOF
[Journal]
SystemMaxUse=${JOURNAL_MAX_SIZE}
SystemMaxFileSize=32M
MaxRetentionSec=14day
EOF
        systemctl restart systemd-journald
        journalctl --vacuum-size="${JOURNAL_MAX_SIZE}" >> "${LOG_FILE}" 2>&1 || true
        log_ok "systemd-journald capped at ${JOURNAL_MAX_SIZE}."
    fi

    set_step_detail "${swap_summary}, journald capped at ${JOURNAL_MAX_SIZE}"
    return "${RC_PASS}"
}

main "$@"
