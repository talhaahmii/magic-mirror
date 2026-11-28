import QtQuick

Text {
    id: compliment

    property real unit: 20
    property list<string> compliments: []
    property int current: 0

    horizontalAlignment: Text.AlignHCenter
    wrapMode: Text.WordWrap
    color: "white"
    font.pixelSize: unit * 1.6
    font.weight: Font.Light
    text: compliments.length > 0 ? compliments[current % compliments.length] : ""

    SequentialAnimation {
        id: swap
        NumberAnimation { target: compliment; property: "opacity"; to: 0; duration: 800 }
        ScriptAction {
            script: {
                if (compliment.compliments.length > 1) {
                    let next = compliment.current
                    while (next === compliment.current)
                        next = Math.floor(Math.random() * compliment.compliments.length)
                    compliment.current = next
                }
            }
        }
        NumberAnimation { target: compliment; property: "opacity"; to: 1; duration: 800 }
    }

    Timer {
        interval: 30000
        running: compliment.compliments.length > 1
        repeat: true
        onTriggered: swap.start()
    }
}
