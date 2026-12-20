import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import QtQuick.Dialogs as Dialogs
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.plasmoid

ColumnLayout {
    id: panel
    required property var controller
    required property var widget
    readonly property var settings: controller.settings
    property int page: widget.requestedPage
    property var savedProfiles: []
    property var editorProfile: null
    property var activeProfile: null
    property var prompt: ({})
    property var previous: ({})
    property var previousEffects: ({})
    property var lastReport: null
    property string feedback: ""
    property string identification: ""
    property string fileAction: ""
    property string previewFile: ""
    property var backupFiles: []
    property bool includeEnvironmentPreferences: false
    property bool loadedProfiles: false
    readonly property var defaults: controller.builtInProfiles
    readonly property var profiles: defaults.map(original => savedProfiles.find(p => p.id === original.id) || original)
        .filter(p => !savedProfiles.some(other => other.id === p.id))
        .concat(savedProfiles)
    readonly property var favorites: profiles.filter(p => p.favorite)
    readonly property var values: controller.values
    readonly property string profileName: activeProfile && controller.connected && matches(activeProfile.changes)
        ? nameOf(activeProfile) : i18n("Custom")
    readonly property bool hasBattery: controller.connected && values.battery !== undefined
    Layout.preferredWidth: settings.popupWidth
    Layout.minimumWidth: Math.min(settings.popupWidth, 330)
    Layout.preferredHeight: Math.min(Screen.desktopAvailableHeight * 0.88,
        Kirigami.Units.gridUnit * 35)
    Layout.minimumHeight: Kirigami.Units.gridUnit * 17
    spacing: Kirigami.Units.smallSpacing
    Keys.onEscapePressed: if (!confirmation.opened) widget.expanded = false

    function nameOf(profile) { return profile.pt ? controller.text(profile.pt, profile.name) : profile.name }
    function equal(a, b) {
        if (a === undefined || b === undefined)
            return a === b
        if (typeof b === "object" && b !== null)
            return Object.keys(b).every(k => a !== null && a[k] === b[k])
        return a === b
    }
    function matches(changes) { return Object.keys(changes).every(k => equal(values[k], changes[k])) }
    function ask(text, op, args) {
        prompt = {text: text, op: op, args: args}
        confirmation.open()
    }
    function change(key, value) {
        if (!controller.canEdit(key))
            return
        const spec = controller.catalog[key]
        const args = {changes: {[key]: value}}
        if (spec.confirm || (spec.requires_standard && values.hires === 1)) {
            let message = i18n("Apply the experimental setting %1?", controller.label(key))
            if (key === "hires")
                message = i18n("Changing Hi-Res will restart the AKG N9 Hybrid and temporarily interrupt audio. Continue?")
            if (key === "source")
                message = i18n("Changing audio source may interrupt the dongle connection. Continue?")
            args.confirmed = true
            ask(message, "set", args)
        } else {
            controller.send("set", args)
        }
    }
    function showProfile(profile) {
        activeProfile = null
        previewFile = ""
        controller.send("preview", {changes: profile.changes, effects: profile.effects || {}, profile: profile})
    }
    function saveProfile(profile) {
        const index = savedProfiles.findIndex(p => p.id === profile.id)
        const items = savedProfiles.slice()
        if (index < 0)
            items.push(profile)
        else
            items[index] = profile
        controller.send("profiles_save", {profiles: items})
        editorProfile = null
    }
    function fresh(id, name, icon, favorite, changes, effects) {
        return {id: id || ("profile-" + Date.now()), name: name, icon: icon, favorite: favorite, changes: changes, effects: effects || {}}
    }
    function file(op, save) {
        fileAction = op
        picker.fileMode = save ? Dialogs.FileDialog.SaveFile : Dialogs.FileDialog.OpenFile
        picker.open()
    }
    function effectValue(value) {
        return typeof value === "boolean" ? (value ? "Ativo" : "Desativado") : (value || "—")
    }
    function showDiff(result) {
        const keys = Object.keys(result.diff)
        const effectKeys = Object.keys(result.effectDiff || {})
        if (!keys.length && !effectKeys.length) {
            feedback = i18n("The current state already matches.")
            if (controller.currentRequest.profile)
                activeProfile = controller.currentRequest.profile
            return
        }
        let list = keys.map(k => controller.label(k) + " · " +
            controller.display(k, result.before[k]) + " → " + controller.display(k, result.diff[k]) +
            (controller.catalog[k].reboot ? " · " + i18n("Headset restart") : "") +
            (controller.catalog[k].experimental ? " · " + i18n("Experimental") : "")).concat(
                effectKeys.map(key => "EasyEffects · " + ({output: "Saída", input: "Entrada", bypass: "Bypass"})[key]
                    + " · " + effectValue(result.effectBefore[key]) + " → " + effectValue(result.effectDiff[key]))).join("\n")
        const condition = controller.currentRequest.effects?.eq_condition
        if (condition)
            list += condition === "studio"
                ? "\n\nConfirme que o preset interno Studio está ativo no fone."
                : "\n\nConfirme que o EQ interno do fone está no padrão da medição, sem Studio."
        if (previewFile)
            ask(list, "backup_apply", {file: previewFile, expected: result.diff, old: result.before, confirmed: true})
        else
            ask(list, "apply", {changes: controller.currentRequest.changes, expected: result.diff, old: result.before,
                               effects: controller.currentRequest.effects || {}, expectedEffects: result.effectDiff || {},
                               oldEffects: result.effectBefore || {}, profile: controller.currentRequest.profile, confirmed: true})
    }

    Connections {
        target: widget
        function onRequestedPageChanged() { panel.page = widget.requestedPage }
        function onExpandedChanged() {
            if (widget.expanded && !panel.loadedProfiles && !controller.inFlight)
                controller.send("profiles")
        }
    }
    Connections {
        target: panel.settings
        function onDemoChanged() {
            panel.savedProfiles = []
            panel.loadedProfiles = false
            panel.activeProfile = null
            panel.lastReport = null
        }
    }
    Connections {
        target: controller
        function onCompleted(op, result) {
            if (op !== "catalog" && op !== "profiles" && widget.expanded && !panel.loadedProfiles && !controller.inFlight) {
                Qt.callLater(() => controller.send("profiles"))
            }
            if (result.environmentPreview) {
                const preview = result.environmentPreview
                const lines = [
                    "Arquivos que serão restaurados: " + preview.available.length,
                    ...preview.available,
                    "\nArquivos existentes que serão preservados: " + preview.existing.length,
                    ...preview.existing
                ]
                if (preview.preferences && panel.includeEnvironmentPreferences)
                    lines.push("\nAs preferências portáteis deste widget serão substituídas.")
                if (preview.available.length || (preview.preferences && panel.includeEnvironmentPreferences))
                    panel.ask(lines.join("\n"), "environment_restore", {
                        file: controller.currentRequest.file, expected: preview.fingerprint, confirmed: true,
                        restorePreferences: panel.includeEnvironmentPreferences
                    })
                else
                    panel.feedback = "Todos os arquivos do backup já existem."
            }
            if (result.environmentExport) {
                const info = result.environmentExport
                panel.feedback = "Backup salvo. Presets incluídos: " + info.presets +
                    (info.omitted.length ? " · Presets fora do formato portátil: " + info.omitted.length : "")
            }
            if (result.environmentRestore) {
                const info = result.environmentRestore
                const failed = Object.keys(info.failed)
                panel.feedback = "Restaurados: " + info.restored.length + " · Preservados: " + info.preserved.length +
                    (failed.length ? " · Falhas: " + failed.join(", ") : "")
                if (info.restored.includes("Estado/profiles"))
                    panel.loadedProfiles = false
            }
            if (result.identification)
                panel.identification = result.identification
            if (result.preferences) {
                for (const key of Object.keys(result.preferences))
                    panel.settings[key] = result.preferences[key]
                if (op !== "environment_restore")
                    panel.feedback = i18n("Preferences imported")
            }
            if (result.profiles) {
                panel.savedProfiles = result.profiles
                panel.loadedProfiles = true
            }
            if (result.files)
                panel.backupFiles = result.files
            if (result.diff)
                panel.showDiff(result)
            if (result.report) {
                panel.previous = result.report.previous || {}
                const previousEffects = Object.assign({}, result.report.previousEffects || {})
                for (const pipeline of ["input", "output"]) {
                    if (!previousEffects[pipeline] || previousEffects[pipeline].startsWith("AKG N9 Hybrid - AutoEq ANC"))
                        delete previousEffects[pipeline]
                }
                panel.previousEffects = previousEffects
                panel.lastReport = result.report
                panel.feedback = result.ok ? i18n("Changes confirmed") : i18n("Some changes could not be confirmed")
                if (result.ok && controller.currentRequest.profile)
                    panel.activeProfile = controller.currentRequest.profile
                if (op !== "set" && panel.settings.notifications && panel.settings.profileAlerts && !panel.settings.demo)
                    controller.notification("AKG N9 Hybrid", panel.feedback)
            } else if (!result.ok && !["poll", "system_compare", "system_compare_status", "system_preset_list",
                                                   "system_preset_import", "system_preset_export", "system_preset_favorite",
                                                   "system_preset_duplicate", "system_preset_inspect"].includes(op) && result.state) {
                panel.feedback = controller.connection(result.state) + (result.detail ? " · " + result.detail : "")
            } else if (result.ok && (op === "export" || op === "profiles_export" || op === "profiles_import" || op === "preferences_export" || op === "system_diagnostics_export")) {
                panel.feedback = i18n("File operation completed")
            }
        }
    }
    Dialogs.FileDialog {
        id: picker
        title: i18n("Select a JSON file")
        nameFilters: [i18n("JSON files (*.json)")]
        defaultSuffix: "json"
        onAccepted: {
            panel.previewFile = panel.fileAction === "backup_preview" ? selectedFile.toString() : ""
            const args = {file: selectedFile.toString()}
            if (panel.fileAction === "preferences_export" || panel.fileAction === "environment_export") {
                args.settings = {}
                for (const key of controller.preferenceKeys)
                    args.settings[key] = panel.settings[key]
            }
            controller.send(panel.fileAction, args)
        }
    }
    QQC.Dialog {
        id: confirmation
        parent: QQC.Overlay.overlay || panel
        modal: true
        anchors.centerIn: parent
        width: Math.min(panel.width - 16, 510)
        title: i18n("Confirm changes")
        standardButtons: QQC.Dialog.Ok | QQC.Dialog.Cancel
        contentItem: QQC.ScrollView {
            implicitHeight: Math.min(diffText.implicitHeight + 12, 320)
            clip: true
            PC.Label {
                id: diffText
                width: confirmation.availableWidth
                text: panel.prompt.text || ""
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }
        }
        onAccepted: controller.send(panel.prompt.op, panel.prompt.args)
    }
    PC.Label {
        visible: panel.settings.demo
        text: i18n("Demonstration · simulated device")
        font.bold: true
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignHCenter
    }
    RowLayout {
        Layout.fillWidth: true
        Kirigami.Icon {
            source: "audio-headphones"
            color: Kirigami.Theme.highlightColor
            isMask: true
            implicitWidth: Kirigami.Units.iconSizes.medium
            implicitHeight: implicitWidth
        }
        ColumnLayout {
            Layout.fillWidth: true
            Kirigami.Heading { text: "AKG N9 Hybrid"; level: 2 }
            PC.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: controller.connection(controller.snapshot.state) +
                    (panel.values.source !== undefined && controller.connected
                     ? " · " + controller.display("source", panel.values.source) : "")
            }
        }
        PC.Label {
            font.weight: Font.DemiBold
            font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
            text: panel.hasBattery ? controller.display("battery", panel.values.battery) : "—"
            Accessible.name: i18n("Battery · %1", text)
        }
        PC.ToolButton {
            icon.name: "configure"
            text: i18n("Widget settings")
            display: QQC.AbstractButton.IconOnly
            onClicked: Plasmoid.internalAction("configure")?.trigger()
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
        }
    }
    PC.ProgressBar {
        Layout.fillWidth: true
        visible: panel.hasBattery
        from: 0
        to: 100
        value: panel.values.battery ?? 0
        Accessible.name: i18n("Battery")
    }
    PC.ComboBox {
        implicitWidth: Kirigami.Units.gridUnit * 12
        Layout.fillWidth: true
        model: [panel.profileName].concat(panel.favorites.map(p => panel.nameOf(p)))
        currentIndex: 0
        enabled: controller.connected && !controller.busy
        Accessible.name: i18n("Quick profile")
        onActivated: index => {
            if (index)
                panel.showProfile(panel.favorites[index - 1])
            currentIndex = 0
        }
    }
    RowLayout {
        Layout.fillWidth: true
        PC.TabBar {
            id: navigation
            Layout.fillWidth: true
            currentIndex: panel.page < 4 ? panel.page : -1
            Repeater {
                model: [
                    {short: i18n("Noise"), name: i18n("Noise control")},
                    {short: i18n("Audio"), name: i18n("Audio")},
                    {short: i18n("Calls"), name: i18n("Microphone and calls")},
                    {short: i18n("System"), name: i18n("System")}
                ]
                PC.TabButton {
                    required property int index
                    required property var modelData
                    text: modelData.short
                    Accessible.name: modelData.name
                    onClicked: panel.page = index
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: modelData.name
                }
            }
        }
        PC.ToolButton {
            text: i18n("More sections")
            icon.name: "application-menu"
            display: QQC.AbstractButton.IconOnly
            onClicked: sectionMenu.open()
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
            QQC.Menu {
                id: sectionMenu
                y: parent.height
                Repeater {
                    model: [i18n("Profiles"), i18n("Backup"), i18n("Diagnostics"), i18n("Help"), "Áudio do sistema", "Automações", "Aplicativos", "Histórico"]
                    QQC.MenuItem {
                        required property int index
                        required property string modelData
                        text: modelData
                        checkable: true
                        checked: panel.page === index + 4
                        onTriggered: panel.page = index + 4
                    }
                }
            }
        }
    }
    Flickable {
        id: scroll
        objectName: "sectionViewport"
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        contentHeight: body.implicitHeight
        contentWidth: width
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height
        onContentHeightChanged: returnToBounds()
        onHeightChanged: returnToBounds()
        ColumnLayout {
            id: body
            width: scroll.width
            spacing: Kirigami.Units.smallSpacing
            AutomationHistory {
                visible: panel.page === 11
                Layout.fillWidth: true
                controller: panel.controller
                profiles: panel.profiles
            }
            AppAudio {
                visible: panel.page === 10
                observing: panel.widget.expanded && panel.page === 10
                Layout.fillWidth: true
                controller: panel.controller
            }
            ContextSimulation {
                visible: panel.page === 9
                Layout.fillWidth: true
                controller: panel.controller
                profiles: panel.profiles
            }
            SystemAudio {
                visible: panel.page === 8
                Layout.fillWidth: true
                controller: panel.controller
            }
            Repeater {
                model: panel.page < 4 || panel.page === 7
                    ? Object.keys(controller.catalog).filter(key => panel.page === 7 || controller.catalog[key].tab === panel.page)
                    : []
                Setting {
                    required property string modelData
                    Layout.fillWidth: true
                    setting: modelData
                    controller: panel.controller
                    forceHelp: panel.page === 7
                    onChanged: value => panel.change(setting, value)
                }
            }
            ColumnLayout {
                visible: panel.page === 4 && !panel.editorProfile
                Layout.fillWidth: true
                EffectsComparison {
                    controller: panel.controller
                    Layout.fillWidth: true
                }
                PC.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: i18n("Built-in profiles are editable suggestions. Preview the differences before applying.")
                }
                PC.Button {
                    text: i18n("New profile")
                    onClicked: panel.editorProfile = panel.fresh("", "", "audio-headphones", true, {})
                }
                PC.Button {
                    text: i18n("Save current state as a profile")
                    enabled: controller.connected
                    onClicked: {
                        const changes = {}
                        for (const key of Object.keys(panel.values)) {
                            const spec = controller.catalog[key]
                            if (!spec.readonly && !spec.experimental && key !== "source")
                                changes[key] = panel.values[key]
                        }
                        panel.editorProfile = panel.fresh("", "", "audio-headphones", true, changes)
                    }
                }
                Repeater {
                    model: panel.page === 4 && !panel.editorProfile ? panel.profiles : []
                    ColumnLayout {
                        id: profileRow
                        required property var modelData
                        Layout.fillWidth: true
                        PC.Button {
                            Layout.fillWidth: true
                            text: panel.nameOf(profileRow.modelData)
                            icon.name: profileRow.modelData.icon
                            enabled: controller.connected && !controller.busy
                            onClicked: panel.showProfile(profileRow.modelData)
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.smallSpacing
                            PC.Button {
                                text: i18n("Edit")
                                onClicked: {
                                    const p = profileRow.modelData
                                    panel.editorProfile = panel.fresh(p.id, panel.nameOf(p), p.icon, p.favorite, p.changes, p.effects)
                                }
                            }
                            PC.Button {
                                text: i18n("Duplicate")
                                onClicked: {
                                    const p = profileRow.modelData
                                    panel.editorProfile = panel.fresh("", i18n("%1 copy", panel.nameOf(p)), p.icon, p.favorite, p.changes, p.effects)
                                }
                            }
                            PC.ToolButton {
                                visible: panel.savedProfiles.some(p => p.id === profileRow.modelData.id)
                                icon.name: "edit-delete"
                                text: i18n("Delete or restore preset")
                                onClicked: panel.ask(i18n("Remove the saved profile %1?", panel.nameOf(profileRow.modelData)),
                                    "profiles_save", {profiles: panel.savedProfiles.filter(p => p.id !== profileRow.modelData.id)})
                                QQC.ToolTip.visible: hovered || activeFocus
                                QQC.ToolTip.text: text
                            }
                            PC.ToolButton {
                                visible: panel.savedProfiles.findIndex(p => p.id === profileRow.modelData.id) > 0
                                icon.name: "go-up"
                                text: i18n("Move profile up")
                                onClicked: {
                                    const items = panel.savedProfiles.slice()
                                    const index = items.findIndex(p => p.id === profileRow.modelData.id)
                                    items.splice(index - 1, 0, items.splice(index, 1)[0])
                                    controller.send("profiles_save", {profiles: items})
                                }
                            }
                        }
                    }
                }
            }
            Loader {
                Layout.fillWidth: true
                active: panel.page === 4 && panel.editorProfile !== null
                sourceComponent: ProfileEditor {
                    controller: panel.controller
                    profile: panel.editorProfile || ({})
                    onCancelled: panel.editorProfile = null
                    onSaved: profile => panel.saveProfile(profile)
                }
            }
            ColumnLayout {
                visible: panel.page === 5
                Layout.fillWidth: true
                PC.Button {
                    text: i18n("Export device backup")
                    enabled: controller.connected && !controller.busy
                    onClicked: panel.file("export", true)
                }
                PC.Button {
                    text: i18n("Preview and restore device backup")
                    enabled: controller.connected && !controller.busy
                    onClicked: panel.file("backup_preview", false)
                }
                PC.Button {
                    text: i18n("List automatic backups")
                    enabled: !controller.busy
                    onClicked: controller.send("backup_list")
                }
                Repeater {
                    model: panel.backupFiles
                    PC.Button {
                        required property string modelData
                        text: new Date(Number(modelData.split("/").pop().split(".")[0]) / 1000000).toLocaleString()
                        enabled: controller.connected && !controller.busy
                        onClicked: {
                            panel.previewFile = "file://" + modelData.split("/").map(encodeURIComponent).join("/")
                            controller.send("backup_preview", {file: panel.previewFile})
                        }
                    }
                }
                PC.Button {
                    text: "Exportar ambiente de áudio"
                    enabled: !controller.busy && !panel.settings.demo
                    onClicked: panel.file("environment_export", true)
                }
                PC.Button {
                    text: "Restaurar ambiente de áudio"
                    enabled: !controller.busy && !panel.settings.demo
                    onClicked: panel.file("environment_preview", false)
                }
                PC.CheckBox {
                    text: "Também restaurar preferências do widget"
                    checked: panel.includeEnvironmentPreferences
                    onToggled: panel.includeEnvironmentPreferences = checked
                }
                PC.Button { text: i18n("Export profiles"); onClicked: panel.file("profiles_export", true) }
                PC.Button { text: i18n("Import profiles"); onClicked: panel.file("profiles_import", false) }
                PC.Button { text: i18n("Export widget preferences"); onClicked: panel.file("preferences_export", true) }
                PC.Button { text: i18n("Import widget preferences"); onClicked: panel.file("preferences_import", false) }
                PC.Button {
                    text: i18n("Preview restoration of previous values")
                    enabled: controller.connected && !controller.busy && (Object.keys(panel.previous).length || Object.keys(panel.previousEffects).length) &&
                             panel.previous.source === undefined
                    onClicked: {
                        panel.previewFile = ""
                        controller.send("preview", {changes: panel.previous, effects: panel.previousEffects})
                    }
                }
            }
            ColumnLayout {
                visible: panel.page === 6
                Layout.fillWidth: true
                AudioDiagnostics {
                    Layout.fillWidth: true
                    controller: panel.controller
                    onExportRequested: panel.file("system_diagnostics_export", true)
                }
                PC.Button {
                    text: i18n("Identify N9Ctrl")
                    enabled: !controller.busy
                    onClicked: controller.send("identify")
                }
                PC.Label {
                    visible: panel.identification.length > 0
                    Layout.fillWidth: true
                    text: panel.identification
                    wrapMode: Text.WrapAnywhere
                    textFormat: Text.PlainText
                }
                PC.Label {
                    Layout.fillWidth: true
                    textFormat: Text.PlainText
                    wrapMode: Text.WrapAnywhere
                    text: JSON.stringify(panel.settings.showRaw ? controller.snapshot.raw || {} : controller.diagnostic, null, 2)
                }
                PC.Label {
                    visible: panel.lastReport !== null
                    Layout.fillWidth: true
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    text: panel.lastReport ? [
                        i18n("Confirmed · %1", panel.lastReport.applied.map(controller.label).join(", ") || "—"),
                        i18n("Failed · %1", panel.lastReport.failed.map(controller.label).join(", ") || "—"),
                        i18n("Pending · %1", panel.lastReport.pending.map(controller.label).join(", ") || "—"),
                        panel.lastReport.detail
                    ].join("\n") : ""
                }
            }
        }
    }
    onPageChanged: scroll.contentY = 0
    PC.Label {
        visible: panel.feedback.length > 0
        Layout.fillWidth: true
        text: panel.feedback
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
        maximumLineCount: 3
        elide: Text.ElideRight
    }
    RowLayout {
        Layout.fillWidth: true
        PC.BusyIndicator {
            running: controller.busy
            visible: running
            implicitWidth: Kirigami.Units.iconSizes.small
            implicitHeight: implicitWidth
        }
        PC.Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: controller.busy ? i18n("Operation pending") :
                controller.snapshot.updated ? i18n("Last sync · %1", new Date(controller.snapshot.updated * 1000).toLocaleTimeString())
                                            : controller.connection(controller.snapshot.state)
        }
        PC.ToolButton {
            icon.name: "view-refresh"
            text: i18n("Refresh")
            display: QQC.AbstractButton.IconOnly
            enabled: !controller.busy
            onClicked: controller.poll(true)
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
        }
    }
}
