#!/bin/sh
# 003_setup_easyrsa_ovpn.sh - Automated Easy-RSA ECDSA PKI + tls-crypt-v2 + inline client .ovpn generator
# Prerequisites: openvpn-openssl, openvpn-easy-rsa
# Usage:
#   PUBLIC_HOST=78.38.59.121 PUBLIC_PORT=45324 PROTO=udp CLIENT_NAME=phone sh 003_setup_easyrsa_ovpn.sh
# Running again with a new CLIENT_NAME (e.g. CLIENT_NAME=laptop) reuses the existing CA/server safely.

set -eu

PUBLIC_HOST="${PUBLIC_HOST:-YOUR_PUBLIC_IP_OR_DDNS}"
PUBLIC_PORT="${PUBLIC_PORT:-45324}"
PROTO="${PROTO:-udp}"
CLIENT_NAME="${CLIENT_NAME:-phone}"
PKI_DIR="/etc/easy-rsa/pki"
OUT_FILE="/tmp/${CLIENT_NAME}.ovpn"

export EASYRSA_PKI="${PKI_DIR}"
export EASYRSA_BATCH="1"
export EASYRSA_ALGO="ec"
export EASYRSA_CURVE="secp384r1"
export EASYRSA_CERT_EXPIRE="3650"

umask 077

# 1. Initialize PKI, CA, server cert, and server tls-crypt-v2 key only once
if [ ! -f "${PKI_DIR}/ca.crt" ]; then
    echo "[1/4] Initializing Easy-RSA PKI and Certificate Authority..."
    easyrsa init-pki
    easyrsa build-ca nopass
fi

if [ ! -f "${PKI_DIR}/issued/server.crt" ]; then
    echo "[2/4] Generating server ECDSA certificate..."
    easyrsa build-server-full server nopass
fi

if [ ! -f "${PKI_DIR}/private/server.pem" ]; then
    echo "[2/4] Generating tls-crypt-v2 server key..."
    openvpn --genkey tls-crypt-v2-server "${PKI_DIR}/private/server.pem"
fi

# 2. Generate dedicated client certificate and per-client tls-crypt-v2 key
if [ ! -f "${PKI_DIR}/issued/${CLIENT_NAME}.crt" ]; then
    echo "[3/4] Generating client certificate for '${CLIENT_NAME}'..."
    easyrsa build-client-full "${CLIENT_NAME}" nopass
fi

if [ ! -f "${PKI_DIR}/${CLIENT_NAME}.pem" ]; then
    echo "[3/4] Generating tls-crypt-v2 client key for '${CLIENT_NAME}'..."
    openvpn --tls-crypt-v2 "${PKI_DIR}/private/server.pem" \
        --genkey tls-crypt-v2-client "${PKI_DIR}/${CLIENT_NAME}.pem"
fi

# 3. Assemble self-contained inline .ovpn profile
echo "[4/4] Writing inline client profile to ${OUT_FILE}..."
{
    echo "client"
    echo "dev tun"
    if [ "${PROTO}" = "tcp" ]; then
        echo "proto tcp-client"
    else
        echo "proto udp"
    fi
    echo "remote ${PUBLIC_HOST} ${PUBLIC_PORT}"
    echo "resolv-retry infinite"
    echo "nobind"
    echo "persist-tun"
    echo "remote-cert-tls server"
    echo "data-ciphers AES-256-GCM:AES-128-GCM:CHACHA20-POLY1305"
    echo "verb 3"
    echo "<ca>"
    cat "${PKI_DIR}/ca.crt"
    echo "</ca>"
    echo "<cert>"
    openssl x509 -in "${PKI_DIR}/issued/${CLIENT_NAME}.crt"
    echo "</cert>"
    echo "<key>"
    cat "${PKI_DIR}/private/${CLIENT_NAME}.key"
    echo "</key>"
    echo "<tls-crypt-v2>"
    cat "${PKI_DIR}/${CLIENT_NAME}.pem"
    echo "</tls-crypt-v2>"
} > "${OUT_FILE}"

chmod 600 "${OUT_FILE}"
echo "Done! Copy ${OUT_FILE} securely to your device via scp and remove it from /tmp afterwards."
