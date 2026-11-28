#!/usr/bin/env bash
# Clone/update the vendor layers listed in manifest.xml into
# $MIRROR_WORKDIR/sources (default: ~/yocto/magic-mirror/sources).
#
# Usage:
#   scripts/fetch-layers.sh [manifest.xml]     clone missing layers, update existing ones
#   scripts/fetch-layers.sh --print-lock       print the manifest pinned to the current SHAs
#                                              (redirect to a NEW file, e.g. manifest-lock.xml)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MIRROR_WORKDIR="${MIRROR_WORKDIR:-${HOME}/yocto/magic-mirror}"
LAYERS_DIR="${MIRROR_WORKDIR}/sources"

mode=list
manifest="${REPO_ROOT}/manifest.xml"
for arg in "$@"; do
    case "${arg}" in
        --print-lock) mode=lock ;;
        -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
        -*) echo "error: unknown option ${arg}" >&2; exit 2 ;;
        *) manifest="${arg}" ;;
    esac
done

command -v python3 >/dev/null || { echo "error: python3 is required" >&2; exit 1; }
[[ -f "${manifest}" ]] || { echo "error: manifest not found: ${manifest}" >&2; exit 1; }

# list: one "path|url|branch|sha" line per project (branch or sha may be empty)
# lock: the manifest rewritten with revision=<HEAD sha> upstream=<branch>
manifest_tool() {
    python3 - "$1" "${manifest}" "${LAYERS_DIR}" <<'PY'
import re, subprocess, sys
import xml.etree.ElementTree as ET

mode, path, layers_dir = sys.argv[1:4]
tree = ET.parse(path, ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
root = tree.getroot()

remotes = {r.get("name"): r.get("fetch").rstrip("/") for r in root.iter("remote")}
default = root.find("default")
d_remote = default.get("remote") if default is not None else None
d_rev = default.get("revision") if default is not None else None

for p in root.iter("project"):
    name = p.get("name")
    remote = p.get("remote", d_remote)
    if remote not in remotes:
        sys.exit(f"manifest: project {name}: unknown remote {remote!r}")
    url = f"{remotes[remote]}/{name}"
    dest = p.get("path", name)
    rev = p.get("revision", d_rev)
    if not rev:
        sys.exit(f"manifest: project {name}: no revision")
    if re.fullmatch(r"[0-9a-f]{40}", rev):
        branch, sha = p.get("upstream", ""), rev
    else:
        branch, sha = rev, ""

    if mode == "list":
        print("|".join([dest, url, branch, sha]))
        continue

    try:
        head = subprocess.check_output(
            ["git", "-C", f"{layers_dir}/{dest}", "rev-parse", "HEAD"], text=True).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        sys.exit(f"lock: {dest} is not fetched - run scripts/fetch-layers.sh first")
    p.set("revision", head)
    if branch:
        p.set("upstream", branch)

if mode == "lock":
    sys.stdout.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    tree.write(sys.stdout, encoding="unicode")
    sys.stdout.write("\n")
PY
}

if [[ "${mode}" == lock ]]; then
    manifest_tool lock
    exit 0
fi

entries="$(manifest_tool list | tr -d '\r')"
mkdir -p "${LAYERS_DIR}"

while IFS='|' read -r path url branch sha; do
    dir="${LAYERS_DIR}/${path}"
    if [[ ! -d "${dir}/.git" ]]; then
        echo ">>> Cloning ${path} (${branch:-${sha}})"
        git clone ${branch:+--branch "${branch}"} "${url}" "${dir}"
    else
        echo ">>> Updating ${path} (${branch:-${sha}})"
        git -C "${dir}" fetch --prune origin
        if [[ -n "${branch}" ]]; then
            git -C "${dir}" checkout --quiet "${branch}"
            [[ -n "${sha}" ]] || git -C "${dir}" merge --ff-only "origin/${branch}"
        fi
    fi
    if [[ -n "${sha}" ]]; then
        echo ">>> Pinning ${path} to ${sha}"
        git -C "${dir}" checkout --quiet "${sha}"
    fi
done <<< "${entries}"

echo
echo "Layers ready in ${LAYERS_DIR}"
echo "Next: scripts/init-build.sh"
