#!/usr/bin/env bash
# ==============================================================================
# Step 005: Admin Sudo User & Coolify-Safe SSH Hardening
#
# CRITICAL COOLIFY RULE:
#   Coolify manages `localhost` by connecting to `root` over SSH with a key.
#   Therefore `PermitRootLogin prohibit-password` + `PubkeyAuthentication yes`
#   MUST be used (never `PermitRootLogin no` when running Coolify on localhost).
#
# LOCKOUT SAFETY GUARD:
#   PasswordAuthentication is ONLY disabled if at least one valid SSH public key
#   exists in `/root/.ssh/authorized_keys` or `/home/$ADMIN_USER/.ssh/authorized_keys`.
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

init_logging
load_config

install_ssh_key_for_user() {
    local target_user="$1"
    local home_dir="$2"
    local pubkey="$3"

    [[ -z "${pubkey}" ]] && return 0

    local ssh_dir="${home_dir}/.ssh"
    local auth_file="${ssh_dir}/authorized_keys"

    mkdir -p "${ssh_dir}"
    touch "${auth_file}"
    if ! grep -Fqx "${pubkey}" "${auth_file}"; then
        printf "%s\n" "${pubkey}" >> "${auth_file}"
        log_ok "Installed SSH public key for user '${target_user}'."
    else
        log_info "SSH public key already present for user '${target_user}'."
    fi
    chmod 700 "${ssh_dir}"
    chmod 600 "${auth_file}"
    chown -R "${target_user}:${target_user}" "${ssh_dir}"
}

main() {
    require_root || return "${RC_FAIL}"

    # OpenSSH uses FIRST-MATCH-WINS; `00-` overrides cloud-init files like 50-cloud-init.conf.
    local hardening_conf="/etc/ssh/sshd_config.d/00-production-hardening.conf"
    local has_warn=0

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would ensure admin user '${ADMIN_USER}' exists with sudo privileges."
        log_info "[DRY-RUN] Would write ${hardening_conf} (first-match-wins over 50-cloud-init.conf: PermitRootLogin prohibit-password, PubkeyAuthentication yes, lockout-guarded PasswordAuthentication)."
        log_info "[DRY-RUN] Note: SSH port stays on ${CURRENT_SSH_PORT} during install and migrates safely in Step 010."
        set_step_detail "Dry-run SSH hardening planned (user=${ADMIN_USER})"
        return "${RC_PASS}"
    fi

    # 1. Create optional admin sudo user idempotently.
    if [[ -n "${ADMIN_USER}" && "${ADMIN_USER}" != "root" ]]; then
        if id "${ADMIN_USER}" >/dev/null 2>&1; then
            log_info "Admin user '${ADMIN_USER}' already exists."
        else
            adduser --disabled-password --gecos "Production Admin" "${ADMIN_USER}" >> "${LOG_FILE}" 2>&1
            log_ok "Created admin user '${ADMIN_USER}'."
        fi
        usermod -aG sudo "${ADMIN_USER}"
        if [[ -n "${ADMIN_SSH_PUBLIC_KEY}" ]]; then
            install_ssh_key_for_user "${ADMIN_USER}" "/home/${ADMIN_USER}" "${ADMIN_SSH_PUBLIC_KEY}"
        elif has_valid_authorized_key "/root/.ssh/authorized_keys" && ! has_valid_authorized_key "/home/${ADMIN_USER}/.ssh/authorized_keys"; then
            # Copy VPS-provisioned root SSH keys to ADMIN_USER so key login works for both users.
            mkdir -p "/home/${ADMIN_USER}/.ssh"
            cp /root/.ssh/authorized_keys "/home/${ADMIN_USER}/.ssh/authorized_keys"
            chmod 700 "/home/${ADMIN_USER}/.ssh"
            chmod 600 "/home/${ADMIN_USER}/.ssh/authorized_keys"
            chown -R "${ADMIN_USER}:${ADMIN_USER}" "/home/${ADMIN_USER}/.ssh"
            log_ok "Copied existing root SSH authorized_keys to admin user '${ADMIN_USER}'."
        fi
    fi

    # Ensure root also receives ADMIN_SSH_PUBLIC_KEY when supplied (useful for direct key access).
    if [[ -n "${ADMIN_SSH_PUBLIC_KEY}" ]]; then
        install_ssh_key_for_user "root" "/root" "${ADMIN_SSH_PUBLIC_KEY}"
    fi

    # 2. Verify whether a valid SSH key exists BEFORE disabling password auth!
    local password_auth="no"
    local admin_key_file="/home/${ADMIN_USER}/.ssh/authorized_keys"
    if has_valid_authorized_key "/root/.ssh/authorized_keys" || { [[ -n "${ADMIN_USER}" ]] && has_valid_authorized_key "${admin_key_file}"; }; then
        log_ok "Valid SSH public key verified; safe to disable password authentication."
        password_auth="no"
    else
        log_warn "NO valid SSH public key found in /root/.ssh/authorized_keys or ${admin_key_file}!"
        log_warn "Keeping PasswordAuthentication=yes to prevent locking you out. Add your key and re-run Step 005."
        password_auth="yes"
        has_warn=1
    fi

    # 3. Write Coolify-compatible SSH hardening drop-in (port migration happens cleanly in Step 010).
    mkdir -p /etc/ssh/sshd_config.d
    backup_file "${hardening_conf}"

    cat > "${hardening_conf}" <<EOF
# ==============================================================================
# Lightweight Production SSH Hardening (Coolify Compatible)
# Named 00-* so OpenSSH first-match-wins overrides 50-cloud-init.conf.
# ==============================================================================
# Required by Coolify localhost management: root login allowed ONLY via SSH key.
PermitRootLogin prohibit-password
PubkeyAuthentication yes
PasswordAuthentication ${password_auth}
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
PermitEmptyPasswords no
MaxAuthTries 3
MaxSessions 10
LoginGraceTime 30
X11Forwarding no
AllowAgentForwarding no
PermitUserEnvironment no
ClientAliveInterval 300
ClientAliveCountMax 2
EOF

    # Ensure sshd_config includes sshd_config.d at the top (first-match-wins).
    if ! grep -Eq '^[[:space:]]*Include[[:space:]]+/etc/ssh/sshd_config\.d/\*\.conf' /etc/ssh/sshd_config; then
        backup_file /etc/ssh/sshd_config
        sed -i '1i Include /etc/ssh/sshd_config.d/*.conf' /etc/ssh/sshd_config
    fi

    if ! reload_ssh_safely; then
        log_error "SSH reload failed; rolling back ${hardening_conf} to protect connectivity!"
        rm -f "${hardening_conf}"
        reload_ssh_safely || true
        set_step_detail "SSH hardening failed validation and was rolled back"
        return "${RC_FAIL}"
    fi

    # Verify effective OpenSSH PasswordAuthentication value via sshd -T.
    local effective_pw
    effective_pw="$(sshd -T 2>/dev/null | awk '/^passwordauthentication / {print $2; exit}' || true)"
    if [[ "${password_auth}" == "no" && "${effective_pw}" != "no" ]]; then
        log_warn "Effective sshd PasswordAuthentication is '${effective_pw:-unknown}' (expected 'no'). Check earlier Include lines in /etc/ssh/sshd_config."
        has_warn=1
    else
        log_ok "Effective sshd PasswordAuthentication verified: ${effective_pw:-${password_auth}}"
    fi

    if (( has_warn == 1 )); then
        set_step_detail "SSH hardened (PasswordAuth kept ON: no SSH key found!)"
        return "${RC_WARN}"
    fi

    set_step_detail "Admin '${ADMIN_USER}' ready; key-only SSH + PermitRootLogin prohibit-password"
    return "${RC_PASS}"
}

main "$@"
