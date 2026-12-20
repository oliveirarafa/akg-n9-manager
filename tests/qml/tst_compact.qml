import QtQuick
import QtTest
import "../../package/contents/ui" as Widget

Item {
    id: scene
    width: 400
    height: 52
    property bool vertical: false
    property bool indicators: false
    function i18n(message) { return message }

    QtObject {
        id: controller
        property bool connected: true
        property var values: ({battery: 85, mode: "anc"})
        property string panelProfileName: "Cinema"
        property string automationLabel: "Automation enabled"
        property var panelState: ({automation: "active", micMuted: true})
        function display(key, value) { return value }
    }
    QtObject {
        id: widget
        property bool expanded: false
    }
    Widget.Compact {
        id: indicator
        anchors.fill: parent
        controller: controller
        widget: widget
        vertical: scene.vertical
        config: ({indicator: 3, hideBattery: true, panelProfile: scene.indicators,
                  panelAutomation: scene.indicators, panelMic: scene.indicators})
    }
    TestCase {
        name: "Compact"
        when: windowShown
        function test_panel_indicators_are_optional_and_compact() {
            compare(indicator.summary, "85% · anc")
            compare(indicator.profile, "")
            verify(!indicator.showAutomation)
            verify(!indicator.showMicMuted)
            scene.indicators = true
            tryCompare(indicator, "profile", "Cinema")
            verify(indicator.showAutomation)
            verify(indicator.showMicMuted)
            scene.vertical = true
            compare(indicator.profile, "")
            compare(indicator.summary, "85%")
            verify(indicator.showAutomation)
            controller.panelState = {}
            verify(!indicator.showMicMuted)
        }
    }
}
