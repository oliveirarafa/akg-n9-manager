import QtQuick
import QtTest
import "../../package/contents/ui" as Widget

Item {
    id: scene
    width: 420
    height: 90
    function i18n(message) { return message }
    QtObject {
        id: fake
        property bool inFlight: false
        property bool busy: false
        property var effectsBypass: null
        property string comparisonError: ""
        property var settings: ({demo: false})
        property var request: ({})
        function send(op, options) { request = {op, options} }
    }
    Widget.EffectsComparison {
        id: comparison
        width: scene.width
        controller: fake
    }
    TestCase {
        name: "EffectsComparison"
        when: windowShown
        function test_a_b_waits_for_confirmation() {
            const processed = findChild(comparison, "compareProcessed")
            const bypass = findChild(comparison, "compareBypass")
            verify(!processed.enabled)
            verify(!bypass.enabled)
            fake.effectsBypass = false
            verify(processed.highlighted)
            mouseClick(bypass)
            compare(fake.request.op, "system_compare")
            compare(fake.request.options, {value: true, expected: false})
            verify(processed.highlighted)
            verify(!bypass.highlighted)
            fake.effectsBypass = true
            verify(bypass.highlighted)
            fake.settings = {demo: true}
            verify(!processed.enabled)
            verify(!bypass.enabled)
        }
    }
}
