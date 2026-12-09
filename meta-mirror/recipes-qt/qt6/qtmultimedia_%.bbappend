# Video playback uses the FFmpeg backend only. GStreamer and Quick3D spatial
# audio are not needed and add a lot of build time.
PACKAGECONFIG = "ffmpeg pulseaudio qml"
QT_DEFAULT_MEDIA_BACKEND = "ffmpeg"
