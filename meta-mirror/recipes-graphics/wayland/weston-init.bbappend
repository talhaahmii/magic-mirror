# Replace the stock weston.ini with the kiosk configuration.
FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

MIRROR_ROTATION ??= "normal"
MIRROR_HDMI_OUTPUT ??= "HDMI-A-1"

do_install:append() {
    sed -i -e 's/@MIRROR_ROTATION@/${MIRROR_ROTATION}/' \
        -e 's/@MIRROR_HDMI_OUTPUT@/${MIRROR_HDMI_OUTPUT}/' \
        ${D}${sysconfdir}/xdg/weston/weston.ini
}
