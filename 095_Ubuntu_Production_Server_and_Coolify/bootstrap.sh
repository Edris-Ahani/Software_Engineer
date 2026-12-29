#!/usr/bin/env bash
# ==============================================================================
# Master Automated Orchestrator for Ubuntu Production Server + Coolify Setup
#
# Usage:
#   sudo bash bootstrap.sh
#   sudo NEW_SSH_PORT=2244 bash bootstrap.sh
#   sudo bash bootstrap.sh --ssh-port 2244 --config config/server.env
#   bash bootstrap.sh --dry-run
#   sudo bash bootstrap.sh --only 005,010
#   sudo bash bootstrap.sh --skip 003,009
# ==============================================================================

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

CLI_CONFIG=""
ONLY_STEPS=""
SKIP_STEPS=""
CONTINUE_ON_ERROR="true"

usage() {
    cat <<'EOF'
Ubuntu Production Server + Coolify Bootstrap Orchestrator

Usage:
  sudo bash bootstrap.sh [options]

Options:
  --config <path>        Path to environment config file (default: config/server.env)
  --ssh-port <port>      Override NEW_SSH_PORT (applied post-install without disconnecting)
  --only <ids>           Comma-separated step numbers to run (e.g., 001,005,010)
  --skip <ids>           Comma-separated step numbers to skip (e.g., 003,009)
  --dry-run              Preview every command without modifying the system
  --stop-on-error        Stop immediately on the first failed module (default: continue & report all)
  -h, --help             Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --config)
            [[ $# -lt 2 ]] && { echo "Missing value for --config" >&2; exit 1; }
            CLI_CONFIG="$2"
            shift 2
            ;;
        --ssh-port)
            [[ $# -lt 2 ]] && { echo "Missing value for --ssh-port" >&2; exit 1; }
            export NEW_SSH_PORT="$2"
            shift 2
            ;;
        --only)
            [[ $# -lt 2 ]] && { echo "Missing value for --only" >&2; exit 1; }
            ONLY_STEPS="$2"
            shift 2
            ;;
        --skip)
            [[ $# -lt 2 ]] && { echo "Missing value for --skip" >&2; exit 1; }
            SKIP_STEPS="$2"
            shift 2
            ;;
        --dry-run)
            export DRY_RUN="true"
            shift
            ;;
        --stop-on-error)
            CONTINUE_ON_ERROR="false"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage
            exit 1
            ;;
    esac
done

init_logging
load_config "${CLI_CONFIG}"

# Ordered pipeline executed automatically by bootstrap.sh.
# Note: 012_lockdown_after_domain.sh is intentionally run manually AFTER HTTPS domain setup.
PIPELINE=(
    "001|preflight_check|scripts/001_preflight_check.sh"
    "002|system_base|scripts/002_system_base.sh"
    "003|swap_and_journald|scripts/003_swap_and_journald.sh"
    "004|kernel_sysctl|scripts/004_kernel_sysctl.sh"
    "005|user_and_ssh_hardening|scripts/005_user_and_ssh_hardening.sh"
    "006|firewall_ufw|scripts/006_firewall_ufw.sh"
    "007|fail2ban_setup|scripts/007_fail2ban_setup.sh"
    "008|docker_setup|scripts/008_docker_setup.sh"
    "009|install_coolify|scripts/009_install_coolify.sh"
    "010|change_ssh_port|scripts/010_change_ssh_port.sh"
    "011|post_install_audit|scripts/011_post_install_audit.sh"
)

REPORT_IDS=()
REPORT_NAMES=()
REPORT_STATUSES=()
REPORT_DURATIONS=()
REPORT_DETAILS=()

list_contains() {
    local csv="$1"
    local needle="$2"
    [[ ",${csv}," == *",${needle},"* ]]
}

log_section "Starting Ubuntu Production Server + Coolify Setup"
log_info "Dry-Run Mode     : ${DRY_RUN}"
log_info "Config Source    : ${CONFIG_FILE_LOADED:-defaults}"
log_info "Current SSH Port : ${CURRENT_SSH_PORT}"
log_info "Target SSH Port  : ${NEW_SSH_PORT}"
log_info "Install Coolify  : ${INSTALL_COOLIFY}"
log_info "Log File         : ${LOG_FILE}"

OVERALL_RC=0

for entry in "${PIPELINE[@]}"; do
    IFS='|' read -r step_id step_name rel_script <<< "${entry}"
    abs_script="${SCRIPT_DIR}/${rel_script}"

    if [[ -n "${ONLY_STEPS}" ]] && ! list_contains "${ONLY_STEPS}" "${step_id}"; then
        REPORT_IDS+=("${step_id}")
        REPORT_NAMES+=("${step_name}")
        REPORT_STATUSES+=("SKIP")
        REPORT_DURATIONS+=("0")
        REPORT_DETAILS+=("Not in --only filter")
        continue
    fi

    if [[ -n "${SKIP_STEPS}" ]] && list_contains "${SKIP_STEPS}" "${step_id}"; then
        REPORT_IDS+=("${step_id}")
        REPORT_NAMES+=("${step_name}")
        REPORT_STATUSES+=("SKIP")
        REPORT_DURATIONS+=("0")
        REPORT_DETAILS+=("Excluded via --skip")
        continue
    fi

    if [[ ! -f "${abs_script}" ]]; then
        REPORT_IDS+=("${step_id}")
        REPORT_NAMES+=("${step_name}")
        REPORT_STATUSES+=("FAIL")
        REPORT_DURATIONS+=("0")
        REPORT_DETAILS+=("Script missing: ${rel_script}")
        OVERALL_RC=1
        [[ "${CONTINUE_ON_ERROR}" == "false" ]] && break
        continue
    fi

    log_section "Step ${step_id}: ${step_name}"
    start_ts="$(date +%s)"
    detail_tmp="$(mktemp)"
    status="PASS"
    rc=0

    # Run each modular script in a clean subshell so one failure cannot crash the report.
    set +e
    STEP_DETAIL_FILE="${detail_tmp}" CONFIG_FILE="${CONFIG_FILE_LOADED:-}" LOG_FILE="${LOG_FILE}" DRY_RUN="${DRY_RUN}" \
        bash "${abs_script}"
    rc=$?
    set -e

    end_ts="$(date +%s)"
    elapsed=$((end_ts - start_ts))
    detail="$(tr '\r\n' ' ' < "${detail_tmp}" | sed 's/[[:space:]]\+/ /g; s/^ //; s/ $//')"
    rm -f "${detail_tmp}"

    case "${rc}" in
        "${RC_PASS}")
            status="PASS"
            [[ -z "${detail}" ]] && detail="Completed successfully"
            log_ok "Step ${step_id} (${step_name}) -> PASS (${elapsed}s): ${detail}"
            ;;
        "${RC_WARN}")
            status="WARN"
            [[ -z "${detail}" ]] && detail="Completed with warning (see log)"
            log_warn "Step ${step_id} (${step_name}) -> WARN (${elapsed}s): ${detail}"
            ;;
        "${RC_SKIP}")
            status="SKIP"
            [[ -z "${detail}" ]] && detail="Skipped"
            log_info "Step ${step_id} (${step_name}) -> SKIP (${elapsed}s): ${detail}"
            ;;
        *)
            status="FAIL"
            [[ -z "${detail}" ]] && detail="Exited with code ${rc} (check ${LOG_FILE})"
            log_error "Step ${step_id} (${step_name}) -> FAIL (${elapsed}s): ${detail}"
            OVERALL_RC=1
            ;;
    esac

    REPORT_IDS+=("${step_id}")
    REPORT_NAMES+=("${step_name}")
    REPORT_STATUSES+=("${status}")
    REPORT_DURATIONS+=("${elapsed}")
    REPORT_DETAILS+=("${detail}")

    if [[ "${status}" == "FAIL" ]] && [[ "${CONTINUE_ON_ERROR}" == "false" ]]; then
        log_error "Stopping early because --stop-on-error was set."
        break
    fi

    # Preflight failure (e.g. non-root or unsupported OS) should abort remaining live steps.
    if [[ "${step_id}" == "001" ]] && [[ "${status}" == "FAIL" ]] && [[ "${DRY_RUN}" != "true" ]]; then
        log_error "Preflight checks failed; aborting remaining steps to protect the host."
        break
    fi
done

print_final_report REPORT_IDS REPORT_NAMES REPORT_STATUSES REPORT_DURATIONS REPORT_DETAILS
exit "${OVERALL_RC}"
