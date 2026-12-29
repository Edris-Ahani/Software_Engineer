#!/usr/bin/env bash
# ==============================================================================
# Step 004: Lightweight Kernel & Network Hardening (sysctl + file limits)
# Zero memory overhead; tuned specifically for Docker & Coolify production hosts.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

main() {
    require_root || return "${RC_FAIL}"

    local sysctl_file="/etc/sysctl.d/99-production-hardening.conf"
    local limits_file="/etc/security/limits.d/99-production-nofile.conf"
    local bbr_status="disabled"

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would write ${sysctl_file} (SYN cookies, rp_filter, inotify, BBR=${ENABLE_BBR}) and ${limits_file}"
        set_step_detail "Dry-run kernel sysctl + nofile limits planned"
        return "${RC_PASS}"
    fi

    backup_file "${sysctl_file}"

    cat > "${sysctl_file}" <<'EOF'
# ==============================================================================
# Production Kernel & Network Hardening (Docker & Coolify Compatible)
# ==============================================================================

# SYN flood protection
net.ipv4.tcp_syncookies = 1

# Reverse path filtering (anti-spoofing; loose mode=2 avoids asymmetric Docker routing issues)
net.ipv4.conf.all.rp_filter = 2
net.ipv4.conf.default.rp_filter = 2

# Reject source-routed packets and ICMP redirects
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.default.accept_source_route = 0
net.ipv6.conf.all.accept_source_route = 0
net.ipv6.conf.default.accept_source_route = 0

net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv4.conf.all.secure_redirects = 0
net.ipv4.conf.default.secure_redirects = 0
net.ipv6.conf.all.accept_redirects = 0
net.ipv6.conf.default.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.default.send_redirects = 0

# Ignore broadcast pings and malformed ICMP errors
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.ipv4.icmp_ignore_bogus_error_responses = 1

# Keep IP forwarding enabled (REQUIRED by Docker and Coolify container networking)
net.ipv4.ip_forward = 1

# Increase connection queue & file watcher limits for multi-container hosts
net.core.somaxconn = 4096
net.core.netdev_max_backlog = 4096
fs.inotify.max_user_watches = 524288
fs.inotify.max_user_instances = 1024
fs.file-max = 2097152

# Kernel pointer & dmesg restrictions for non-root users
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
EOF

    # Enable TCP BBR congestion control if requested and supported by the kernel.
    if [[ "${ENABLE_BBR}" == "true" ]]; then
        modprobe tcp_bbr 2>/dev/null || true
        if sysctl -n net.ipv4.tcp_available_congestion_control 2>/dev/null | grep -qw bbr; then
            cat >> "${sysctl_file}" <<'EOF'

# Modern TCP BBR congestion control
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
EOF
            bbr_status="enabled"
        else
            log_warn "Kernel does not advertise tcp_bbr; skipping BBR tuning."
            bbr_status="unsupported"
        fi
    fi

    sysctl --system >> "${LOG_FILE}" 2>&1

    cat > "${limits_file}" <<'EOF'
* soft nofile 65535
* hard nofile 65535
root soft nofile 65535
root hard nofile 65535
EOF

    log_ok "Kernel sysctl hardening and file descriptor limits applied (BBR=${bbr_status})."
    set_step_detail "sysctl hardening applied, ip_forward=1 preserved, BBR=${bbr_status}"
    return "${RC_PASS}"
}

main "$@"
