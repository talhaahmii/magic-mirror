SUMMARY = "Magic Mirror image: Weston kiosk running the Qt6/QML mirror app"
LICENSE = "MIT"

inherit core-image features_check
REQUIRED_DISTRO_FEATURES = "wayland opengl systemd pam"

IMAGE_FEATURES += "weston ssh-server-dropbear"

# Board Wi-Fi/BT firmware comes from the machine's MACHINE_EXTRA_RRECOMMENDS
# (pulled in by core-image's packagegroup-base-extended), so nothing
# board-specific here.
IMAGE_INSTALL += " \
    magic-mirror \
    magic-mirror-voice \
    pulseaudio-server \
    mirror-network \
    kernel-modules \
    ca-certificates \
    tzdata \
"

SYSTEMD_DEFAULT_TARGET = "graphical.target"

# Headroom for logs/config on the SD card (KiB)
IMAGE_ROOTFS_EXTRA_SPACE = "262144"
