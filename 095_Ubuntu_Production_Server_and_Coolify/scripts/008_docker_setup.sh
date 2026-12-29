#!/usr/bin/env bash
# ==============================================================================
# Step 008: Official Docker Engine Installation & Container Log Rotation
# Prevents unbounded container logs from filling the root disk in production.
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
    local daemon_json="/etc/docker/daemon.json"

    if [[ "${DRY_RUN}" == "true" ]]; then
        log_info "[DRY-RUN] Would install official Docker Engine from download.docker.com if missing."
        log_info "[DRY-RUN] Would write ${daemon_json} with json-file rotation (max-size=${DOCKER_LOG_MAX_SIZE}, max-file=${DOCKER_LOG_MAX_FILE}) and live-restore=true."
        log_info "[DRY-RUN] Would add '${ADMIN_USER}' to docker group and enable docker.service."
        set_step_detail "Dry-run Docker Engine + log rotation planned"
        return "${RC_PASS}"
    fi

    # 1. Install Docker Engine from the official Docker APT repository if missing.
    if command -v docker >/dev/null 2>&1; then
        log_info "Docker is already installed: $(docker --version)"
    else
        log_info "Installing official Docker Engine for Ubuntu..."
        install -m 0755 -d /etc/apt/keyrings
        curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
        chmod a+r /etc/apt/keyrings/docker.asc

        local codename arch
        # shellcheck disable=SC1091
        source /etc/os-release
        codename="${VERSION_CODENAME}"
        arch="$(dpkg --print-architecture)"

        printf "deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu %s stable\n" \
            "${arch}" "${codename}" > /etc/apt/sources.list.d/docker.list

        run_cmd apt-get update -y
        run_cmd apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
        log_ok "Docker Engine installed: $(docker --version)"
    fi

    # 2. Configure safe container log rotation + live-restore in /etc/docker/daemon.json.
    mkdir -p /etc/docker
    backup_file "${daemon_json}"

    local desired_json
    desired_json="$(cat <<EOF
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "${DOCKER_LOG_MAX_SIZE}",
    "max-file": "${DOCKER_LOG_MAX_FILE}"
  },
  "live-restore": true
}
EOF
)"

    if [[ -f "${daemon_json}" ]] && command -v jq >/dev/null 2>&1 && jq empty "${daemon_json}" >/dev/null 2>&1; then
        # Preserve any pre-existing custom daemon.json keys while setting log rotation and live-restore.
        jq --arg max_size "${DOCKER_LOG_MAX_SIZE}" --arg max_file "${DOCKER_LOG_MAX_FILE}" '
            .["log-driver"] = "json-file" |
            .["log-opts"] = ((.["log-opts"] // {}) + {"max-size": $max_size, "max-file": $max_file}) |
            .["live-restore"] = true
        ' "${daemon_json}" > "${daemon_json}.tmp"
        mv "${daemon_json}.tmp" "${daemon_json}"
    else
        printf "%s\n" "${desired_json}" > "${daemon_json}"
    fi

    # 3. Grant docker CLI access to ADMIN_USER if it exists.
    if [[ -n "${ADMIN_USER}" && "${ADMIN_USER}" != "root" ]] && id "${ADMIN_USER}" >/dev/null 2>&1; then
        usermod -aG docker "${ADMIN_USER}"
        log_info "Added '${ADMIN_USER}' to the docker group."
    fi

    systemctl enable docker >> "${LOG_FILE}" 2>&1
    systemctl restart docker >> "${LOG_FILE}" 2>&1

    if ! docker info >/dev/null 2>&1; then
        log_error "Docker daemon failed to respond after restart."
        set_step_detail "Docker daemon not healthy after restart"
        return "${RC_FAIL}"
    fi

    local ver
    ver="$(docker --version | awk '{print $3}' | tr -d ',')"
    log_ok "Docker ${ver} active with log rotation (${DOCKER_LOG_MAX_SIZE} x ${DOCKER_LOG_MAX_FILE})."
    set_step_detail "Docker ${ver} active, logs capped (${DOCKER_LOG_MAX_SIZE} x ${DOCKER_LOG_MAX_FILE})"
    return "${RC_PASS}"
}

main "$@"
