SUMMARY = "Pinned yt-dlp release with its lightweight QuickJS challenge solver"
HOMEPAGE = "https://github.com/yt-dlp/yt-dlp"
LICENSE = "Unlicense"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Unlicense;md5=7246f848faa4e9c9fc0ea91122d6e680"

SRC_URI = " \
    https://files.pythonhosted.org/packages/0c/76/fe095c284a3f5e2e58d13e3df86a9b0469685e1807472d23a3e8891b7ded/yt_dlp-2026.12.6-py3-none-any.whl;name=yt-dlp;unpack=0 \
    https://files.pythonhosted.org/packages/96/5b/283da7401a1450e3da44781dc95c6877ffb66769094e4cccf2a3f5443a66/yt_dlp_ejs-0.9.0-py3-none-any.whl;name=yt-dlp-ejs;unpack=0 \
"
SRC_URI[yt-dlp.sha256sum] = "68889fa4cd4a5fc89487cd0c53bb7e33ec1ec8213df249604a6a6bb7adde1992"
SRC_URI[yt-dlp-ejs.sha256sum] = "26645e3c6ef8cf9fe1ecd99fbbc56c4e2571ee00d0e405bf042b8ceeed55659b"

S = "${WORKDIR}"

inherit python3-dir

DEPENDS = "unzip-native"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${PYTHON_SITEPACKAGES_DIR} ${D}${bindir}
    unzip -q ${WORKDIR}/yt_dlp-2026.12.6-py3-none-any.whl \
        -d ${D}${PYTHON_SITEPACKAGES_DIR}
    unzip -q ${WORKDIR}/yt_dlp_ejs-0.9.0-py3-none-any.whl \
        -d ${D}${PYTHON_SITEPACKAGES_DIR}

    cat > ${D}${bindir}/yt-dlp <<'EOF'
#!/usr/bin/env python3
import sys

from yt_dlp import main

sys.exit(main())
EOF
    chmod 0755 ${D}${bindir}/yt-dlp
}

RDEPENDS:${PN} += " \
    quickjs-ng \
    python3-certifi \
    python3-core \
    python3-modules \
    python3-requests \
    python3-urllib3 \
    python3-websockets \
"
FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}"
