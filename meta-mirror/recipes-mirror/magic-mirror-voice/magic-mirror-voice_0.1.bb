SUMMARY = "Gemini voice control service for Magic Mirror"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://app/LICENSE;md5=19bb6282732a52420917f42be98c9c99"

FILESEXTRAPATHS:prepend := "${THISDIR}/../../../:"

SRC_URI = " \
    file://magic-mirror-voice.py \
    file://magic-mirror-voice.service \
    file://voice.json \
    file://requirements.txt \
    file://setup-voice.sh \
    file://magic-mirror-voice-test.py \
    file://app/LICENSE \
"

S = "${WORKDIR}"

inherit systemd

SYSTEMD_SERVICE:${PN} = "magic-mirror-voice.service"
SYSTEMD_AUTO_ENABLE = "enable"

RDEPENDS:${PN} += " \
    python3-core \
    python3-modules \
    python3-pip \
    python3-venv \
    python3-vosk \
    python3-webrtcvad \
    vosk-model-small-en-us \
    alsa-utils \
    portaudio-v19 \
"

do_install() {
    install -d ${D}${bindir} ${D}${sysconfdir}/magic-mirror
    install -d ${D}${systemd_system_unitdir}
    install -d ${D}${datadir}/magic-mirror

    install -m 0755 ${WORKDIR}/magic-mirror-voice.py ${D}${bindir}/magic-mirror-voice
    install -m 0755 ${WORKDIR}/setup-voice.sh ${D}${bindir}/magic-mirror-voice-setup
    install -m 0755 ${WORKDIR}/magic-mirror-voice-test.py ${D}${bindir}/magic-mirror-voice-test
    install -m 0644 ${WORKDIR}/magic-mirror-voice.service ${D}${systemd_system_unitdir}/magic-mirror-voice.service
    install -m 0644 ${WORKDIR}/voice.json ${D}${sysconfdir}/magic-mirror/voice.json
    install -m 0644 ${WORKDIR}/requirements.txt ${D}${datadir}/magic-mirror/voice-requirements.txt
}

FILES:${PN} += "${datadir}/magic-mirror"
CONFFILES:${PN} += "${sysconfdir}/magic-mirror/voice.json"
