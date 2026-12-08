SUMMARY = "OpenWakeWord models used by Magic Mirror"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

SRC_URI = " \
    https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/melspectrogram.onnx;name=melspectrogram \
    https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/embedding_model.onnx;name=embedding \
    https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/hey_jarvis_v0.1.onnx;name=heyjarvis \
"
SRC_URI[melspectrogram.sha256sum] = "ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f"
SRC_URI[embedding.sha256sum] = "70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f"
SRC_URI[heyjarvis.sha256sum] = "94a13cfe60075b132f6a472e7e462e8123ee70861bc3fb58434a73712ee0d2cb"

S = "${WORKDIR}"

inherit python3-dir

do_install() {
    install -d ${D}${PYTHON_SITEPACKAGES_DIR}/openwakeword/resources/models
    install -m 0644 ${WORKDIR}/melspectrogram.onnx \
        ${D}${PYTHON_SITEPACKAGES_DIR}/openwakeword/resources/models/
    install -m 0644 ${WORKDIR}/embedding_model.onnx \
        ${D}${PYTHON_SITEPACKAGES_DIR}/openwakeword/resources/models/
    install -m 0644 ${WORKDIR}/hey_jarvis_v0.1.onnx \
        ${D}${PYTHON_SITEPACKAGES_DIR}/openwakeword/resources/models/
}

FILES:${PN} += "${PYTHON_SITEPACKAGES_DIR}/openwakeword/resources/models"
