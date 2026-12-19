import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.plasma.components as PC
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: editor
    required property var controller
    required property var profile
    property var changes: ({})
    signal saved(var profile)
    signal cancelled()
    function edit(value) {
        name.text = value.name
        icon.text = value.icon
        favorite.checked = value.favorite
        changes = Object.assign({}, value.changes)
        outputPreset.text = value.effects?.output || ""
        inputPreset.text = value.effects?.input || ""
        condition.currentIndex = value.effects?.eq_condition === "studio" ? 2 : value.effects?.eq_condition === "anc" ? 1 : 0
        bypass.currentIndex = value.effects?.bypass === undefined ? 0 : value.effects.bypass ? 1 : 2
    }
    function update(key, value) {
        const copy = Object.assign({}, changes)
        if (value === undefined)
            delete copy[key]
        else
            copy[key] = value
        changes = copy
    }
    function effects() {
        const result = {}
        if (outputPreset.text.trim()) result.output = outputPreset.text.trim()
        if (inputPreset.text.trim()) result.input = inputPreset.text.trim()
        if (bypass.currentIndex) result.bypass = bypass.currentIndex === 1
        if (condition.currentIndex) result.eq_condition = condition.currentIndex === 1 ? "anc" : "studio"
        return result
    }
    Component.onCompleted: edit(profile)
    PC.TextField {
        id: name
        Layout.fillWidth: true
        placeholderText: i18n("Profile name")
        Accessible.name: placeholderText
        maximumLength: 100
    }
    PC.TextField {
        id: icon
        Layout.fillWidth: true
        placeholderText: i18n("Theme icon name")
        Accessible.name: placeholderText
        maximumLength: 100
    }
    PC.CheckBox {
        id: favorite
        text: i18n("Favorite")
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        text: i18n("Select the settings this profile changes. Unselected settings keep their current value.")
    }
    PC.Label { text: "EasyEffects"; font.bold: true }
    PC.TextField {
        id: outputPreset
        Layout.fillWidth: true
        placeholderText: "Nome do preset de saída · vazio preserva"
        Accessible.name: placeholderText
        maximumLength: 160
    }
    PC.TextField {
        id: inputPreset
        Layout.fillWidth: true
        placeholderText: "Nome do preset de entrada · vazio preserva"
        Accessible.name: placeholderText
        maximumLength: 160
    }
    PC.ComboBox {
        id: bypass
        Layout.fillWidth: true
        implicitWidth: 240
        model: ["Preservar processamento", "Ignorar processamento", "Ativar processamento"]
        Accessible.name: "Bypass global do EasyEffects"
    }
    PC.ComboBox {
        id: condition
        visible: outputPreset.text.startsWith("AKG N9 Hybrid - AutoEq ANC")
        Layout.fillWidth: true
        implicitWidth: 240
        model: ["EQ interno não confirmado", "Confirmo ANC e EQ padrão", "Confirmo ANC e Studio"]
        Accessible.name: "Condição da medição AutoEq"
    }
    Repeater {
        model: Object.keys(editor.controller.catalog).filter(key =>
            !editor.controller.catalog[key].readonly && key !== "source")
        ColumnLayout {
            id: entry
            required property string modelData
            readonly property var spec: editor.controller.catalog[modelData]
            readonly property bool included: editor.changes[modelData] !== undefined
            Layout.fillWidth: true
            PC.CheckBox {
                text: editor.controller.label(entry.modelData)
                checked: entry.included
                enabled: entry.included || editor.controller.values[entry.modelData] !== undefined
                onToggled: editor.update(entry.modelData, checked ? editor.controller.values[entry.modelData] : undefined)
            }
            Setting {
                Layout.fillWidth: true
                visible: entry.included
                setting: entry.modelData
                controller: editor.controller
                current: {
                    const value = editor.changes[entry.modelData]
                    if (entry.modelData === "audio3d" && value && value.type === undefined)
                        return {on: 0, type: editor.controller.values.audio3d?.type ?? 1}
                    return value
                }
                editable: true
                profileEdit: true
                onChanged: value => editor.update(entry.modelData, value)
            }
        }
    }
    RowLayout {
        PC.Button {
            text: i18n("Save profile")
            icon.name: "document-save"
            enabled: name.text.trim().length > 0
            onClicked: editor.saved({id: editor.profile.id, name: name.text.trim(), icon: icon.text || "audio-headphones",
                                    favorite: favorite.checked, changes: editor.changes, effects: editor.effects()})
        }
        PC.Button {
            text: i18n("Cancel")
            onClicked: editor.cancelled()
        }
    }
}
