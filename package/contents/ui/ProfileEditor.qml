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
    }
    function update(key, value) {
        const copy = Object.assign({}, changes)
        if (value === undefined)
            delete copy[key]
        else
            copy[key] = value
        changes = copy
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
                                    favorite: favorite.checked, changes: editor.changes})
        }
        PC.Button {
            text: i18n("Cancel")
            onClicked: editor.cancelled()
        }
    }
}
