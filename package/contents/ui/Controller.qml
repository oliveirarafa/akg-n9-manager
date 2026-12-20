import QtQuick
import QtCore
import org.kde.plasma.plasma5support as Support

Item {
    id: root
    required property var settings
    property bool expanded: false
    property bool inFlight: false
    property var queued: null
    readonly property bool backgroundOperation: ["poll", "profiles", "context_monitor_status", "system_apps", "system_compare_status"].includes(operation)
    readonly property bool busy: queued !== null || (inFlight && !backgroundOperation)
    property var snapshot: ({state: "starting", values: {}, quality: {}})
    property var catalog: ({})
    property var preferenceKeys: []
    property var builtInProfiles: []
    property var diagnostic: ({})
    property var panelState: ({})
    property var effectsBypass: null
    property string comparisonError: ""
    readonly property string panelProfileName: {
        const profile = panelState.profile
        return profile ? text(profile.pt || profile.name, profile.name) : ""
    }
    readonly property string automationLabel: {
        switch (panelState.automation) {
        case "active": return i18n("Automation enabled")
        case "paused": return i18n("Automation paused")
        case "observing": return i18n("Observing activities")
        default: return ""
        }
    }
    property var operation: ""
    property var currentRequest: ({})
    property var batteryAlerts: ({})
    readonly property bool connected: snapshot.state === "connected"
    readonly property int normalPollInterval: expanded ? settings.foreground : Math.min(settings.background, settings.fullInterval)
    readonly property int pollInterval: snapshot.state === "dongle"
        ? Math.min(normalPollInterval, 10)
        : ["offline", "timeout"].includes(snapshot.state)
            ? Math.min(normalPollInterval, Math.max(10, snapshot.backoff || 10))
            : normalPollInterval
    property var values: ({})
    readonly property bool portuguese: settings.language === "pt" ||
        (settings.language === "auto" && Qt.locale().name.startsWith("pt"))
    signal completed(string operation, var result)
    signal notification(string title, string message)

    function text(pt, en) { return portuguese ? pt : en }
    function label(key) { return catalog[key] ? text(catalog[key].label, catalog[key].name) : key }
    function description(spec) { return text(spec.pt, spec.en) }
    function display(key, value) {
        if (value === undefined || value === null)
            return i18n("Unavailable")
        const spec = catalog[key]
        if (!spec)
            return String(value)
        if (spec.kind === "pair" && !value.on)
            return i18n("Off")
        if (spec.options) {
            const choice = spec.options.find(entry => entry.value === (spec.field ? value[spec.field] : value))
            if (choice)
                return text(choice.pt, choice.en)
        }
        if (spec.field)
            return String(value[spec.field]) + (key === "auto_off" ? i18n(" min") : "")
        return key === "battery" ? value + "%" : String(value)
    }
    function encoded(request) {
        const bytes = encodeURIComponent(JSON.stringify(request))
        let hex = ""
        for (let i = 0; i < bytes.length; i++) {
            if (bytes[i] === "%") {
                hex += bytes.slice(i + 1, i + 3).toLowerCase()
                i += 2
            } else {
                hex += bytes.charCodeAt(i).toString(16).padStart(2, "0")
            }
        }
        return hex
    }
    function send(op, options) {
        const request = Object.assign({
            op: op, demo: settings.demo, scenario: settings.scenario,
            executable: settings.executable, experimental: settings.experimental,
            combination: settings.combination, smart: settings.smart,
            retention: settings.retention, panelProfile: settings.panelProfile, panelMic: settings.panelMic
        }, options || {})
        if (inFlight) {
            if (!["poll", "context_monitor_status", "system_compare_status"].includes(op) && !queued && backgroundOperation)
                queued = request
            return
        }
        startRequest(request)
    }
    function startRequest(request) {
        operation = request.op
        currentRequest = request
        inFlight = true
        command.connectSource(commandFor(request))
    }
    function commandFor(request) {
        const directory = StandardPaths.writableLocation(StandardPaths.GenericDataLocation).toString()
        const helper = decodeURIComponent(directory.startsWith("file://") ? directory.slice(7) : directory) + "/akg-n9-manager/manager.py"
        const quoted = "'" + helper.replace(/'/g, "'\\''") + "'"
        return quoted + " " + encoded(request)
    }
    function poll(force) {
        send("poll", {full: expanded, force: force, interval: pollInterval,
                     fullInterval: settings.fullInterval})
    }
    function canEdit(key) {
        const spec = catalog[key]
        return connected && !busy && spec && !spec.readonly && values[key] !== undefined &&
            (!spec.mode || values.mode === spec.mode) &&
            (!spec.experimental || settings.experimental) &&
            (key !== "smart_talk" || values.source === 0 || settings.smart) &&
            (!spec.requires_standard || values.hires === 0 || settings.combination)
    }
    function checkNotifications(previous, next) {
        if (settings.demo || !settings.notifications)
            return
        if (settings.connectionAlerts && previous.state !== "starting" && previous.state !== next.state)
            notification("AKG N9 Hybrid", connection(next.state))
        if (!settings.batteryAlerts || next.state !== "connected" || next.values.battery === undefined)
            return
        let fired = batteryAlerts
        for (const threshold of [settings.warning, settings.critical, settings.reserve]) {
            if (next.values.battery >= threshold + 3)
                fired[threshold] = false
            if (next.values.battery < threshold && !fired[threshold]) {
                fired[threshold] = true
                notification("AKG N9 Hybrid", i18n("Low battery · %1%", next.values.battery))
            }
        }
        batteryAlerts = fired
    }
    function connection(state) {
        switch (state) {
        case "connected": return i18n("Connected")
        case "reconnecting": return i18n("Reconnecting")
        case "missing_backend": return i18n("N9Ctrl or its helper was not found")
        case "permission": return i18n("USB access denied. Check the N9Ctrl udev rule.")
        case "dongle": return i18n("USB dongle unavailable")
        case "offline": return i18n("Headset did not respond")
        case "timeout": return i18n("Communication timed out")
        case "incompatible": return i18n("Incompatible N9Ctrl response")
        case "busy": return i18n("Another instance is using the dongle")
        case "restricted": return i18n("This setting requires a compatible mode or experimental permission")
        case "changed": return i18n("Device state changed. Preview again.")
        case "unsupported": return i18n("This setting is unavailable")
        case "starting": return i18n("Reading headset")
        default: return i18n("Operation failed")
        }
    }
    Support.DataSource {
        id: command
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            let result
            try {
                result = JSON.parse(data.stdout)
            } catch (error) {
                result = {ok: false, state: Number(data["exit code"]) === 127 || !data.stdout ? "missing_backend" : "incompatible",
                          detail: data.stderr || String(error)}
            }
            const finished = root.operation
            const pending = root.queued
            root.inFlight = false
            if (root.currentRequest.demo !== root.settings.demo || root.currentRequest.scenario !== root.settings.scenario) {
                root.queued = null
                Qt.callLater(() => root.poll(true))
                return
            }
            if (result.catalog) {
                root.catalog = result.catalog
                root.preferenceKeys = result.preferenceKeys
                if (result.builtInProfiles)
                    root.builtInProfiles = result.builtInProfiles
            }
            if (result.diagnostic)
                root.diagnostic = result.diagnostic
            if (result.panel)
                root.panelState = result.panel
            if (result.effects)
                root.effectsBypass = result.effects.bypass ?? null
            if (finished === "system_compare") {
                if (result.ok)
                    root.comparisonError = ""
                else if (result.state === "changed")
                    root.comparisonError = i18n("EasyEffects changed externally. Select A or B again.")
                else if (result.state === "effects_offline")
                    root.comparisonError = i18n("EasyEffects bypass unavailable.")
                else if (result.state === "unconfirmed")
                    root.comparisonError = i18n("EasyEffects did not confirm the comparison change.")
                else
                    root.comparisonError = result.detail || root.connection(result.state)
            }
            const next = result.state === "busy" ? result.cached : result
            if (next && (next.values !== undefined || root.operation === "poll" || next.state === "reconnecting") && next.state) {
                checkNotifications(root.snapshot, next)
                if (next.values && JSON.stringify(next.values) !== JSON.stringify(root.values))
                    root.values = next.values
                root.snapshot = next.values ? next : Object.assign({values: root.values}, next)
            }
            if (pending) {
                root.startRequest(pending)
                root.queued = null
            }
            root.completed(finished, result)
        }
    }
    Timer {
        interval: 1000 * root.pollInterval
        repeat: true
        running: true
        onTriggered: root.poll(false)
    }
    onExpandedChanged: if (expanded && Object.keys(catalog).length) poll(false)
    Connections {
        target: root.settings
        function onDemoChanged() {
            root.values = {}
            root.panelState = {}
            root.effectsBypass = null
            root.comparisonError = ""
            root.snapshot = {state: "starting", values: {}, quality: {}}
            root.poll(true)
        }
        function onScenarioChanged() { root.poll(true) }
    }
    Component.onCompleted: send("catalog")
    onCompleted: (op, result) => {
        if (op === "catalog")
            Qt.callLater(() => send("context_monitor_status"))
        else if (op === "context_monitor_status" && snapshot.state === "starting")
            Qt.callLater(() => poll(true))
    }
}
