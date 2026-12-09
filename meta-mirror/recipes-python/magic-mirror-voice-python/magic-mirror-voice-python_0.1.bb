SUMMARY = "Python dependency bundle for Magic Mirror voice control"
LICENSE = "CLOSED"

SRC_URI = "file://requirements.txt"
S = "${WORKDIR}"

inherit python3-dir

DEPENDS = "python3-native python3-pip-native unzip-native"
COMPATIBLE_HOST = "aarch64.*-linux"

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
        --platform manylinux2014_aarch64 \
        --platform manylinux_2_17_aarch64 \
        --platform manylinux_2_28_aarch64 \
        --requirement ${WORKDIR}/requirements.txt

    python3 -m pip download \
        --dest ${S}/wheels \
        --only-binary=:all: \
        --no-deps \
        --implementation cp \
        --python-version 3.12 \
        --abi cp312 \
        --platform manylinux2014_aarch64 \
        --platform manylinux_2_17_aarch64 \
        --platform manylinux_2_28_aarch64 \
        openwakeword==0.6.0

    for package in \
        certifi \
        cffi \
        cryptography \
        idna \
        pycparser \
        requests \
        setuptools \
        tqdm \
        urllib3 \
        websockets; do
        rm -f ${S}/wheels/${package}-*.whl
    done
}

do_install() {
    install -d ${D}${PYTHON_SITEPACKAGES_DIR}
    for wheel in ${S}/wheels/*.whl; do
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
    zlib \
"
INSANE_SKIP:${PN} += "already-stripped ldflags file-rdeps"
FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}"
