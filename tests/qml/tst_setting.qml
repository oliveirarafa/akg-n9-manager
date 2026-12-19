import QtQuick
import QtTest
import "../../package/contents/ui" as Widget
import "../../package/contents/ui/Presets.js" as Presets

Item {
    id: harness
    width: 420
    height: 500
    function i18n(message, replacement) {
        return replacement === undefined ? message : message.replace("%1", replacement)
    }
    QtObject {
        id: testController
        property bool connected: true
        property bool portuguese: true
        property var settings: ({original: false, helpLevel: 1})
        property var snapshot: ({quality: {mode: "confirmed"}})
        property var values: ({mode: "anc"})
        property var catalog: ({
            mode: {label: "Modo de ruído", name: "Noise mode", kind: "enum", pt: "Descrição do modo.", en: "Mode help.",
                   options: [
                       {value: "anc", pt: "ANC", en: "ANC", tip: "Reduz ruídos.", help: "Reduces noise."},
                       {value: "ambient", pt: "Ambiente", en: "Ambient", tip: "Ouve o entorno.", help: "Hear surroundings."},
                       {value: "off", pt: "Desativado", en: "Off", tip: "Mantém isolamento.", help: "Passive isolation."}
                   ]}
        })
        function canEdit(key) { return connected && values[key] !== undefined }
        function label(key) { return catalog[key].label }
        function description(spec) { return portuguese ? spec.pt : spec.en }
        function text(pt, en) { return portuguese ? pt : en }
        function display(key, value) { return value }
    }
    Widget.Setting {
        id: row
        anchors.top: parent.top
        width: parent.width
        controller: testController
        setting: "mode"
    }
    SignalSpy { id: changed; target: row; signalName: "changed" }
    TestCase {
        name: "Setting"
        when: windowShown
        function findByText(item, text) {
            if (item.text === text)
                return item
            for (const child of item.children || []) {
                const result = findByText(child, text)
                if (result)
                    return result
            }
            return null
        }
        function init() {
            testController.connected = true
            testController.portuguese = true
            changed.clear()
        }
        function test_help_and_language() {
            compare(row.summary, "Descrição do modo.")
            const originalHeight = row.implicitHeight
            verify(!row.helpContent.visible)
            row.showHelp = true
            tryVerify(() => row.helpContent.visible && row.helpContent.text.includes("Ambiente · Ouve o entorno."))
            compare(row.implicitHeight, originalHeight)
            testController.portuguese = false
            compare(row.summary, "Mode help.")
            tryVerify(() => row.helpContent.text.includes("Ambient · Hear surroundings."))
            row.showHelp = false
        }
        function test_keyboard_mode_and_disabled() {
            const button = findByText(row, "Ambiente")
            verify(button)
            verify(button.enabled)
            button.forceActiveFocus()
            keyClick(Qt.Key_Space)
            compare(changed.count, 1)
            compare(changed.signalArguments[0][0], "ambient")
            testController.connected = false
            verify(!button.enabled)
        }
        function test_presets() {
            const profiles = Presets.presets()
            compare(profiles.length, 22)
            for (const profile of profiles) {
                if (profile.id !== "original")
                    compare(profile.changes.safesound, 1)
                else
                    verify(profile.effects.bypass)
                verify(profile.changes.hires === undefined)
                verify(profile.changes.source === undefined)
            }
        }
    }
}
