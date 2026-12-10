import QtQuick
import QtMultimedia

Item {
    id: root

    required property string apiKey
    property real unit: 20

    property string query
    property string statusText
    property bool active: false
    property bool ducked: false
    property var candidates: []
    property int candidateIndex: -1
    property int requestSerial: 0

    visible: active
    implicitHeight: header.height + width * 9 / 16

    function decodeEntities(text) {
        return String(text)
            .replace(/&quot;/g, "\"")
            .replace(/&#39;/g, "'")
            .replace(/&lt;/g, "<")
            .replace(/&gt;/g, ">")
            .replace(/&#(\d+);/g, function(match, code) { return String.fromCharCode(Number(code)) })
            .replace(/&amp;/g, "&")
    }

    function searchError(request) {
        if (request.status === 0)
            return qsTr("YouTube search failed: no network connection")
        try {
            const error = JSON.parse(request.responseText).error
            if (error && error.message)
                return qsTr("YouTube search failed: %1").arg(decodeEntities(error.message))
        } catch (e) {
        }
        return qsTr("YouTube search failed (%1)").arg(request.status)
    }

    function stopPlayback() {
        playbackStartTimer.stop()
        resolver.cancel()
        mediaPlayer.stop()
        mediaPlayer.source = ""
    }

    function play(search) {
        const serial = ++requestSerial
        stopPlayback()
        query = search
        candidates = []
        candidateIndex = -1
        statusText = qsTr("Finding %1...").arg(search)
        active = true

        if (!apiKey) {
            statusText = qsTr("Add a YouTube Data API key to config.json")
            return
        }

        const request = new XMLHttpRequest()
        const url = "https://www.googleapis.com/youtube/v3/search?part=snippet&type=video"
            + "&maxResults=5&relevanceLanguage=en&regionCode=US&q="
            + encodeURIComponent(search) + "&key=" + encodeURIComponent(apiKey)
        request.open("GET", url)
        request.onreadystatechange = function() {
            if (request.readyState !== XMLHttpRequest.DONE)
                return
            // Ignore responses for a request that was replaced or closed.
            if (serial !== root.requestSerial || !root.active)
                return
            if (request.status !== 200) {
                statusText = searchError(request)
                return
            }

            let result
            try {
                result = JSON.parse(request.responseText)
            } catch (e) {
                statusText = qsTr("YouTube search returned an invalid response")
                return
            }
            const found = []
            for (const item of result.items || []) {
                if (item.id && item.id.videoId)
                    found.push({
                        videoId: item.id.videoId,
                        title: decodeEntities(item.snippet ? item.snippet.title : search)
                    })
            }
            if (!found.length) {
                statusText = qsTr("No video found for %1").arg(search)
                return
            }
            candidates = found
            loadCandidate(0)
        }
        request.send()
    }

    function loadCandidate(index) {
        mediaPlayer.stop()
        mediaPlayer.source = ""
        if (index >= candidates.length) {
            candidateIndex = -1
            statusText = qsTr("No playable video found for %1").arg(query)
            return
        }

        candidateIndex = index
        statusText = qsTr("Loading %1...").arg(candidates[index].title)
        resolver.resolve(candidates[index].videoId)
    }

    function tryNextCandidate(reason) {
        if (candidateIndex < 0)
            return
        console.warn("YouTube video", candidates[candidateIndex].videoId, "cannot be played:", reason)
        loadCandidate(candidateIndex + 1)
    }

    function pause() {
        if (active)
            mediaPlayer.pause()
    }

    function resume() {
        if (active && mediaPlayer.source.toString() !== "")
            mediaPlayer.play()
    }

    function duck() {
        ducked = true
    }

    function restore() {
        ducked = false
    }

    function close() {
        requestSerial++
        stopPlayback()
        candidates = []
        candidateIndex = -1
        active = false
    }

    YouTubeResolver {
        id: resolver

        onResolved: (videoId, url) => {
            if (root.candidateIndex < 0 || root.candidates[root.candidateIndex].videoId !== videoId)
                return
            root.statusText = qsTr("Starting %1...").arg(root.candidates[root.candidateIndex].title)
            mediaPlayer.source = url
            mediaPlayer.play()
            playbackStartTimer.restart()
        }
        onFailed: (videoId, error, fatal) => {
            if (root.candidateIndex < 0 || root.candidates[root.candidateIndex].videoId !== videoId)
                return
            if (fatal) {
                root.candidateIndex = -1
                root.statusText = error
            } else {
                root.tryNextCandidate(error)
            }
        }
    }

    MediaPlayer {
        id: mediaPlayer
        videoOutput: videoOutput
        audioOutput: AudioOutput {
            volume: root.ducked ? 0.15 : 1.0
        }
        onErrorOccurred: (error, errorString) => {
            playbackStartTimer.stop()
            root.tryNextCandidate(qsTr("media error %1: %2").arg(error).arg(errorString))
        }
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.BufferedMedia) {
                playbackStartTimer.stop()
                root.statusText = root.candidateIndex >= 0
                    ? root.candidates[root.candidateIndex].title
                    : root.statusText
            } else if (mediaStatus === MediaPlayer.LoadedMedia
                    && playbackState === MediaPlayer.PlayingState) {
                playbackStartTimer.stop()
                root.statusText = root.candidates[root.candidateIndex].title
            } else if (mediaStatus === MediaPlayer.InvalidMedia) {
                playbackStartTimer.stop()
                root.tryNextCandidate(qsTr("invalid or unsupported media"))
            } else if (mediaStatus === MediaPlayer.EndOfMedia) {
                root.close()
            }
        }
    }

    Timer {
        id: playbackStartTimer
        interval: 30000
        repeat: false
        onTriggered: {
            const state = "playback start timed out (status "
                + mediaPlayer.mediaStatus + ", error " + mediaPlayer.error + ")"
            root.tryNextCandidate(state)
        }
    }

    Item {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: root.unit * 1.8

        Text {
            anchors.left: parent.left
            anchors.right: closeButton.left
            anchors.rightMargin: root.unit * 0.5
            anchors.verticalCenter: parent.verticalCenter
            color: "#cccccc"
            elide: Text.ElideRight
            font.pixelSize: root.unit * 0.75
            textFormat: Text.PlainText
            text: root.statusText
        }

        Text {
            id: closeButton
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            color: "#888888"
            font.pixelSize: root.unit * 1.1
            text: "\u00d7"

            MouseArea {
                anchors.fill: parent
                anchors.margins: -root.unit * 0.5
                onClicked: root.close()
            }
        }
    }

    Rectangle {
        anchors.top: header.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        color: "black"

        VideoOutput {
            id: videoOutput
            anchors.fill: parent
            fillMode: VideoOutput.PreserveAspectFit
        }

        BusyIndicatorDots {
            anchors.centerIn: parent
            unit: root.unit
            running: root.active && (resolver.busy
                     || mediaPlayer.mediaStatus === MediaPlayer.LoadingMedia
                     || mediaPlayer.mediaStatus === MediaPlayer.BufferingMedia
                     || mediaPlayer.mediaStatus === MediaPlayer.StalledMedia)
        }
    }

    component BusyIndicatorDots: Row {
        id: dots

        property real unit: 20
        property bool running: false
        property int phase: 0

        visible: running
        spacing: unit * 0.4

        Repeater {
            model: 3
            Rectangle {
                required property int index
                width: dots.unit * 0.4
                height: width
                radius: width / 2
                color: "white"
                opacity: index === dots.phase ? 0.9 : 0.25
            }
        }

        Timer {
            interval: 400
            repeat: true
            running: dots.running
            onTriggered: dots.phase = (dots.phase + 1) % 3
        }
    }
}
