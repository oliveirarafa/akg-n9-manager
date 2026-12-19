import QtQuick
import QtTest
import "../../package/contents/ui" as Widget

Item {
    id: scene
    width: 420
    height: 420

    QtObject {
        id: fake
        property bool inFlight: false
        property bool busy: false
        property var settings: ({demo: false})
        property var request: ({})
        signal completed(string op, var result)
        function send(op, options) { request = {op, options} }
    }
    Widget.AppAudio {
        id: panel
        width: scene.width
        controller: fake
        observing: false
    }
    TestCase {
        name: "AppAudio"
        when: windowShown
        function test_direction_and_delayed_reply() {
            const tabs = findChild(panel, "audioDirectionTabs")
            verify(tabs !== null)
            tabs.currentIndex = 1
            tryCompare(panel, "direction", "capture")
            tryVerify(() => fake.request.options?.direction === "capture")
            fake.completed("system_apps", {appAudio: {direction: "playback", streams: [{app: "old"}], devices: []}})
            compare(panel.report.streams.length, 0)
            fake.completed("system_apps", {appAudio: {direction: "capture", streams: [{
                app: "Chamada", token: "1-2-3:capture:17:34", muted: true, volume: 45,
                device: "mic", canRestore: false
            }], devices: [{name: "mic", label: "Microfone"}]}})
            compare(panel.report.streams[0].app, "Chamada")
            verify(panel.loaded)
        }
    }
}
