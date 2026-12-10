SUMMARY = "Small embeddable JavaScript engine used by yt-dlp"
HOMEPAGE = "https://github.com/quickjs-ng/quickjs"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=7d9f1f9af65f3cca7f8bcc065cc4c4e3"

SRC_URI = "https://github.com/quickjs-ng/quickjs/archive/refs/tags/v${PV}.tar.gz;downloadfilename=${BP}.tar.gz"
SRC_URI[sha256sum] = "28bcd89aa3683fd2a946537e5ce3f11cc46b5cbf3383c7561aaef3df5ff9f1dd"

S = "${WORKDIR}/quickjs-${PV}"

inherit cmake

EXTRA_OECMAKE = " \
    -DBUILD_SHARED_LIBS=OFF \
    -DQJS_BUILD_EXAMPLES=OFF \
    -DQJS_BUILD_WERROR=OFF \
    -DQJS_ENABLE_INSTALL=ON \
"

FILES:${PN} = "${bindir}/qjs ${bindir}/qjsc"
