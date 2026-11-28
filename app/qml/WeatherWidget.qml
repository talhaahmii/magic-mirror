import QtQuick

Column {
    id: widget

    property real unit: 20
    required property MirrorConfig config
    required property WeatherService weather

    readonly property string tempUnit: config.imperial ? "°F" : "°C"
    readonly property string windUnit: config.imperial ? "mph" : "km/h"

    // WMO weather interpretation codes used by Open-Meteo
    function describe(code) {
        switch (code) {
        case 0: return qsTr("Clear sky")
        case 1: return qsTr("Mainly clear")
        case 2: return qsTr("Partly cloudy")
        case 3: return qsTr("Overcast")
        case 45: case 48: return qsTr("Fog")
        case 51: case 53: case 55: return qsTr("Drizzle")
        case 56: case 57: return qsTr("Freezing drizzle")
        case 61: case 63: case 65: return qsTr("Rain")
        case 66: case 67: return qsTr("Freezing rain")
        case 71: case 73: case 75: case 77: return qsTr("Snow")
        case 80: case 81: case 82: return qsTr("Rain showers")
        case 85: case 86: return qsTr("Snow showers")
        case 95: return qsTr("Thunderstorm")
        case 96: case 99: return qsTr("Thunderstorm with hail")
        default: return ""
        }
    }

    spacing: unit * 0.2

    Text {
        anchors.right: parent.right
        text: widget.config.locationName
        color: "#aaaaaa"
        font.pixelSize: widget.unit * 0.9
    }

    Text {
        anchors.right: parent.right
        text: widget.weather.valid
              ? Math.round(widget.weather.temperature) + widget.tempUnit
              : "--"
        color: "white"
        font.pixelSize: widget.unit * 3.6
        font.weight: Font.Light
    }

    Text {
        anchors.right: parent.right
        visible: widget.weather.valid
        text: widget.describe(widget.weather.weatherCode)
        color: "white"
        font.pixelSize: widget.unit * 1.1
    }

    Text {
        anchors.right: parent.right
        visible: widget.weather.valid
        text: qsTr("H %1°  L %2°  ·  Feels %3°")
              .arg(Math.round(widget.weather.temperatureMax))
              .arg(Math.round(widget.weather.temperatureMin))
              .arg(Math.round(widget.weather.apparentTemperature))
        color: "#888888"
        font.pixelSize: widget.unit * 0.8
    }

    Text {
        anchors.right: parent.right
        visible: widget.weather.valid
        text: qsTr("Wind %1 %2").arg(Math.round(widget.weather.windSpeed)).arg(widget.windUnit)
        color: "#888888"
        font.pixelSize: widget.unit * 0.8
    }

    Text {
        anchors.right: parent.right
        visible: widget.weather.error.length > 0
        text: widget.weather.valid ? qsTr("(offline)") : qsTr("Weather unavailable")
        color: "#666666"
        font.pixelSize: widget.unit * 0.7
    }
}
