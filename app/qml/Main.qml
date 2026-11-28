import QtQuick

Window {
    id: root

    required property MirrorConfig config
    required property WeatherService weather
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
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: root.unit * 1.5
        unit: root.unit
        config: root.config
        weather: root.weather
    }

    ComplimentWidget {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: root.unit * 1.5
        anchors.bottomMargin: root.unit * 4
        unit: root.unit
        compliments: root.config.compliments
    }
}
