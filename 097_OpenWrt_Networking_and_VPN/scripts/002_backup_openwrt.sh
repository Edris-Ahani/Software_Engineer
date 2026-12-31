#!/bin/sh
# 002_backup_openwrt.sh - Safe pre-change backup of OpenWrt configs, OpenVPN, and Easy-RSA PKI
# Usage: sh 002_backup_openwrt.sh
# Note: /tmp is stored in RAM; copy the generated archive to your PC via scp before rebooting.

set -eu

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="/tmp/openwrt-backups"
SYSUPGRADE_ARCHIVE="${BACKUP_DIR}/sysupgrade-backup-${TIMESTAMP}.tar.gz"
EXTRA_ARCHIVE="${BACKUP_DIR}/vpn-configs-${TIMESTAMP}.tar.gz"

mkdir -p "${BACKUP_DIR}"
umask 077

echo "[1/2] Creating standard OpenWrt sysupgrade backup..."
sysupgrade -b "${SYSUPGRADE_ARCHIVE}"

echo "[2/2] Creating explicit archive of /etc/config, /etc/openvpn, and /etc/easy-rsa..."
TARGETS="/etc/config"
[ -d /etc/openvpn ] && TARGETS="${TARGETS} /etc/openvpn"
[ -d /etc/easy-rsa ] && TARGETS="${TARGETS} /etc/easy-rsa"
[ -d /etc/wireguard ] && TARGETS="${TARGETS} /etc/wireguard"

# shellcheck disable=SC2086
tar -czf "${EXTRA_ARCHIVE}" ${TARGETS} 2>/dev/null || true

echo "Backup complete:"
ls -lh "${SYSUPGRADE_ARCHIVE}" "${EXTRA_ARCHIVE}"
echo "Download to PC with: scp root@192.168.50.1:${BACKUP_DIR}/*${TIMESTAMP}.tar.gz ."
