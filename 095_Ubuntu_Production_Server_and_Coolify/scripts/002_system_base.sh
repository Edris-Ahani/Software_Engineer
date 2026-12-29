#!/usr/bin/env bash
# ==============================================================================
# Step 002: System Updates, Essential Lightweight Utilities, NTP & Security Patches
# Keeps the host lean while enabling automatic security-only patches.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    require_root || return "${RC_FAIL}"

    export DEBIAN_FRONTEND=noninteractive
    local packages=(
        curl
        git
        ca-certificates
        gnupg
        lsb-release
        jq
        htop
        ncdu
        tmux
        unzip
        ufw
        fail2ban
        unattended-upgrades
        apt-listchanges
    )

    log_info "Updating APT cache and upgrading installed packages..."
    run_cmd apt-get update -y
    run_cmd apt-get upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold"

    log_info "Installing lightweight production utilities and security packages..."
    run_cmd apt-get install -y --no-install-recommends "${packages[@]}"

    # Configure timezone and NTP clock synchronization.
    if command -v timedatectl >/dev/null 2>&1 || [[ "${DRY_RUN}" == "true" ]]; then
        log_info "Setting timezone to ${TIMEZONE} and enabling NTP sync..."
        run_cmd timedatectl set-timezone "${TIMEZONE}"
        run_cmd timedatectl set-ntp true
    fi

    # Configure security-only unattended upgrades without unexpected automatic reboots.
    if [[ "${ENABLE_UNATTENDED_UPGRADES}" == "true" ]]; then
        if [[ "${DRY_RUN}" == "true" ]]; then
            log_info "[DRY-RUN] Would write /etc/apt/apt.conf.d/20auto-upgrades and /etc/apt/apt.conf.d/51-production-security"
        else
            backup_file /etc/apt/apt.conf.d/20auto-upgrades
            cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
EOF
            cat > /etc/apt/apt.conf.d/51-production-security <<'EOF'
// Apply security updates automatically; never force-reboot production containers unexpectedly.
Unattended-Upgrade::Automatic-Reboot "false";
Unattended-Upgrade::Remove-Unused-Kernel-Packages "true";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
EOF
            systemctl enable --now unattended-upgrades 2>/dev/null || true
            log_ok "Automatic security-only updates enabled (Automatic-Reboot=false)."
        fi
    fi

    set_step_detail "Base packages updated, TZ=${TIMEZONE}, NTP + unattended-upgrades active"
    return "${RC_PASS}"
}

main "$@"
