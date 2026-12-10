SUMMARY = "Magic Mirror Qt6/QML application"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=19bb6282732a52420917f42be98c9c99"

# The app sources live at <repo>/app, outside the layer, so the app can also
# be built standalone on a desktop. Any change there triggers a rebuild.
FILESEXTRAPATHS:prepend := "${THISDIR}/../../../:${THISDIR}/files:"

SRC_URI = "file://app \
           file://magic-mirror.service \
           file://magic-mirror-audio.service \
           file://magic-mirror-audio-select \
           file://magic-mirror-youtube-test.py \
           file://config.json"

S = "${WORKDIR}/app"

inherit qt6-cmake systemd features_check
REQUIRED_DISTRO_FEATURES = "wayland opengl"

DEPENDS += "qtbase qtdeclarative qtdeclarative-native qtmultimedia"

do_install:append() {
    install -D -m 0644 ${WORKDIR}/magic-mirror.service \
        ${D}${systemd_system_unitdir}/magic-mirror.service
    install -D -m 0644 ${WORKDIR}/magic-mirror-audio.service \
        ${D}${systemd_system_unitdir}/magic-mirror-audio.service
    install -D -m 0755 ${WORKDIR}/magic-mirror-audio-select \
        ${D}${libexecdir}/magic-mirror-audio-select
    install -D -m 0755 ${WORKDIR}/magic-mirror-youtube-test.py \
        ${D}${bindir}/magic-mirror-youtube-test
    install -D -m 0644 ${WORKDIR}/config.json \
        ${D}${sysconfdir}/magic-mirror/config.json
}

SYSTEMD_SERVICE:${PN} = "magic-mirror.service magic-mirror-audio.service"
CONFFILES:${PN} = "${sysconfdir}/magic-mirror/config.json"

RDEPENDS:${PN} += " \
    weston-init \
    qtbase-plugins \
    qtdeclarative-qmlplugins \
    qtwayland \
    qtwayland-plugins \
    qtmultimedia \
    qtmultimedia-plugins \
    qtmultimedia-qmlplugins \
    gstreamer1.0-plugins-base-audioconvert \
    gstreamer1.0-plugins-base-audioresample \
    gstreamer1.0-plugins-base-playback \
    gstreamer1.0-plugins-base-videoconvert \
    gstreamer1.0-plugins-base-videoscale \
    gstreamer1.0-plugins-base-volume \
    gstreamer1.0-plugins-good-isomp4 \
    gstreamer1.0-plugins-good-pulseaudio \
    gstreamer1.0-plugins-good-soup \
    gstreamer1.0-plugins-good-typefindfunctions \
    gstreamer1.0-libav \
    mirror-yt-dlp \
    pulseaudio-server \
    python3-requests \
    python3-core \
    python3-modules \
    libssl \
    ca-certificates \
    fontconfig \
    ttf-dejavu-sans \
"
