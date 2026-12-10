SUMMARY = "Python dependency bundle for Magic Mirror voice control"
LICENSE = "CLOSED"

require wheel-sources.inc

S = "${WORKDIR}"

inherit python3-dir

DEPENDS = "unzip-native"
COMPATIBLE_HOST = "aarch64.*-linux"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${PYTHON_SITEPACKAGES_DIR}
    for wheel in ${WORKDIR}/*.whl; do
        unzip -q "$wheel" -d ${D}${PYTHON_SITEPACKAGES_DIR}
    done

    rm -f \
        ${D}${PYTHON_SITEPACKAGES_DIR}/numpy/_core/lib/libnpymath.a \
        ${D}${PYTHON_SITEPACKAGES_DIR}/numpy/random/lib/libnpyrandom.a
}

RDEPENDS:${PN} += " \
    portaudio-v19 \
    python3-certifi \
    python3-cffi \
    python3-core \
    python3-cryptography \
    python3-idna \
    python3-modules \
    python3-pycparser \
    python3-requests \
    python3-setuptools \
    python3-tqdm \
    python3-urllib3 \
    python3-websockets \
    libgcc \
    libgomp \
    libstdc++ \
    zlib \
"
# SciPy/scikit-learn wheels include private, hash-named shared libraries in
# their package-local .libs directories, so OE cannot resolve their SONAMEs.
INSANE_SKIP:${PN} += "already-stripped ldflags file-rdeps"
FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}"
