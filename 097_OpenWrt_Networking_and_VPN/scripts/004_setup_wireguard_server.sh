#!/bin/sh
# 004_setup_wireguard_server.sh - Deploy a WireGuard Server on OpenWrt via UCI (PBR-compatible)
# Prerequisites: wireguard-tools (and optional luci-proto-wireguard)
# Usage: PUBLIC_HOST=78.38.59.121 WG_PORT=51820 sh 004_setup_wireguard_server.sh

set -eu

WG_IF="${WG_IF:-wg0}"
WG_PORT="${WG_PORT:-51820}"
WG_ADDR="${WG_ADDR:-10.9.0.1/24}"
WG_MARK="${WG_MARK:-0x10000}"
PUBLIC_HOST="${PUBLIC_HOST:-YOUR_PUBLIC_IP_OR_DDNS}"
CLIENT_ALLOWED_IP="${CLIENT_ALLOWED_IP:-10.9.0.2/32}"

umask 077
mkdir -p /etc/wireguard

# 1. Generate server and initial client keypairs if missing
if [ ! -f /etc/wireguard/server.key ]; then
    wg genkey | tee /etc/wireguard/server.key | wg pubkey > /etc/wireguard/server.pub
fi

if [ ! -f /etc/wireguard/phone.key ]; then
    wg genkey | tee /etc/wireguard/phone.key | wg pubkey > /etc/wireguard/phone.pub
    wg genpsk > /etc/wireguard/phone.psk
fi

SERVER_PRIVKEY="$(cat /etc/wireguard/server.key)"
SERVER_PUBKEY="$(cat /etc/wireguard/server.pub)"
CLIENT_PRIVKEY="$(cat /etc/wireguard/phone.key)"
CLIENT_PUBKEY="$(cat /etc/wireguard/phone.pub)"
CLIENT_PSK="$(cat /etc/wireguard/phone.psk)"

# 2. Configure WireGuard interface with fwmark matching PBR's pbr_wan table
uci -q delete "network.${WG_IF}" || true
uci set "network.${WG_IF}=interface"
uci set "network.${WG_IF}.proto=wireguard"
uci set "network.${WG_IF}.private_key=${SERVER_PRIVKEY}"
uci set "network.${WG_IF}.listen_port=${WG_PORT}"
uci set "network.${WG_IF}.fwmark=${WG_MARK}"
uci add_list "network.${WG_IF}.addresses=${WG_ADDR}"

# 3. Register first client peer
uci -q delete network.wgclient_phone || true
uci set "network.wgclient_phone=wireguard_${WG_IF}"
uci set network.wgclient_phone.description='Phone'
uci set "network.wgclient_phone.public_key=${CLIENT_PUBKEY}"
uci set "network.wgclient_phone.preshared_key=${CLIENT_PSK}"
uci add_list "network.wgclient_phone.allowed_ips=${CLIENT_ALLOWED_IP}"
uci set network.wgclient_phone.route_allowed_ips='1'
uci commit network

# 4. Attach wg0 to LAN zone and allow inbound UDP port on WAN
uci -q del_list "firewall.@zone[0].network=${WG_IF}" || true
uci add_list "firewall.@zone[0].network=${WG_IF}"

uci -q delete firewall.allow_wg || true
uci set firewall.allow_wg='rule'
uci set firewall.allow_wg.name='Allow-WireGuard'
uci set firewall.allow_wg.src='wan'
uci set firewall.allow_wg.proto='udp'
uci set "firewall.allow_wg.dest_port=${WG_PORT}"
uci set firewall.allow_wg.target='ACCEPT'
uci commit firewall

# 5. Apply live
ubus call network reload
/etc/init.d/firewall reload

cat << EOF
=== WIREGUARD CLIENT PROFILE (Import into WireGuard App) ===
[Interface]
PrivateKey = ${CLIENT_PRIVKEY}
Address = ${CLIENT_ALLOWED_IP}
DNS = 1.1.1.1

[Peer]
PublicKey = ${SERVER_PUBKEY}
PresharedKey = ${CLIENT_PSK}
Endpoint = ${PUBLIC_HOST}:${WG_PORT}
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
EOF
