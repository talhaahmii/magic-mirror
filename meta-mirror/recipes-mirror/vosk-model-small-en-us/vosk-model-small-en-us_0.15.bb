SUMMARY = "Small English Vosk speech recognition model for Raspberry Pi"
HOMEPAGE = "https://alphacephei.com/vosk/models"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b9c"

SRC_URI = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
SRC_URI[sha256sum] = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"

S = "${WORKDIR}/vosk-model-small-en-us-0.15"


do_install() {
    install -d ${D}${datadir}/vosk/vosk-model-small-en-us-0.15
    cp -R ${S}/. ${D}${datadir}/vosk/vosk-model-small-en-us-0.15/
}

FILES:${PN} += "${datadir}/vosk"
