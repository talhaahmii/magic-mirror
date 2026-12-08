import QtQuick
import QtWebEngine

Item {
    id: root

    required property string apiKey

    property string query
    property string statusText
    property bool active: false

    visible: active
    anchors.fill: parent

    function play(search) {
        query = search
        statusText = qsTr("Finding %1...").arg(search)
        active = true

        if (!apiKey) {
            statusText = qsTr("Add a YouTube Data API key to config.json")
            return
        }

        const request = new XMLHttpRequest()
        const url = "https://www.googleapis.com/youtube/v3/search?part=snippet&type=video"
            + "&videoEmbeddable=true&maxResults=1&relevanceLanguage=en&regionCode=US&q="
            + encodeURIComponent(search) + "&key=" + encodeURIComponent(apiKey)
        request.open("GET", url)
        request.onreadystatechange = function() {
            if (request.readyState !== XMLHttpRequest.DONE)
                return
            if (request.status !== 200) {
                statusText = qsTr("YouTube search failed (%1)").arg(request.status)
                return
            }

            const result = JSON.parse(request.responseText)
            const videoId = result.items && result.items.length ? result.items[0].id.videoId : ""
            if (!videoId) {
                statusText = qsTr("No video found for %1").arg(search)
                return
            }

            statusText = result.items[0].snippet.title
            const origin = "https://magic-mirror.local"
            const html = '<!doctype html><html><head>'
                + '<meta name="referrer" content="strict-origin-when-cross-origin">'
                + '<style>html,body,#player,iframe{margin:0;width:100%;height:100%;border:0;background:#000}</style>'
                + '</head><body><div id="player"></div><script>'
                + 'window.mirrorPlaybackState=-1;'
                + 'window.onYouTubeIframeAPIReady=function(){'
                + 'window.mirrorPlayer=new YT.Player("player",{videoId:' + JSON.stringify(videoId)
                + ',playerVars:{autoplay:1,controls:1,playsinline:1,hl:"en",cc_lang_pref:"en",rel:0,origin:' + JSON.stringify(origin)
                + '},events:{onReady:function(event){event.target.playVideo();},onStateChange:function(event){'
                + 'window.mirrorPlaybackState=event.data;}}});};'
                + '</script><script src="https://www.youtube.com/iframe_api"></script></body></html>'
            player.loadHtml(html, origin + "/")
        }
        request.send()
    }

    function pause() {
        player.runJavaScript("if (window.mirrorPlayer) window.mirrorPlayer.pauseVideo();")
    }

    function resume() {
        player.runJavaScript("if (window.mirrorPlayer) window.mirrorPlayer.playVideo();")
    }

    function duck() {
        if (active)
            player.runJavaScript("if (window.mirrorPlayer) window.mirrorPlayer.setVolume(15);")
    }

    function restore() {
        if (active)
            player.runJavaScript("if (window.mirrorPlayer) window.mirrorPlayer.setVolume(100);")
    }

    function close() {
        player.url = "about:blank"
        active = false
    }

    Rectangle {
        anchors.fill: parent
        color: "black"
    }

    WebEngineView {
        id: player
        anchors.fill: parent
        backgroundColor: "black"
        settings.playbackRequiresUserGesture: false
    }

    Timer {
        interval: 1000
        repeat: true
        running: root.active
        onTriggered: player.runJavaScript("window.mirrorPlaybackState", function(state) {
            if (state === 0)
                root.close()
        })
    }

    Rectangle {
        id: titleBar
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 64
        color: "#d9ffffff"

        Text {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: 20
            anchors.right: closeButton.left
            anchors.rightMargin: 20
            color: "black"
            elide: Text.ElideRight
            font.pixelSize: 20
            text: root.statusText
        }

        Rectangle {
            id: closeButton
            width: 48
            height: 48
            radius: 4
            color: "#111111"
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter

            Text {
                anchors.centerIn: parent
                color: "white"
                font.pixelSize: 24
                text: "\u00d7"
            }

            MouseArea {
                anchors.fill: parent
                onClicked: root.close()
            }
        }
    }
}
