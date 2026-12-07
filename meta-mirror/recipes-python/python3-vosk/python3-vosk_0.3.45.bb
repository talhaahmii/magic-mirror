SUMMARY = "Offline speech recognition Python bindings for Vosk"
HOMEPAGE = "https://alphacephei.com/vosk/"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b9c"

SRC_URI = " \
    https://files.pythonhosted.org/packages/a4/23/3130a69fa0bf4f5566a52e415c18cd854bf561547bb6505666a6eb1bb625/vosk-0.3.45-py3-none-manylinux2014_aarch64.whl;downloadfilename=vosk-0.3.45-py3-none-manylinux2014_aarch64.whl;unpack=0 \
"
SRC_URI[sha256sum] = "54efb47dd890e544e9e20f0316413acec7f8680d04ec095c6140ab4e70262704"

S = "${WORKDIR}"

inherit python3-dir

do_install[depends] += "unzip-native:do_populate_sysroot"
COMPATIBLE_HOST = "aarch64.*-linux"

RDEPENDS:${PN} += " \
    python3-cffi \
    python3-requests \
    python3-srt \
    python3-tqdm \
    python3-websockets \
"

INSANE_SKIP:${PN} += "already-stripped ldflags"


do_install() {
    install -d ${D}${PYTHON_SITEPACKAGES_DIR}
    unzip -q ${WORKDIR}/vosk-0.3.45-py3-none-manylinux2014_aarch64.whl \
        -d ${D}${PYTHON_SITEPACKAGES_DIR}
}

FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}"
