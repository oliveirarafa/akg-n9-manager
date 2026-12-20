import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    signal imported()
    property var presets: ({})
    property string feedback: ""
    property var fileRequest: ({})

    function chooseFile(operation) {
        fileRequest = {op: operation, direction: direction.currentIndex === 0 ? "output" : "input",
                       name: name.currentText}
        picker.fileMode = operation === "system_preset_import" ? Dialogs.FileDialog.OpenFile : Dialogs.FileDialog.SaveFile
        picker.open()
    }

    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (!["system_preset_list", "system_preset_import", "system_preset_export"].includes(op))
                return
            if (result.presetLibrary)
                root.presets = result.presetLibrary
            root.feedback = result.ok ? result.presetLibraryMessage || "" :
                result.detail || i18n("Could not access the preset library.")
            if (op === "system_preset_import" && result.ok)
                root.imported()
        }
    }
    PC.Button {
        id: toggle
        text: i18n("Preset library")
        icon.name: "folder-music"
        checkable: true
        onToggled: if (checked && !root.controller.settings.demo) root.controller.send("system_preset_list")
    }
    ColumnLayout {
        visible: toggle.checked
        Layout.fillWidth: true
        PC.ComboBox {
            id: direction
            implicitWidth: Kirigami.Units.gridUnit * 13
            Layout.fillWidth: true
            implicitHeight: Kirigami.Units.gridUnit * 1.5
            model: [i18n("Output effects"), i18n("Input effects")]
            Accessible.name: i18n("Preset direction")
        }
        PC.ComboBox {
            id: name
            Layout.fillWidth: true
            implicitWidth: Kirigami.Units.gridUnit * 13
            implicitHeight: Kirigami.Units.gridUnit * 1.5
            model: root.presets[direction.currentIndex === 0 ? "output" : "input"] || []
            Accessible.name: i18n("Preset to export")
            displayText: currentIndex >= 0 ? currentText : i18n("No presets available")
        }
        Flow {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            PC.Button {
                text: i18n("Import preset")
                enabled: !root.controller.busy && !root.controller.settings.demo
                onClicked: root.chooseFile("system_preset_import")
                QQC.ToolTip.visible: hovered || activeFocus
                QQC.ToolTip.text: i18n("Adds a portable EasyEffects JSON preset without loading it.")
            }
            PC.Button {
                text: i18n("Export preset")
                enabled: !root.controller.busy && !root.controller.settings.demo && name.currentIndex >= 0
                onClicked: root.chooseFile("system_preset_export")
            }
            PC.ToolButton {
                icon.name: "view-refresh"
                Accessible.name: i18n("Refresh presets")
                enabled: !root.controller.busy && !root.controller.settings.demo
                onClicked: root.controller.send("system_preset_list")
            }
        }
        PC.Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
            visible: text.length > 0
            text: root.feedback
        }
    }
    Dialogs.FileDialog {
        id: picker
        title: i18n("Select a preset JSON file")
        nameFilters: [i18n("JSON files (*.json)")]
        defaultSuffix: "json"
        onAccepted: {
            const request = root.fileRequest
            root.controller.send(request.op, {file: selectedFile.toString(), direction: request.direction, name: request.name})
        }
    }
}
