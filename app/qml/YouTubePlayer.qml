import QtQuick
import QtWebEngine

Item {
    id: root

    required property string apiKey

    property string query
    property string statusText
    property bool active: false
    property bool ducked: false
    property var candidates: []
    property int candidateIndex: -1
    property int requestSerial: 0
    property int bufferingEvents: 0
    property int stalledSeconds: 0
    property real lastPlaybackTime: -1

    // The IFrame player needs an HTTP Referer to identify the embedding app
    // (YouTube returns error 153 otherwise); loadHtml's base URL provides it.
    readonly property string origin: "https://magic-mirror.local"
    readonly property var unplayableErrors: [2, 5, 100, 101, 150, 152, 153]

    visible: active
    anchors.fill: parent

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

    function play(search) {
        const serial = ++requestSerial
        query = search
        candidates = []
        candidateIndex = -1
        stalledSeconds = 0
        lastPlaybackTime = -1
        statusText = qsTr("Finding %1...").arg(search)
        active = true
        player.url = "about:blank"

        if (!apiKey) {
            statusText = qsTr("Add a YouTube Data API key to config.json")
            return
        }

        const request = new XMLHttpRequest()
        request.timeout = 15000
        const url = "https://www.googleapis.com/youtube/v3/search?part=snippet&type=video"
            + "&videoEmbeddable=true&videoSyndicated=true&maxResults=5"
            + "&relevanceLanguage=en&regionCode=US&q="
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
        request.ontimeout = function() {
            if (serial === root.requestSerial && root.active)
                statusText = qsTr("YouTube search timed out")
        }
        request.send()
    }

    function loadCandidate(index) {
        if (index >= candidates.length) {
            candidateIndex = -1
            statusText = qsTr("No playable video found for %1").arg(query)
            player.url = "about:blank"
            return
        }

        candidateIndex = index
        bufferingEvents = 0
        stalledSeconds = 0
        lastPlaybackTime = -1
        const candidate = candidates[index]
        statusText = candidate.title
        const html = '<!doctype html><html><head>'
            + '<meta name="referrer" content="strict-origin-when-cross-origin">'
            + '<style>html,body,#player,iframe{margin:0;width:100%;height:100%;border:0;background:#000}</style>'
            + '</head><body><div id="player"></div><script>'
            + 'window.mirrorPlaybackState=-1;window.mirrorPlayerError=0;window.mirrorPlayerReady=false;'
            + 'window.mirrorDucked=' + (ducked ? 'true' : 'false') + ';'
            + 'window.mirrorQuality="small";'
            + 'window.mirrorCall=function(method,arg){var p=window.mirrorPlayer;'
            + 'if(window.mirrorPlayerReady&&p&&typeof p[method]==="function")p[method](arg);};'
            + 'window.mirrorSetDucked=function(ducked){window.mirrorDucked=ducked;'
            + 'window.mirrorCall("setVolume",ducked?15:100);};'
            + 'window.onYouTubeIframeAPIReady=function(){'
            + 'window.mirrorPlayer=new YT.Player("player",{videoId:' + JSON.stringify(candidate.videoId)
            + ',playerVars:{autoplay:1,controls:1,playsinline:1,enablejsapi:1,rel:0,vq:"small",hl:"en",cc_lang_pref:"en",'
            + 'origin:' + JSON.stringify(origin) + ',widget_referrer:' + JSON.stringify(origin + "/")
            + '},events:{onReady:function(event){window.mirrorPlayerReady=true;'
            + 'event.target.setVolume(window.mirrorDucked?15:100);'
            + 'event.target.setPlaybackQuality(window.mirrorQuality);event.target.playVideo();},'
            + 'onStateChange:function(event){window.mirrorPlaybackState=event.data;'
            + 'if(event.data===YT.PlayerState.PLAYING)event.target.setPlaybackQuality(window.mirrorQuality);'
            + 'if(event.data===YT.PlayerState.BUFFERING)window.mirrorPlayerError=window.mirrorPlayerError||0;},'
            + 'onError:function(event){window.mirrorPlayerError=event.data;}}});};'
            + '</script><script src="https://www.youtube.com/iframe_api"></script></body></html>'
        player.loadHtml(html, origin + "/")
    }

    function pause() {
        if (active)
            player.runJavaScript("window.mirrorCall && window.mirrorCall('pauseVideo');")
    }

    function resume() {
        if (active)
            player.runJavaScript("window.mirrorCall && window.mirrorCall('playVideo');")
    }

    function setDucked(value) {
        ducked = value
        if (active)
            player.runJavaScript("window.mirrorSetDucked && window.mirrorSetDucked(" + value + ");")
    }

    function duck() {
        setDucked(true)
    }

    function restore() {
        setDucked(false)
    }

    function close() {
        requestSerial++
        candidates = []
        candidateIndex = -1
        stalledSeconds = 0
        lastPlaybackTime = -1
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
        audioMuted: false
        settings.playbackRequiresUserGesture: false
    }

    Timer {
        interval: 1000
        repeat: true
        running: root.active && root.candidateIndex >= 0
        onTriggered: {
            const index = root.candidateIndex
            root.stalledSeconds++
            // Re-apply the duck state each tick: a duck/restore call made while
            // the page was still loading would otherwise be lost.
            player.runJavaScript(
                "if (window.mirrorSetDucked && window.mirrorDucked !== " + root.ducked + ")"
                + " window.mirrorSetDucked(" + root.ducked + ");"
                + "({ state: window.mirrorPlaybackState, error: window.mirrorPlayerError,"
                + " ready: window.mirrorPlayerReady,"
                + " time: window.mirrorPlayer && window.mirrorPlayer.getCurrentTime"
                + " ? window.mirrorPlayer.getCurrentTime() : -1 })",
                function(result) {
                    if (!result || index !== root.candidateIndex)
                        return
                    if (result.error && root.unplayableErrors.indexOf(result.error) >= 0) {
                        console.warn("YouTube video", root.candidates[index].videoId,
                                     "cannot be embedded, error", result.error)
                        root.loadCandidate(index + 1)
                    } else if (result.state === 3) {
                        root.bufferingEvents++
                        if (root.bufferingEvents >= 1) {
                            player.runJavaScript(
                                "window.mirrorQuality='small';"
                                + "window.mirrorCall && window.mirrorCall('setPlaybackQuality','small');"
                            )
                        }
                        if (root.bufferingEvents >= 8) {
                            console.warn("YouTube video", root.candidates[index].videoId,
                                         "keeps buffering; trying the next result")
                            root.loadCandidate(index + 1)
                        }
                    } else if (result.state === 1) {
                        root.bufferingEvents = 0
                        if (root.lastPlaybackTime < 0 || result.time > root.lastPlaybackTime + 0.25) {
                            root.stalledSeconds = 0
                            root.lastPlaybackTime = result.time
                        }
                    } else if (result.state === 0) {
                        root.close()
                    } else if (result.ready && result.state !== -1) {
                        root.stalledSeconds = 0
                    }
                })
            if (root.stalledSeconds >= 20) {
                console.warn("YouTube video", root.candidates[index].videoId,
                             "stalled; trying the next result")
                root.loadCandidate(index + 1)
            }
        }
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
            textFormat: Text.PlainText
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
