SUMMARY = "Deno JavaScript runtime (prebuilt), used by yt-dlp to solve YouTube challenges"
HOMEPAGE = "https://deno.com"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "https://github.com/denoland/deno/releases/download/v${PV}/deno-aarch64-unknown-linux-gnu.zip;subdir=${BP}"
SRC_URI[sha256sum] = "038787cef2029b4c8260abfea17bbfd7b7af2d62e023d4d629d0006848c36df1"

COMPATIBLE_HOST = "aarch64.*-linux"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -D -m 0755 ${S}/deno ${D}${bindir}/deno
}

INSANE_SKIP:${PN} += "already-stripped ldflags"
