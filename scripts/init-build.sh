#!/usr/bin/env bash
# Create the BitBake build directory's conf/ from the meta-mirror templates.
#
# Usage:
#   scripts/init-build.sh [--force] [build-dir]
#
#   build-dir   default: $MIRROR_WORKDIR/build (~/yocto/magic-mirror/build)
#   --force     overwrite existing local.conf/bblayers.conf (old ones kept as *.bak)
#   MACHINE=... sets the default MACHINE written into the new local.conf
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MIRROR_WORKDIR="${MIRROR_WORKDIR:-${HOME}/yocto/magic-mirror}"
POKY="${MIRROR_WORKDIR}/sources/poky"
TEMPLATES="${REPO_ROOT}/meta-mirror/conf/templates/mirror"

force=0
builddir=""
for arg in "$@"; do
    case "${arg}" in
        --force) force=1 ;;
        -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
        -*) echo "error: unknown option ${arg}" >&2; exit 2 ;;
        *) builddir="${arg}" ;;
    esac
done
builddir="${builddir:-${MIRROR_WORKDIR}/build}"
conf="${builddir}/conf"

[[ -f "${POKY}/oe-init-build-env" ]] || {
    echo "error: ${POKY} not found - run scripts/fetch-layers.sh first" >&2
    exit 1
}

# BBLAYERS is a space-separated list: layer paths must not contain spaces
for p in "${REPO_ROOT}" "${MIRROR_WORKDIR}" "${builddir}"; do
    [[ "${p}" != *[[:space:]]* ]] || {
        echo "error: path contains a space, BitBake can't handle it: ${p}" >&2
        exit 1
    }
done

mkdir -p "${conf}"

# install_conf <template> <dest> : copy unless dest exists (or --force)
install_conf() {
    local src="$1" dest="$2"
    if [[ -f "${dest}" ]]; then
        if (( ! force )); then
            echo "keep     ${dest} (exists; use --force to regenerate)"
            return 1
        fi
        cp "${dest}" "${dest}.bak"
    fi
    cp "${src}" "${dest}"
    echo "created  ${dest}"
}

if install_conf "${TEMPLATES}/local.conf.sample" "${conf}/local.conf"; then
    if [[ -n "${MACHINE:-}" ]]; then
        sed -i "s|^MACHINE ??= .*|MACHINE ??= \"${MACHINE}\"|" "${conf}/local.conf"
    fi
fi

if install_conf "${TEMPLATES}/bblayers.conf.sample" "${conf}/bblayers.conf"; then
    sed -i -e "s|##OEROOT##|${POKY}|g" \
           -e "s|##MIRRORLAYER##|${REPO_ROOT}/meta-mirror|g" "${conf}/bblayers.conf"
fi

cp "${TEMPLATES}/conf-notes.txt" "${conf}/conf-notes.txt"
# Lets oe-init-build-env validate/reuse our template set
echo "${TEMPLATES}" > "${conf}/templateconf.cfg"

# Every layer referenced by bblayers.conf must exist
missing=0
while read -r layer; do
    layer="$(realpath -m "${layer}")"
    if [[ ! -f "${layer}/conf/layer.conf" ]]; then
        echo "error: layer missing: ${layer}" >&2
        missing=1
    fi
done < <(sed -n 's|^[[:space:]]*\(/[^[:space:]]*\)[[:space:]]*\\\?$|\1|p' "${conf}/bblayers.conf")
(( ! missing )) || exit 1

echo
echo "Build dir ready: ${builddir}"
echo "  machine: $(sed -n 's/^MACHINE ??= "\(.*\)"/\1/p' "${conf}/local.conf")"
echo "Edit ${conf}/local.conf (Wi-Fi, timezone, rotation), then:"
echo "  source scripts/setup-env.sh && bitbake mirror-image"
