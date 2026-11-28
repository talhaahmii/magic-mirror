#!/usr/bin/env bash
# Write the latest mirror-image to an SD card using bmaptool (falls back to dd).
#
# Usage: [MACHINE=raspberrypi4-64] scripts/flash-sd.sh /dev/sdX [image.wic.bz2]
# Without MACHINE, the board is detected if only one has been built.
set -euo pipefail

if [[ -z "${MIRROR_WORKDIR:-}" ]] && command -v docker >/dev/null; then
    # Use the work dir mounted into the build container, if there is one
    MIRROR_WORKDIR="$(docker container inspect -f \
        '{{range .Mounts}}{{if eq .Destination "/home/builder/work"}}{{.Source}}{{end}}{{end}}' \
        "${CONTAINER_NAME:-magic-mirror-builder}" 2>/dev/null || true)"
fi
MIRROR_WORKDIR="${MIRROR_WORKDIR:-${HOME}/yocto/magic-mirror}"
DEPLOY_ROOT="${MIRROR_WORKDIR}/build/tmp/deploy/images"

dev="${1:-}"
if [[ -z "${dev}" ]]; then
    echo "usage: [MACHINE=<board>] $0 /dev/sdX [image.wic.bz2]" >&2
    lsblk -d -o NAME,SIZE,MODEL,TRAN | grep -Ei 'usb|mmc|NAME' || true
    exit 2
fi

if [[ -z "${MACHINE:-}" && -z "${2:-}" ]]; then
    shopt -s nullglob
    built=("${DEPLOY_ROOT}"/*/mirror-image-*.rootfs.wic.bz2)
    shopt -u nullglob
    machines=()
    for f in "${built[@]}"; do
        m="$(basename "$(dirname "${f}")")"
        [[ " ${machines[*]-} " == *" ${m} "* ]] || machines+=("${m}")
    done
    if (( ${#machines[@]} == 1 )); then
        MACHINE="${machines[0]}"
    elif (( ${#machines[@]} == 0 )); then
        echo "error: no mirror-image found under ${DEPLOY_ROOT}" >&2
        exit 1
    else
        echo "error: images for several boards found (${machines[*]});" \
             "set MACHINE=<board>" >&2
        exit 1
    fi
fi

dev="${1:-}"
img="${2:-${DEPLOY_ROOT}/${MACHINE:-}/mirror-image-${MACHINE:-}.rootfs.wic.bz2}"

[[ -b "${dev}" ]] || { echo "error: ${dev} is not a block device" >&2; exit 1; }
[[ -f "${img}" ]] || { echo "error: image not found: ${img}" >&2; exit 1; }

if [[ "$(lsblk -dno TRAN "${dev}" 2>/dev/null)" != "usb" && "${dev}" != /dev/mmcblk* ]]; then
    echo "error: ${dev} is not a USB/MMC device - refusing to write" >&2
    exit 1
fi

lsblk "${dev}"
read -r -p "ALL DATA ON ${dev} WILL BE ERASED. Type 'yes' to continue: " answer
[[ "${answer}" == "yes" ]] || exit 1

sudo umount "${dev}"?* 2>/dev/null || true

bmap="${img%.bz2}.bmap"
if command -v bmaptool >/dev/null && [[ -f "${bmap}" ]]; then
    sudo bmaptool copy --bmap "${bmap}" "${img}" "${dev}"
else
    bzcat "${img}" | sudo dd of="${dev}" bs=4M conv=fsync status=progress
fi
sync
echo "Done. Insert the card into the Pi and power it on."
