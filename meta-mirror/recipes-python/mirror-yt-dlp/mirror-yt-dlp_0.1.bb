SUMMARY = "yt-dlp with its YouTube challenge solver scripts (yt-dlp-ejs)"
HOMEPAGE = "https://github.com/yt-dlp/yt-dlp"
LICENSE = "Unlicense"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Unlicense;md5=7246f848faa4e9c9fc0ea91122d6e680"

S = "${WORKDIR}"

inherit python3-dir

DEPENDS = "python3-native python3-pip-native unzip-native"

# YouTube changes often, so a fresh build fetches the latest yt-dlp release and
# the yt-dlp-ejs version it pins. Update with:
#   bitbake -c cleansstate mirror-yt-dlp && bitbake mirror-image
do_compile[network] = "1"
do_compile() {
    rm -rf ${S}/wheels
    install -d ${S}/wheels

    python3 -m pip download \
        --dest ${S}/wheels \
        --only-binary=:all: \
        --implementation cp \
        --python-version 3.12 \
        --abi cp312 \
        --abi abi3 \
        --platform manylinux2014_aarch64 \
        --platform manylinux_2_17_aarch64 \
        --platform manylinux_2_28_aarch64 \
        "yt-dlp[default]"

    # Keep only the pure-Python packages; the rest come from system recipes or
    # are optional extras not needed for YouTube playback.
    find ${S}/wheels -name '*.whl' ! -name 'yt_dlp-*' ! -name 'yt_dlp_ejs-*' -delete
}

do_install() {
    install -d ${D}${PYTHON_SITEPACKAGES_DIR} ${D}${bindir}
    for wheel in ${S}/wheels/*.whl; do
        unzip -q "$wheel" -d ${D}${PYTHON_SITEPACKAGES_DIR}
    done

    cat > ${D}${bindir}/yt-dlp <<'EOF'
#!/usr/bin/env python3
import sys

from yt_dlp import main

sys.exit(main())
EOF
    chmod 0755 ${D}${bindir}/yt-dlp
}

RDEPENDS:${PN} += " \
    deno-bin \
    python3-certifi \
    python3-core \
    python3-modules \
    python3-requests \
    python3-urllib3 \
    python3-websockets \
"
FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}"
