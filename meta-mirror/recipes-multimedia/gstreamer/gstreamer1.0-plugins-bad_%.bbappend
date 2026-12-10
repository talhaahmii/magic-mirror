# Qt Multimedia needs the -bad headers at build time, but the mirror playback
# pipeline does not use SVG rasterisation or the other -bad media features.
# Keeping only TLS support avoids the large librsvg/Rust dependency graph.
PACKAGECONFIG = "openssl"
