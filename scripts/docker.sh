#!/usr/bin/env bash
# Manage the Yocto build container. The container only provides the build
# tools; all data stays on the host through two bind mounts, so the container
# can be removed/recreated at any time:
#
#   <this repo>      ->  /home/builder/magic-mirror
#   <work dir>       ->  /home/builder/work     (sources/ downloads/ sstate-cache/ build/)
#
# Usage: scripts/docker.sh <command>
#   image            build the builder image from docker/Dockerfile
#   create [DIR]     create the named container; DIR = host work dir to mount
#                    (default: $MIRROR_WORKDIR or ~/yocto/magic-mirror)
#   shell            start the container if needed and open a shell in it
#   run CMD...       run a command inside the container (in the repo dir)
#   bitbake ARGS...  run bitbake inside the container (sources setup-env.sh)
#   info             show the container's host <-> container mounts
#   stop | rm | status
#
# Environment:
#   CONTAINER_NAME   container name            (default: magic-mirror-builder)
#   UBUNTU_VERSION   22.04 (default) or 24.04
#   MACHINE          passed to run/bitbake, overrides MACHINE in local.conf
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UBUNTU_VERSION="${UBUNTU_VERSION:-22.04}"
CONTAINER_NAME="${CONTAINER_NAME:-magic-mirror-builder}"
IMAGE="magic-mirror-builder:${UBUNTU_VERSION}"

# Fixed paths inside the container (bblayers.conf stores them)
C_REPO=/home/builder/magic-mirror
C_WORK=/home/builder/work

usage() { sed -n '2,22p' "$0"; }
die() { echo "error: $*" >&2; exit 1; }

case "${1:-}" in ""|-h|--help|help) usage; exit 0 ;; esac
command -v docker >/dev/null || die "docker is not installed"

exists()  { docker container inspect "${CONTAINER_NAME}" >/dev/null 2>&1; }
running() { [[ "$(docker container inspect -f '{{.State.Running}}' "${CONTAINER_NAME}" 2>/dev/null)" == true ]]; }

# Host path mounted at container path $1
mount_source() {
    docker container inspect -f \
        "{{range .Mounts}}{{if eq .Destination \"$1\"}}{{.Source}}{{end}}{{end}}" \
        "${CONTAINER_NAME}"
}

ensure_running() {
    exists || die "container '${CONTAINER_NAME}' does not exist - run: $0 create [DIR]"
    running || docker start "${CONTAINER_NAME}" >/dev/null
}

EXEC_FLAGS=(-i -w "${C_REPO}")
[[ -t 0 && -t 1 ]] && EXEC_FLAGS+=(-t)
[[ -n "${MACHINE:-}" ]] && EXEC_FLAGS+=(-e "MACHINE=${MACHINE}")

cmd="${1:-}"
[[ $# -gt 0 ]] && shift

case "${cmd}" in
    image)
        [[ "$(id -u)" != 0 ]] || die "run as your normal user, not root"
        docker build \
            --build-arg UBUNTU_VERSION="${UBUNTU_VERSION}" \
            --build-arg USER_UID="$(id -u)" \
            --build-arg USER_GID="$(id -g)" \
            -t "${IMAGE}" \
            "${REPO_ROOT}/docker"
        ;;

    create)
        workdir="${1:-${MIRROR_WORKDIR:-${HOME}/yocto/magic-mirror}}"
        if exists; then
            die "container '${CONTAINER_NAME}' already exists, mounting $(mount_source "${C_WORK}")
       (to change the work dir: $0 rm, then $0 create DIR)"
        fi
        docker image inspect "${IMAGE}" >/dev/null 2>&1 || die "image ${IMAGE} not found - run: $0 image"
        mkdir -p "${workdir}"
        workdir="$(cd "${workdir}" && pwd -P)"
        for p in "${REPO_ROOT}" "${workdir}"; do
            [[ "${p}" != *[[:space:]]* ]] || die "path contains a space, BitBake can't handle it: ${p}"
        done
        docker create -it --init \
            --name "${CONTAINER_NAME}" \
            --hostname "${CONTAINER_NAME}" \
            -v "${REPO_ROOT}:${C_REPO}" \
            -v "${workdir}:${C_WORK}" \
            -e "MIRROR_WORKDIR=${C_WORK}" \
            -w "${C_REPO}" \
            "${IMAGE}" bash >/dev/null
        echo "Created container '${CONTAINER_NAME}'"
        echo "  ${REPO_ROOT}  ->  ${C_REPO}"
        echo "  ${workdir}  ->  ${C_WORK}"
        echo "Next: $0 shell"
        ;;

    shell)
        ensure_running
        docker exec "${EXEC_FLAGS[@]}" "${CONTAINER_NAME}" bash -l
        ;;

    run)
        [[ $# -gt 0 ]] || die "usage: $0 run CMD..."
        ensure_running
        docker exec "${EXEC_FLAGS[@]}" "${CONTAINER_NAME}" "$@"
        ;;

    bitbake)
        ensure_running
        docker exec "${EXEC_FLAGS[@]}" "${CONTAINER_NAME}" \
            bash -c 'source scripts/setup-env.sh >/dev/null && bitbake "$@"' bitbake "$@"
        ;;

    info)
        exists || die "container '${CONTAINER_NAME}' does not exist"
        echo "container: ${CONTAINER_NAME} ($(docker container inspect -f '{{.State.Status}}' "${CONTAINER_NAME}"))"
        echo "repo:      $(mount_source "${C_REPO}")  ->  ${C_REPO}"
        echo "work dir:  $(mount_source "${C_WORK}")  ->  ${C_WORK}"
        ;;

    stop)   exists && docker stop "${CONTAINER_NAME}" >/dev/null; echo "stopped" ;;
    rm)     exists && docker rm -f "${CONTAINER_NAME}" >/dev/null; echo "removed (host data untouched)" ;;
    status) docker ps -a --filter "name=^/${CONTAINER_NAME}$" ;;

    *) usage; exit 2 ;;
esac
