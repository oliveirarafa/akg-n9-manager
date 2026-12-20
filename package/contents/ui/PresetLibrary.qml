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
                                    "system_preset_favorite", "system_preset_duplicate", "system_preset_inspect"]
    property string feedback: ""
    property var fileRequest: ({})
    property var inspection: ({})
    property var compressorInspection: ({})
    property var rnnoiseInspection: ({})

    function copyLabel(source) {
        return source.startsWith("AKG N9 Hybrid - AutoEq ANC") && source.endsWith(" Studio")
            ? source.slice(0, -7) + i18n(" - Copy") + " Studio" : source + i18n(" - Copy")
    }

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
            if (result.presetInspection) {
                root.inspection = result.presetInspection
                gainCopyName.text = root.copyLabel(root.inspection.name)
                bandChoice.currentIndex = 0
                gainEdit.resetFields()
                gainEdit.open()
            }
            if (result.compressorInspection) {
                root.compressorInspection = result.compressorInspection
                compressorName.text = root.copyLabel(root.compressorInspection.name)
                compressorEdit.resetFields()
                compressorEdit.open()
            }
            if (result.rnnoiseInspection) {
                const source = result.rnnoiseInspection
                root.rnnoiseInspection = source
                rnnoiseName.text = root.copyLabel(source.name)
                useVad.checked = source.values["enable-vad"]
                vadThreshold.text = source.values["vad-thres"].toLocaleString(Qt.locale(), "f", 2)
                rnnoiseEdit.open()
            }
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
                    copyName.text = root.copyLabel(source)
                    duplicate.open()
                }
            }
            PC.Button {
                text: i18n("Edit EQ gain")
                enabled: name.currentIndex >= 0 && !root.controller.busy && !root.controller.settings.demo
                onClicked: root.controller.send("system_preset_inspect", {direction: root.pipeline, name: name.currentValue})
            }
            PC.Button {
                text: i18n("Edit compressor")
                enabled: name.currentIndex >= 0 && !root.controller.busy && !root.controller.settings.demo
                onClicked: root.controller.send("system_preset_inspect",
                    {direction: root.pipeline, name: name.currentValue, effect: "compressor"})
            }
            PC.Button {
                text: i18n("Edit RNNoise")
                visible: root.pipeline === "input"
                enabled: name.currentIndex >= 0 && !root.controller.busy && !root.controller.settings.demo
                onClicked: root.controller.send("system_preset_inspect",
                    {direction: root.pipeline, name: name.currentValue, effect: "rnnoise"})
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
        id: gainEdit
        parent: QQC.Overlay.overlay || root
        anchors.centerIn: parent
        modal: true
        title: i18n("Equalizer settings")
        function resetFields() {
            const band = bandChoice.model[bandChoice.currentIndex]
            frequencyField.text = band?.frequency === undefined ? "" : Number(band.frequency).toLocaleString(Qt.locale(), "f", 2)
            qualityField.text = band?.q === undefined ? "" : Number(band.q).toLocaleString(Qt.locale(), "f", 2)
            attenuation.value = band?.index === null ? 1 : 0
        }
        standardButtons: QQC.Dialog.Save | QQC.Dialog.Cancel
        contentItem: ColumnLayout {
            implicitWidth: Kirigami.Units.gridUnit * 16
            PC.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: i18n("Adjust the input gain or tune one band. The change is saved as a copy.")
            }
            PC.TextField {
                id: gainCopyName
                Layout.fillWidth: true
                maximumLength: 140
                Accessible.name: i18n("Name for the copy")
            }
            PC.ComboBox {
                id: bandChoice
                Layout.fillWidth: true
                implicitWidth: Kirigami.Units.gridUnit * 14
                implicitHeight: Kirigami.Units.gridUnit * 1.5
                model: (root.inspection.gain >= -35 ? [{label: i18n("Input gain"), gain: root.inspection.gain, index: null}] : [])
                    .concat((root.inspection.bands || []).map(item =>
                        ({label: i18n("Band %1 · %2 Hz", item.index + 1, item.frequency), gain: item.gain, index: item.index, frequency: item.frequency, q: item.q})))
                textRole: "label"
                Accessible.name: i18n("Gain to edit")
                onActivated: gainEdit.resetFields()
            }
            RowLayout {
                visible: bandChoice.model[bandChoice.currentIndex]?.index != null
                PC.Label { text: i18n("Hz") }
                PC.TextField {
                    id: frequencyField
                    Layout.fillWidth: true
                    Accessible.name: i18n("Center frequency in Hz")
                    validator: DoubleValidator { bottom: 10; top: 24000; decimals: 2; notation: DoubleValidator.StandardNotation }
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: i18n("Center frequency in Hz")
                }
                PC.Label { text: "Q" }
                PC.TextField {
                    id: qualityField
                    Layout.fillWidth: true
                    Accessible.name: i18n("Band Q")
                    validator: DoubleValidator { bottom: 0; top: 100; decimals: 2; notation: DoubleValidator.StandardNotation }
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: i18n("Q controls the width of the band. A higher Q makes the adjustment narrower.")
                }
            }
            QQC.SpinBox {
                id: attenuation
                readonly property real currentGain: bandChoice.model[bandChoice.currentIndex]?.gain ?? 0
                from: bandChoice.model[bandChoice.currentIndex]?.index == null ? 1 : 0
                to: Math.max(from, Math.min(12, Math.floor(attenuation.currentGain + 36)))
                editable: true
                Accessible.name: i18n("Additional attenuation in dB")
            }
            PC.Label {
                text: i18n("%1 dB → %2 dB", attenuation.currentGain,
                           (attenuation.currentGain - attenuation.value).toFixed(2))
            }
        }
        onAccepted: {
            const band = bandChoice.model[bandChoice.currentIndex]
            const request = {direction: root.inspection.direction, name: root.inspection.name, copyName: gainCopyName.text.trim(),
                             attenuation: attenuation.value, band: band?.index, expected: root.inspection.fingerprint}
            if (band?.index != null) {
                if (!frequencyField.acceptableInput || !qualityField.acceptableInput) {
                    root.feedback = i18n("Enter a valid frequency and Q.")
                    return
                }
                const frequency = Number.fromLocaleString(Qt.locale(), frequencyField.text)
                const quality = Number.fromLocaleString(Qt.locale(), qualityField.text)
                if (frequency !== Number(band.frequency.toFixed(2)))
                    request.frequency = frequency
                if (quality !== Number(band.q.toFixed(2)))
                    request.quality = quality
            }
            root.controller.send("system_preset_duplicate", request)
        }
    }
    QQC.Dialog {
        id: compressorEdit
        parent: QQC.Overlay.overlay || root
        anchors.centerIn: parent
        modal: true
        title: i18n("Compressor settings")
        standardButtons: QQC.Dialog.Save | QQC.Dialog.Cancel
        function resetFields() {
            for (let index = 0; index < compressorFields.count; index++) {
                const row = compressorFields.itemAt(index)
                row.field.text = root.compressorInspection.values[row.modelData.key].toLocaleString(Qt.locale(), "f", 2)
            }
        }
        contentItem: ColumnLayout {
            implicitWidth: Kirigami.Units.gridUnit * 16
            PC.TextField {
                id: compressorName
                Layout.fillWidth: true
                maximumLength: 140
                Accessible.name: i18n("Name for the copy")
            }
            Repeater {
                id: compressorFields
                model: [
                    {key: "threshold", label: i18n("Threshold (dB)"), min: -60, max: 0,
                     help: i18n("A lower threshold compresses more of the signal.")},
                    {key: "ratio", label: i18n("Compression ratio"), min: 1, max: 100,
                     help: i18n("With a 2:1 ratio, an increase of 2 dB above the threshold becomes 1 dB.")},
                    {key: "attack", label: i18n("Attack (ms)"), min: 0, max: 2000,
                     help: i18n("A shorter attack reacts faster to peaks. A longer attack lets more of the initial hit through.")},
                    {key: "release", label: i18n("Release (ms)"), min: 0, max: 5000,
                     help: i18n("A shorter release restores gain faster. A longer release can smooth changes between peaks.")}
                ]
                RowLayout {
                    id: parameter
                    required property var modelData
                    property alias field: valueField
                    Layout.fillWidth: true
                    PC.Label { text: parameter.modelData.label; Layout.fillWidth: true }
                    PC.TextField {
                        id: valueField
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                        validator: DoubleValidator {
                            bottom: parameter.modelData.min
                            top: parameter.modelData.max
                            decimals: 2
                            notation: DoubleValidator.StandardNotation
                        }
                        Accessible.name: parameter.modelData.label
                        QQC.ToolTip.visible: hovered || activeFocus
                        QQC.ToolTip.text: parameter.modelData.help
                    }
                }
            }
        }
        onAccepted: {
            const source = root.compressorInspection
            const updates = {}
            for (let index = 0; index < compressorFields.count; index++) {
                const row = compressorFields.itemAt(index)
                if (!row.field.acceptableInput) {
                    root.feedback = i18n("Enter valid compressor settings.")
                    return
                }
                const key = row.modelData.key
                const value = Number.fromLocaleString(Qt.locale(), row.field.text)
                if (value !== Number(source.values[key].toFixed(2)))
                    updates[key] = value
            }
            if (!Object.keys(updates).length) {
                root.feedback = i18n("Change at least one compressor setting.")
                return
            }
            root.controller.send("system_preset_duplicate", {direction: source.direction, name: source.name,
                copyName: compressorName.text.trim(), expected: source.fingerprint, compression: updates})
        }
    }
    QQC.Dialog {
        id: rnnoiseEdit
        parent: QQC.Overlay.overlay || root
        anchors.centerIn: parent
        modal: true
        title: i18n("RNNoise voice activity detection")
        standardButtons: QQC.Dialog.Save | QQC.Dialog.Cancel
        contentItem: ColumnLayout {
            implicitWidth: Kirigami.Units.gridUnit * 16
            PC.TextField {
                id: rnnoiseName
                Layout.fillWidth: true
                maximumLength: 140
                Accessible.name: i18n("Name for the copy")
            }
            PC.CheckBox {
                id: useVad
                text: i18n("Enable voice activity detection")
            }
            PC.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: i18n("A higher threshold requires stronger evidence of speech. Quiet syllables may be cut.")
            }
            PC.Label { text: i18n("Voice detection threshold (%)") }
            PC.TextField {
                id: vadThreshold
                Layout.fillWidth: true
                enabled: useVad.checked
                validator: DoubleValidator { bottom: 0; top: 100; decimals: 2; notation: DoubleValidator.StandardNotation }
                Accessible.name: i18n("Voice detection threshold (%)")
            }
        }
        onAccepted: {
            if (!vadThreshold.acceptableInput) {
                root.feedback = i18n("Enter a valid voice detection threshold.")
                return
            }
            const source = root.rnnoiseInspection
            root.controller.send("system_preset_duplicate", {direction: source.direction, name: source.name,
                copyName: rnnoiseName.text.trim(), expected: source.fingerprint,
                voiceDetection: {"enable-vad": useVad.checked,
                                 "vad-thres": Number.fromLocaleString(Qt.locale(), vadThreshold.text)}})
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
