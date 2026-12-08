SUMMARY = "Network configuration for the Magic Mirror (systemd-networkd + wpa_supplicant)"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://20-wired.network \
           file://25-wireless.network \
           file://wpa_supplicant-wlan0.conf"

S = "${WORKDIR}"

inherit features_check
REQUIRED_DISTRO_FEATURES = "systemd"

# Set these in the build dir's local.conf, never in this layer.
MIRROR_WIFI_SSID ??= ""
MIRROR_WIFI_PSK ??= ""
MIRROR_WIFI_COUNTRY ??= "US"

do_install() {
    install -d ${D}${sysconfdir}/systemd/network
    install -m 0644 ${WORKDIR}/20-wired.network ${D}${sysconfdir}/systemd/network/
    install -m 0644 ${WORKDIR}/25-wireless.network ${D}${sysconfdir}/systemd/network/

    install -d ${D}${sysconfdir}/wpa_supplicant
    conf=${D}${sysconfdir}/wpa_supplicant/wpa_supplicant-wlan0.conf
    install -m 0600 ${WORKDIR}/wpa_supplicant-wlan0.conf $conf

    if [ -n "${MIRROR_WIFI_SSID}" ]; then
        # printf, not a heredoc: a column-0 "}" would end this BitBake function
        printf '%s\n' \
            'ctrl_interface=/run/wpa_supplicant' \
            'update_config=1' \
            'country=${MIRROR_WIFI_COUNTRY}' \
            '' \
            'network={' \
            '    ssid="${MIRROR_WIFI_SSID}"' \
            '    psk="${MIRROR_WIFI_PSK}"' \
            '    }' > $conf
        chmod 0600 $conf

    fi

    # Enable the templated wpa_supplicant unit for wlan0.
    install -d ${D}${sysconfdir}/systemd/system/multi-user.target.wants
    ln -sf ${systemd_system_unitdir}/wpa_supplicant@.service \
        ${D}${sysconfdir}/systemd/system/multi-user.target.wants/wpa_supplicant@wlan0.service
}

FILES:${PN} = "${sysconfdir}/systemd/network ${sysconfdir}/wpa_supplicant ${sysconfdir}/systemd/system"
CONFFILES:${PN} = "${sysconfdir}/wpa_supplicant/wpa_supplicant-wlan0.conf"

RDEPENDS:${PN} = "wpa-supplicant wireless-regdb-static"
