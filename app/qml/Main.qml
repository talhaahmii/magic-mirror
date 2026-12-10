import QtQuick
import QtQuick.Window

Window {
    id: root

    required property MirrorConfig config
    required property WeatherService weather
    required property VoiceBridge voice
    required property bool fullscreen

    // Portrait by default; on the Pi weston rotates the output.
    width: 540
    height: 960
    visibility: fullscreen ? Window.FullScreen : Window.Windowed
    color: "black"
    title: qsTr("Magic Mirror")

    // Base size unit so the layout scales with any screen resolution.
    readonly property real unit: Math.min(width, height) / 28

    ClockWidget {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.margins: root.unit * 1.5
        unit: root.unit
        use24h: root.config.use24h
    }

    WeatherWidget {
        id: weatherWidget
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: root.unit * 1.5
        unit: root.unit
        config: root.config
        weather: root.weather
    }

    ComplimentWidget {
        visible: !youtubePlayer.active
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: root.unit * 1.5
        anchors.bottomMargin: root.unit * 4
        unit: root.unit
        compliments: root.config.compliments
    }

    Text {
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottomMargin: root.unit * 0.65
        color: voice.transcript ? "#ffffff" : "#777777"
        elide: Text.ElideRight
        font.pixelSize: root.unit * 0.55
        width: parent.width - root.unit * 3
        horizontalAlignment: Text.AlignHCenter
        text: voice.transcript ? voice.transcript : voice.status
    }

    Connections {
        target: root.voice
        function onCommandReceived(action, query) {
            switch (action) {
            case "youtube.play":
                youtubePlayer.play(query)
                break
            case "youtube.pause":
                youtubePlayer.pause()
                break
            case "youtube.resume":
                youtubePlayer.resume()
                break
            case "youtube.close":
                youtubePlayer.close()
                break
            case "mirror.showWeather":
                weatherWidget.visible = true
                break
            case "mirror.hideWeather":
                weatherWidget.visible = false
                break
            case "voice.duck":
                youtubePlayer.duck()
                break
            case "voice.restore":
                youtubePlayer.restore()
                break
            }
        }
    }

    // Compact panel under the clock and weather, above the voice status line.
    YouTubePlayer {
        id: youtubePlayer
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: root.unit * 1.5
        anchors.bottomMargin: root.unit * 2
        height: implicitHeight
        unit: root.unit
        apiKey: root.config.youtubeApiKey
    }
}
