import QtQuick
import QtTest
import "../../package/contents/ui" as Widget

Item {
    id: scene
    width: 430
    height: 1320
    function i18n(message, replacement) {
        return replacement === undefined ? message : message.replace("%1", replacement)
    }

    QtObject {
        id: fake
        property bool inFlight: false
        property bool busy: false
        property var settings: ({demo: false})
        property var request: ({})
        signal completed(string op, var result)
        function send(op, options) { request = {op, options} }
        function label(key) { return key }
    }

    Widget.ContextSimulation {
        id: editor
        width: parent.width
        controller: fake
        profiles: [{id: "cinema", name: "Cinema"}, {id: "music", name: "Música"}]
    }

    TestCase {
        name: "ContextSimulation"
        when: windowShown
        function rule(name) {
            return {name, apps: "mpv", signal: "mpris", profile: "cinema", priority: 70}
        }
        function init() {
            editor.profiles = [{id: "cinema", name: "Cinema"}, {id: "music", name: "Música"}]
            editor.loaded = false
            fake.completed("context_rules", {ok: true, rules: [rule("Cinema")]})
            fake.request = {}
        }
        function test_retry_preserves_new_rule_draft() {
            const name = findChild(editor, "ruleName")
            const apps = findChild(editor, "ruleApps")
            const save = findChild(editor, "saveRule")
            name.text = "Nova"
            apps.text = "org.kde.konsole"
            verify(save.enabled)
            save.clicked()
            compare(fake.request.options.rules.length, 2)
            fake.completed("context_save", {ok: false, state: "busy", detail: "Ocupado"})
            compare(editor.editing, -1)
            compare(name.text, "Nova")
            compare(editor.ruleError, "Ocupado")
            save.clicked()
            compare(fake.request.options.rules.length, 2)
            compare(fake.request.options.rules[0].name, "Cinema")
            fake.completed("context_save", {ok: true, rules: fake.request.options.rules})
            compare(editor.editing, 1)
        }
        function test_refresh_cannot_replace_a_rule_by_index() {
            editor.load(0)
            findChild(editor, "ruleName").text = "Minha edição"
            fake.completed("context_rules", {ok: true, rules: [rule("Outra regra"), rule("Cinema")]})
            compare(findChild(editor, "ruleName").text, "Minha edição")
            verify(!findChild(editor, "saveRule").enabled)
            verify(!findChild(editor, "deleteRule").enabled)
            editor.load(1)
            verify(findChild(editor, "saveRule").enabled)
        }
        function test_failed_delete_keeps_selection() {
            editor.load(0)
            findChild(editor, "deleteRule").clicked()
            compare(fake.request.options.rules.length, 0)
            fake.completed("context_save", {ok: false, state: "busy"})
            compare(editor.editing, 0)
            compare(editor.rules.length, 1)
        }
        function test_rule_can_save_and_clear_its_own_timing() {
            editor.load(0)
            const checkbox = findChild(editor, "ruleTimingOverride")
            const timing = findChild(editor, "ruleTiming")
            const save = findChild(editor, "saveRule")
            verify(!timing.visible)
            checkbox.checked = true
            timing.activation = 2
            timing.release = 27
            timing.hold = 10
            save.clicked()
            compare(fake.request.options.rules[0].timing, {activation: 2, release: 27, hold: 10})
            fake.completed("context_save", {ok: true, rules: fake.request.options.rules})
            verify(checkbox.checked)
            compare(timing.release, 27)
            checkbox.checked = false
            save.clicked()
            verify(!("timing" in fake.request.options.rules[0]))
        }
        function test_reordering_profiles_preserves_rule_target() {
            editor.load(0)
            const target = findChild(editor, "ruleProfile")
            compare(target.currentIndex, 0)
            editor.profiles = [{id: "music", name: "Música"}, {id: "cinema", name: "Cinema"}]
            tryCompare(target, "currentIndex", 1)
            findChild(editor, "saveRule").clicked()
            compare(fake.request.options.rules[0].profile, "cinema")
        }
        function test_automation_notice_preferences_and_partial_result() {
            const settings = {enabled: true, kwin: true, apply: true, activation: 5, release: 20, hold: 30}
            fake.completed("context_monitor_status", {monitor: {settings, automationError: "Falha parcial",
                automationReport: {applied: ["mode"], failed: ["limiter"], pending: ["voice_prompt"]}}})
            const summary = findChild(editor, "automationResult")
            verify(summary.text.includes("Confirmados · mode"))
            verify(summary.text.includes("Falharam · limiter"))
            verify(summary.text.includes("Pendentes · voice_prompt"))
            findChild(editor, "notifyAutomationFailed").checked = true
            findChild(editor, "saveObservation").clicked()
            compare(fake.request.options.settings.notify_failed, true)
            compare(fake.request.options.settings.notify_applied, false)
            compare(fake.request.options.settings.notify_restored, false)
        }
        function test_observation_refresh_preserves_editor() {
            const settings = {enabled: true, kwin: true, apply: false, activation: 5, release: 20, hold: 30}
            const signals = [{kind: "open", app: "org.kde.konsole"}]
            fake.completed("context_monitor_status", {monitor: {settings, signals, kwinReady: true}})
            const apps = findChild(editor, "pauseAppSelector")
            const model = apps.model
            const name = findChild(editor, "ruleName")
            name.forceActiveFocus()
            keyClick(Qt.Key_E)
            fake.completed("context_monitor_status", {monitor: {settings, signals, kwinReady: true, updated: 12}})
            verify(apps.model === model)
            verify(name.activeFocus)
            compare(name.text, "e")
            apps.activated(0)
            compare(fake.request.op, "context_monitor_pause")
            compare(fake.request.options.app, "org.kde.konsole")
        }
    }
}
