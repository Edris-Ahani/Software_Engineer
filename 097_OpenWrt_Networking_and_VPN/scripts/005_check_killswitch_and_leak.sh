#!/bin/sh
# 005_check_killswitch_and_leak.sh - Verify active VPN egress route, DNS resolvers, and rp_filter
# Read-only verification helper for OpenWrt routers running VPN Client + Server + PBR.

echo "=== 1. ACTIVE EGRESS ROUTE TO 1.1.1.1 (Default / LAN Traffic) ==="
ip route get 1.1.1.1

echo "=== 2. POLICY ROUTE FOR MARK 0x10000 (OpenVPN Server Replies via WAN) ==="
ip route get 1.1.1.1 mark 0x10000 2>/dev/null || ip route show table pbr_wan

echo "=== 3. TUNNEL INTERFACE ADDRESS CHECK ==="
ip -4 addr show tun0 2>/dev/null || echo "WARNING: tun0 is DOWN"
ip -4 addr show tun1 2>/dev/null || echo "WARNING: tun1 is DOWN"

echo "=== 4. KERNEL FORWARDING & RP_FILTER ==="
sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter net.ipv4.conf.wan.rp_filter 2>/dev/null || true

echo "=== 5. ACTIVE DNS RESOLVERS ==="
cat /tmp/resolv.conf.d/resolv.conf.auto 2>/dev/null || cat /tmp/resolv.conf 2>/dev/null || true

echo "=== 6. PUBLIC EGRESS IP CHECK ==="
if command -v curl >/dev/null 2>&1; then
    echo "Default egress IP (should be VPN Client IP): $(curl -s --max-time 5 https://api.ipify.org || echo 'timeout')"
    echo "Direct WAN IP (bound to wan device):         $(curl -s --interface wan --max-time 5 https://api.ipify.org || echo 'timeout')"
elif command -v wget >/dev/null 2>&1; then
    echo "Default egress IP: $(wget -qO- -T 5 https://api.ipify.org 2>/dev/null || echo 'timeout')"
else
    echo "Install curl or wget to query external egress IP."
fi
