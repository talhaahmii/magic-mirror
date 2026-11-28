import QtQuick

Column {
    id: clock

    property real unit: 20
    property bool use24h: false
    property date now: new Date()

    spacing: unit * 0.2

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: clock.now = new Date()
    }

    Text {
        text: Qt.formatDate(clock.now, "dddd, MMMM d, yyyy")
        color: "#aaaaaa"
        font.pixelSize: clock.unit * 0.9
    }

    Item {
        width: time.width + clock.unit * 0.3 + side.width
        height: time.height

        Text {
            id: time
            text: Qt.formatTime(clock.now, clock.use24h ? "HH:mm" : "h:mm")
            color: "white"
            font.pixelSize: clock.unit * 3.6
            font.weight: Font.Light
        }

        Column {
            id: side
            x: time.width + clock.unit * 0.3
            y: time.height * 0.22

            Text {
                text: Qt.formatTime(clock.now, "ss")
                color: "#888888"
                font.pixelSize: clock.unit * 1.1
            }
            Text {
                visible: !clock.use24h
                text: Qt.formatTime(clock.now, "AP")
                color: "#888888"
                font.pixelSize: clock.unit * 0.8
            }
        }
    }
}
