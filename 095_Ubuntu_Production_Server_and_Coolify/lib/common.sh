#!/usr/bin/env bash
# ==============================================================================
# Shared helper library for Ubuntu Production Server + Coolify scripts.
# Sourced by bootstrap.sh and every modular script in scripts/.
# ==============================================================================

if [[ -n "${_COMMON_SH_LOADED:-}" ]]; then
    return 0
fi
readonly _COMMON_SH_LOADED=1

# Exit code contract shared across all modular scripts:
#   0 -> PASS (completed cleanly)
#   2 -> WARN (completed with a non-fatal warning that requires user attention)
#   3 -> SKIP (intentionally skipped or already configured)
#   1 (or any other non-zero) -> FAIL (fatal error in module)
readonly RC_PASS=0
readonly RC_FAIL=1
readonly RC_WARN=2
readonly RC_SKIP=3

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_ENV_FILE="${PROJECT_ROOT}/config/server.env"
EXAMPLE_ENV_FILE="${PROJECT_ROOT}/config/server.env.example"
BACKUP_DIR="/var/backups/ubuntu-coolify-setup"

DRY_RUN="${DRY_RUN:-false}"
LOG_FILE="${LOG_FILE:-}"
STEP_DETAIL_FILE="${STEP_DETAIL_FILE:-}"

# Enable ANSI colors only when writing to an interactive terminal.
if [[ -t 1 ]] && [[ -z "${NO_COLOR:-}" ]]; then
    C_RESET='\033[0m'
    C_BOLD='\033[1m'
    C_RED='\033[0;31m'
    C_GREEN='\033[0;32m'
    C_YELLOW='\033[1;33m'
    C_BLUE='\033[0;34m'
    C_CYAN='\033[0;36m'
    C_GRAY='\033[0;90m'
else
    C_RESET=''
    C_BOLD=''
    C_RED=''
    C_GREEN=''
    C_YELLOW=''
    C_BLUE=''
    C_CYAN=''
    C_GRAY=''
fi

# ------------------------------------------------------------------------------
# Logging helpers
# ------------------------------------------------------------------------------
init_logging() {
    local ts
    ts="$(date '+%Y%m%d-%H%M%S')"
    if [[ -z "${LOG_FILE}" ]]; then
        if [[ "${DRY_RUN}" == "true" ]] || [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
            LOG_FILE="/tmp/ubuntu-coolify-setup-${ts}.log"
        else
            mkdir -p /var/log
            LOG_FILE="/var/log/ubuntu-coolify-setup-${ts}.log"
        fi
    fi
    touch "${LOG_FILE}" 2>/dev/null || LOG_FILE="/tmp/ubuntu-coolify-setup-${ts}.log"
    export LOG_FILE
}

_log_write() {
    local level="$1"
    local color="$2"
    shift 2
    local msg="$*"
    local ts
    ts="$(date '+%Y-%m-%d %H:%M:%S')"
    printf "%b[%s] [%-5s]%b %s\n" "${color}" "${ts}" "${level}" "${C_RESET}" "${msg}"
    if [[ -n "${LOG_FILE}" ]]; then
        printf "[%s] [%-5s] %s\n" "${ts}" "${level}" "${msg}" >> "${LOG_FILE}" 2>/dev/null || true
    fi
}

log_info()  { _log_write "INFO"  "${C_CYAN}"   "$*"; }
log_ok()    { _log_write "PASS"  "${C_GREEN}"  "$*"; }
log_warn()  { _log_write "WARN"  "${C_YELLOW}" "$*"; }
log_error() { _log_write "ERROR" "${C_RED}"    "$*" >&2; }

log_section() {
    local title="$1"
    printf "\n%b==============================================================================%b\n" "${C_BLUE}${C_BOLD}" "${C_RESET}"
    printf "%b  %s%b\n" "${C_BLUE}${C_BOLD}" "${title}" "${C_RESET}"
    printf "%b==============================================================================%b\n" "${C_BLUE}${C_BOLD}" "${C_RESET}"
    if [[ -n "${LOG_FILE}" ]]; then
        printf "\n=== %s ===\n" "${title}" >> "${LOG_FILE}" 2>/dev/null || true
    fi
}

# Store a concise one-line status summary for bootstrap's final terminal report.
set_step_detail() {
    local detail="$*"
    if [[ -n "${STEP_DETAIL_FILE}" ]]; then
        printf "%s\n" "${detail}" > "${STEP_DETAIL_FILE}"
    fi
}

# ------------------------------------------------------------------------------
# Configuration loader (CLI environment variables ALWAYS take precedence)
# ------------------------------------------------------------------------------
load_config() {
    local requested_file="${1:-${CONFIG_FILE:-}}"
    local chosen_file=""

    if [[ -n "${requested_file}" ]]; then
        if [[ ! -f "${requested_file}" ]]; then
            log_error "Specified config file not found: ${requested_file}"
            return 1
        fi
        chosen_file="${requested_file}"
    elif [[ -f "${DEFAULT_ENV_FILE}" ]]; then
        chosen_file="${DEFAULT_ENV_FILE}"
    elif [[ -f "${EXAMPLE_ENV_FILE}" ]]; then
        chosen_file="${EXAMPLE_ENV_FILE}"
        log_warn "config/server.env not found; using defaults from config/server.env.example"
    fi

    if [[ -n "${chosen_file}" ]]; then
        local line key val
        while IFS= read -r line || [[ -n "${line}" ]]; do
            line="${line%$'\r'}"
            [[ -z "${line}" || "${line}" =~ ^[[:space:]]*# ]] && continue
            if [[ "${line}" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]]; then
                key="${BASH_REMATCH[1]}"
                val="${BASH_REMATCH[2]}"
                # Trim matching surrounding double or single quotes.
                if [[ "${val}" =~ ^\"(.*)\"$ ]]; then
                    val="${BASH_REMATCH[1]}"
                elif [[ "${val}" =~ ^\'(.*)\'$ ]]; then
                    val="${BASH_REMATCH[1]}"
                fi
                # Respect any value already passed via CLI environment variable.
                if [[ -z "${!key+x}" ]]; then
                    printf -v "${key}" '%s' "${val}"
                    export "${key}"
                fi
            fi
        done < "${chosen_file}"
        CONFIG_FILE_LOADED="${chosen_file}"
        export CONFIG_FILE_LOADED
    fi

    # Safe fallback defaults if a key is omitted from the env file.
    export ADMIN_USER="${ADMIN_USER:-deploy}"
    export ADMIN_SSH_PUBLIC_KEY="${ADMIN_SSH_PUBLIC_KEY:-}"
    export CURRENT_SSH_PORT="${CURRENT_SSH_PORT:-22}"
    export NEW_SSH_PORT="${NEW_SSH_PORT:-2222}"
    export SSH_CLOSE_OLD_PORT_IN_UFW="${SSH_CLOSE_OLD_PORT_IN_UFW:-false}"
    export TIMEZONE="${TIMEZONE:-UTC}"
    export ENABLE_UNATTENDED_UPGRADES="${ENABLE_UNATTENDED_UPGRADES:-true}"
    export SWAP_SIZE_GB="${SWAP_SIZE_GB:-2}"
    export SWAP_SWAPPINESS="${SWAP_SWAPPINESS:-10}"
    export JOURNAL_MAX_SIZE="${JOURNAL_MAX_SIZE:-200M}"
    export ENABLE_BBR="${ENABLE_BBR:-true}"
    export FAIL2BAN_MAXRETRY="${FAIL2BAN_MAXRETRY:-5}"
    export FAIL2BAN_FINDTIME="${FAIL2BAN_FINDTIME:-10m}"
    export FAIL2BAN_BANTIME="${FAIL2BAN_BANTIME:-1h}"
    export DOCKER_LOG_MAX_SIZE="${DOCKER_LOG_MAX_SIZE:-10m}"
    export DOCKER_LOG_MAX_FILE="${DOCKER_LOG_MAX_FILE:-3}"
    export INSTALL_COOLIFY="${INSTALL_COOLIFY:-true}"
    export COOLIFY_INSTALL_URL="${COOLIFY_INSTALL_URL:-https://cdn.coollabs.io/coolify/install.sh}"
    export OPEN_COOLIFY_INITIAL_PORTS="${OPEN_COOLIFY_INITIAL_PORTS:-true}"
}

# ------------------------------------------------------------------------------
# Execution & backup helpers
# ------------------------------------------------------------------------------
require_root() {
    if [[ "${DRY_RUN}" == "true" ]]; then
        return 0
    fi
    if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
        log_error "This script must be run as root (use: sudo bash ...)."
        set_step_detail "Root privileges required"
        return 1
    fi
    return 0
}

run_cmd() {
    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] $*"
        return 0
    fi
    log_info "Running: $*"
    if [[ -n "${LOG_FILE}" ]]; then
        "$@" >> "${LOG_FILE}" 2>&1
    else
        "$@"
    fi
}

backup_file() {
    local target="$1"
    if [[ ! -f "${target}" ]]; then
        return 0
    fi
    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would back up ${target} to ${BACKUP_DIR}"
        return 0
    fi
    mkdir -p "${BACKUP_DIR}"
    local safe_name ts dest
    safe_name="$(printf '%s' "${target}" | tr '/' '_')"
    ts="$(date '+%Y%m%d-%H%M%S')"
    dest="${BACKUP_DIR}/${safe_name}.${ts}.bak"
    cp -a "${target}" "${dest}"
    log_info "Backed up ${target} -> ${dest}"
}

# ------------------------------------------------------------------------------
# Port & SSH helpers (Ubuntu 22.04 ssh.service + Ubuntu 24.04 ssh.socket aware)
# ------------------------------------------------------------------------------
validate_port_number() {
    local port="$1"
    if ! [[ "${port}" =~ ^[0-9]+$ ]]; then
        return 1
    fi
    if (( port < 1 || port > 65535 )); then
        return 1
    fi
    return 0
}

is_reserved_coolify_port() {
    local port="$1"
    case "${port}" in
        80|443|8000|6001|6002)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

detect_ssh_mode() {
    # Ubuntu 24.04 LTS uses systemd socket activation (ssh.socket) by default.
    if command -v systemctl >/dev/null 2>&1; then
        if systemctl is-active --quiet ssh.socket 2>/dev/null || systemctl is-enabled --quiet ssh.socket 2>/dev/null; then
            printf "socket"
            return 0
        fi
    fi
    printf "service"
}

detect_ssh_service_name() {
    if systemctl list-unit-files ssh.service 2>/dev/null | grep -q '^ssh\.service'; then
        printf "ssh"
    else
        printf "sshd"
    fi
}

detect_primary_ip() {
    local ip=""
    if command -v hostname >/dev/null 2>&1; then
        ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
    fi
    if [[ -z "${ip}" ]]; then
        ip="<SERVER_IP>"
    fi
    printf "%s" "${ip}"
}

has_valid_authorized_key() {
    local key_file="$1"
    if [[ -f "${key_file}" ]] && grep -Eq '^(ssh-(rsa|ed25519|dss)|ecdsa-sha2-nistp(256|384|521)|sk-(ssh-ed25519|ecdsa-sha2-nistp256)@openssh\.com)[[:space:]]+' "${key_file}"; then
        return 0
    fi
    return 1
}

# Reload SSH safely WITHOUT terminating existing active SSH TCP sessions.
reload_ssh_safely() {
    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would validate sshd -t and reload SSH daemon/socket"
        return 0
    fi

    # Always validate sshd configuration syntax before touching the live daemon.
    if ! sshd -t; then
        log_error "sshd -t configuration validation FAILED. Refusing to reload SSH."
        return 1
    fi

    local mode svc
    mode="$(detect_ssh_mode)"
    svc="$(detect_ssh_service_name)"

    if [[ "${mode}" == "socket" ]]; then
        log_info "Ubuntu systemd ssh.socket detected; refreshing socket and service cleanly (existing SSH sessions stay alive)."
        systemctl daemon-reload
        # On Ubuntu 24.04 (Accept=no), an already-running ssh.service holds the old socket FDs.
        # Stopping the master listener (KillMode=process preserves active SSH user sessions)
        # before restarting ssh.socket forces systemd to bind the updated ListenStream ports
        # and hand fresh socket FDs to ssh.service on the next connection.
        systemctl stop "${svc}.service" 2>/dev/null || true
        if ! systemctl restart ssh.socket; then
            log_warn "ssh.socket restart failed; switching cleanly to classic ${svc}.service mode..."
            systemctl disable --now ssh.socket 2>/dev/null || true
            rm -f /etc/systemd/system/ssh.socket.d/override.conf
            systemctl daemon-reload
            systemctl enable --now "${svc}.service"
            systemctl restart "${svc}.service"
        fi
    else
        log_info "Traditional ${svc}.service detected; restarting ${svc} (existing SSH sessions stay alive)."
        systemctl restart "${svc}" 2>/dev/null || systemctl reload "${svc}"
    fi
}

# Verify that a local TCP port is listening AND responds with an SSH-2.0 banner.
verify_ssh_port_banner() {
    local port="$1"
    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would verify TCP listener and SSH-2.0 banner on 127.0.0.1:${port}"
        return 0
    fi

    local attempt
    for attempt in 1 2 3 4 5; do
        if ss -tln 2>/dev/null | grep -Eq "[:.]${port}[[:space:]]"; then
            local banner=""
            # Read the first SSH protocol banner line directly over TCP without authentication.
            banner="$(bash -c "exec 3<>/dev/tcp/127.0.0.1/${port} && IFS= read -r -t 3 -u 3 line && printf '%s' \"\$line\"" 2>/dev/null || true)"
            if [[ "${banner}" == SSH-* ]]; then
                log_ok "Verified SSH listener and banner on 127.0.0.1:${port} (${banner%%$'\r'*})"
                return 0
            fi
        fi
        sleep 1
    done

    log_error "Port ${port} did not answer with a valid SSH banner on 127.0.0.1:${port}."
    if [[ -n "${LOG_FILE}" ]]; then
        {
            printf "Diagnostic ss -tlnp (ssh/systemd):\n"
            ss -tlnp 2>/dev/null | grep -E '(sshd|systemd|:'"${port}"')' || true
        } >> "${LOG_FILE}" 2>&1
    fi
    return 1
}

# ------------------------------------------------------------------------------
# Final Terminal Summary Report Renderer
# ------------------------------------------------------------------------------
print_final_report() {
    local -n _ids=$1
    local -n _names=$2
    local -n _statuses=$3
    local -n _durations=$4
    local -n _details=$5

    local pass_count=0 warn_count=0 skip_count=0 fail_count=0
    local i status color

    printf "\n"
    printf "%b====================================================================================================%b\n" "${C_BOLD}${C_CYAN}" "${C_RESET}"
    printf "%b  UBUNTU PRODUCTION SERVER + COOLIFY — FINAL EXECUTION REPORT%b\n" "${C_BOLD}${C_CYAN}" "${C_RESET}"
    printf "%b====================================================================================================%b\n" "${C_BOLD}${C_CYAN}" "${C_RESET}"
    printf "  %-4s | %-30s | %-6s | %-6s | %s\n" "Step" "Module" "Status" "Time" "Details"
    printf "  -----+--------------------------------+--------+--------+-----------------------------------------\n"

    for i in "${!_ids[@]}"; do
        status="${_statuses[$i]}"
        case "${status}" in
            PASS) color="${C_GREEN}";  pass_count=$((pass_count + 1)) ;;
            WARN) color="${C_YELLOW}"; warn_count=$((warn_count + 1)) ;;
            SKIP) color="${C_GRAY}";   skip_count=$((skip_count + 1)) ;;
            *)    color="${C_RED}";    fail_count=$((fail_count + 1)) ;;
        esac
        printf "  %-4s | %-30s | %b%-6s%b | %5ss | %s\n" \
            "${_ids[$i]}" "${_names[$i]}" "${color}" "${status}" "${C_RESET}" "${_durations[$i]}" "${_details[$i]}"
    done

    printf "%b----------------------------------------------------------------------------------------------------%b\n" "${C_CYAN}" "${C_RESET}"
    printf "  Summary: %bPASS=%d%b  %bWARN=%d%b  %bSKIP=%d%b  %bFAIL=%d%b\n" \
        "${C_GREEN}" "${pass_count}" "${C_RESET}" \
        "${C_YELLOW}" "${warn_count}" "${C_RESET}" \
        "${C_GRAY}" "${skip_count}" "${C_RESET}" \
        "${C_RED}" "${fail_count}" "${C_RESET}"
    printf "  Full Log File : %s\n" "${LOG_FILE}"
    printf "  Config Source : %s\n" "${CONFIG_FILE_LOADED:-built-in defaults}"
    if [[ "${DRY_RUN}" == "true" ]]; then
        printf "  Mode          : %bDRY-RUN (no system changes were made)%b\n" "${C_YELLOW}" "${C_RESET}"
    fi

    if (( fail_count > 0 )); then
        printf "\n  %b[ACTION REQUIRED — FAILED MODULES]%b\n" "${C_RED}${C_BOLD}" "${C_RESET}"
        for i in "${!_ids[@]}"; do
            if [[ "${_statuses[$i]}" == "FAIL" ]]; then
                printf "   - Step %s (%s): %s\n" "${_ids[$i]}" "${_names[$i]}" "${_details[$i]}"
            fi
        done
        printf "   Inspect full details in: %s\n" "${LOG_FILE}"
    fi

    local server_ip
    server_ip="$(detect_primary_ip)"

    printf "\n  %b[NEXT STEPS]%b\n" "${C_BOLD}${C_BLUE}" "${C_RESET}"
    if [[ "${INSTALL_COOLIFY}" == "true" ]]; then
        printf "   1. Open Coolify Dashboard : http://%s:8000\n" "${server_ip}"
    fi
    if [[ "${NEW_SSH_PORT}" != "${CURRENT_SSH_PORT}" ]]; then
        printf "   2. Keep THIS terminal open and test SSH in a NEW terminal:\n"
        printf "        ssh -p %s %s@%s\n" "${NEW_SSH_PORT}" "${ADMIN_USER:-root}" "${server_ip}"
        printf "   3. Update Coolify localhost SSH port:\n"
        printf "        Coolify UI -> Servers -> localhost -> General -> SSH Port = %s -> Save -> Validate Server\n" "${NEW_SSH_PORT}"
        if [[ "${SSH_CLOSE_OLD_PORT_IN_UFW}" != "true" ]]; then
            printf "   4. After verifying step 2 and 3, close old SSH port %s in UFW:\n" "${CURRENT_SSH_PORT}"
            printf "        sudo ufw delete allow %s/tcp\n" "${CURRENT_SSH_PORT}"
        fi
    fi
    printf "   5. After configuring your HTTPS domain in Coolify, lock down initial IP ports (8000/6001/6002):\n"
    printf "        sudo bash scripts/012_lockdown_after_domain.sh\n"
    printf "%b====================================================================================================%b\n\n" "${C_BOLD}${C_CYAN}" "${C_RESET}"
}
