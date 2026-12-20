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
    property var favorites: ({})
    property string selected: ""
    readonly property string pipeline: direction.currentIndex === 0 ? "output" : "input"
    readonly property var favoriteNames: favorites[pipeline] || []
    readonly property var names: presets[pipeline] || []
    readonly property var actions: ["system_preset_list", "system_preset_import", "system_preset_export",
                                    "system_preset_favorite", "system_preset_duplicate"]
    property string feedback: ""
    property var fileRequest: ({})

    function chooseFile(operation) {
        fileRequest = {op: operation, direction: pipeline, name: name.currentValue}
        picker.fileMode = operation === "system_preset_import" ? Dialogs.FileDialog.OpenFile : Dialogs.FileDialog.SaveFile
        picker.open()
    }

    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (!root.actions.includes(op))
                return
            if (result.presetLibrary)
                root.presets = result.presetLibrary
            if (result.presetFavorites)
                root.favorites = result.presetFavorites
            root.feedback = result.ok ? result.presetLibraryMessage || "" :
                result.detail || i18n("Could not access the preset library.")
            if (["system_preset_import", "system_preset_duplicate"].includes(op) && result.ok)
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
            onActivated: root.selected = ""
        }
        PC.ComboBox {
            id: name
            Layout.fillWidth: true
            implicitWidth: Kirigami.Units.gridUnit * 13
            implicitHeight: Kirigami.Units.gridUnit * 1.5
            model: [...root.names].sort((a, b) => Number(root.favoriteNames.includes(b)) - Number(root.favoriteNames.includes(a)))
                .map(value => ({value, label: root.favoriteNames.includes(value) ? "★ " + value : value}))
            textRole: "label"
            valueRole: "value"
            currentValue: root.names.includes(root.selected) ? root.selected : valueAt(0)
            onActivated: root.selected = currentValue
            Accessible.name: i18n("Preset")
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
                objectName: "presetFavorite"
                readonly property bool favorite: root.favoriteNames.includes(name.currentValue)
                icon.name: favorite ? "rating" : "rating-unrated"
                Accessible.name: favorite ? i18n("Remove preset from favorites") : i18n("Favorite preset")
                QQC.ToolTip.visible: hovered || activeFocus
                QQC.ToolTip.text: Accessible.name
                enabled: name.currentIndex >= 0 && !root.controller.busy && !root.controller.settings.demo
                onClicked: {
                    root.selected = name.currentValue
                    root.controller.send("system_preset_favorite",
                        {direction: root.pipeline, name: name.currentValue, favorite: !favorite})
                }
            }
            PC.Button {
                text: i18n("Duplicate preset")
                enabled: name.currentIndex >= 0 && !root.controller.busy && !root.controller.settings.demo
                onClicked: {
                    const source = name.currentValue
                    root.fileRequest = {direction: root.pipeline, name: source}
                    copyName.text = source.startsWith("AKG N9 Hybrid - AutoEq ANC") && source.endsWith(" Studio")
                        ? source.slice(0, -7) + i18n(" - Copy") + " Studio" : source + i18n(" - Copy")
                    duplicate.open()
                }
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
    QQC.Dialog {
        id: duplicate
        parent: QQC.Overlay.overlay || root
        anchors.centerIn: parent
        modal: true
        title: i18n("Name for the copy")
        standardButtons: QQC.Dialog.Ok | QQC.Dialog.Cancel
        contentItem: PC.TextField {
            id: copyName
            implicitWidth: Kirigami.Units.gridUnit * 15
            maximumLength: 140
            Accessible.name: i18n("Name for the copy")
        }
        onAccepted: root.controller.send("system_preset_duplicate",
            {direction: root.fileRequest.direction, name: root.fileRequest.name, copyName: copyName.text.trim()})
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
