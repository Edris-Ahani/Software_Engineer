#!/bin/sh
# 001_diag_network.sh - Read-only full diagnostic snapshot for OpenWrt + OpenVPN + PBR
# Safe to run on any OpenWrt 23.05 / 24.10 / 25.12+ router; never modifies state or prints private keys.

echo "=== SYSTEM & KERNEL ==="
uname -a
date
df -h /overlay 2>/dev/null || true
lsmod | grep -iE "ovpn|wireguard|tun" || true

echo "=== RUNNING VPN / PBR PROCESSES ==="
ps w | grep -E "openvpn|pbr|dnsmasq" | grep -v grep || true

echo "=== LISTENING SOCKETS (UDP / TCP) ==="
netstat -ulnp 2>/dev/null | grep -E "1194|51820|:53" || true
netstat -tlnp 2>/dev/null | grep -E "1194|:443|:22|:80" || true

echo "=== IPv4 ADDRESSES ==="
ip -4 addr show

echo "=== POLICY ROUTING RULES (ip rule) ==="
ip rule show

echo "=== MAIN ROUTING TABLE ==="
ip route show

echo "=== PBR ROUTING TABLES ==="
echo "--- table pbr_wan ---"
ip route show table pbr_wan 2>/dev/null || echo "(not present)"
echo "--- table pbr_vpnclient ---"
ip route show table pbr_vpnclient 2>/dev/null || echo "(not present)"

echo "=== SYSCTL (IP_FORWARD & RP_FILTER) ==="
sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter net.ipv4.conf.default.rp_filter net.ipv4.conf.wan.rp_filter 2>/dev/null || true

echo "=== NFTABLES (INPUT_WAN, FORWARD, SRCNAT, PBR_OUTPUT) ==="
nft list chain inet fw4 input_wan 2>/dev/null || true
nft list chain inet fw4 forward 2>/dev/null || true
nft list chain inet fw4 srcnat 2>/dev/null || true
nft list chain inet fw4 pbr_output 2>/dev/null || true

echo "=== PBR STATUS ==="
/etc/init.d/pbr status 2>/dev/null || echo "pbr service not installed"

echo "=== OPENVPN CONFIGS (KEYS REDACTED) ==="
for cfg in /etc/openvpn/*.conf /etc/openvpn/*.ovpn; do
    [ -f "${cfg}" ] || continue
    echo "--- ${cfg} ---"
    awk '
        /^<(ca|cert|key|tls-crypt|tls-crypt-v2|tls-auth|secret|dh)>/ { skip=1; print $0 " [REDACTED]"; next }
        /^<\/(ca|cert|key|tls-crypt|tls-crypt-v2|tls-auth|secret|dh)>/ { skip=0; print $0; next }
        !skip { print }
    ' "${cfg}"
done

echo "=== RECENT OPENVPN LOGS ==="
logread -e openvpn | tail -n 30

echo "=== RECENT PBR LOGS ==="
logread -e pbr | tail -n 20
