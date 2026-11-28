# Source this file (do not execute it) to initialize BitBake for an existing
# build dir created by scripts/init-build.sh:
#
#   source scripts/setup-env.sh [build-dir]
#
# Build dir defaults to $MIRROR_WORKDIR/build (MIRROR_WORKDIR defaults to
# ~/yocto/magic-mirror). Afterwards you are in the build dir with bitbake on PATH.

if [ -n "${ZSH_VERSION:-}" ]; then
    _mm_script="${(%):-%x}"
else
    _mm_script="${BASH_SOURCE[0]}"
fi

if [ "${_mm_script}" = "$0" ]; then
    echo "error: this script must be sourced: source $0" >&2
    exit 1
fi

MIRROR_REPO="$(cd "$(dirname "${_mm_script}")/.." && pwd)"
MIRROR_WORKDIR="${MIRROR_WORKDIR:-${HOME}/yocto/magic-mirror}"
_mm_poky="${MIRROR_WORKDIR}/sources/poky"
_mm_builddir="${1:-${MIRROR_WORKDIR}/build}"
unset _mm_script

if [ ! -f "${_mm_poky}/oe-init-build-env" ]; then
    echo "error: ${_mm_poky} not found - run scripts/fetch-layers.sh first" >&2
    unset _mm_poky _mm_builddir
    return 1
fi

if [ ! -f "${_mm_builddir}/conf/local.conf" ] || [ ! -f "${_mm_builddir}/conf/bblayers.conf" ]; then
    echo "error: ${_mm_builddir}/conf is not set up - run scripts/init-build.sh first" >&2
    unset _mm_poky _mm_builddir
    return 1
fi

export MIRROR_REPO MIRROR_WORKDIR
export TEMPLATECONF="${MIRROR_REPO}/meta-mirror/conf/templates/mirror"
. "${_mm_poky}/oe-init-build-env" "${_mm_builddir}" > /dev/null || {
    unset _mm_poky _mm_builddir
    return 1
}
unset _mm_poky _mm_builddir

cat <<EOF

Magic Mirror build environment
  repo:    ${MIRROR_REPO}
  build:   $(pwd)
  machine: ${MACHINE:-$(sed -n 's/^MACHINE ??= "\(.*\)"/\1/p' conf/local.conf)}

Common targets:
  bitbake mirror-image                   full SD card image
  bitbake magic-mirror                   just the Qt app
  bitbake -c populate_sdk mirror-image   cross SDK for app development

EOF
