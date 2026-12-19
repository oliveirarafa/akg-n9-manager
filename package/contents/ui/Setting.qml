import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: row
    spacing: Kirigami.Units.smallSpacing
    required property var controller
    required property string setting
    property var current: controller.values[setting]
    property bool editable: controller.canEdit(setting)
    property bool forceHelp: false
    property bool showHelp: false
    readonly property alias helpContent: details
    property bool profileEdit: false
    readonly property var spec: controller.catalog[setting] || ({})
    readonly property var options: spec.options || []
    readonly property string summary: controller.description(spec) || ""
    readonly property var selected: options.find(o => o.value === (spec.field && current ? current[spec.field] : current))
    readonly property bool available: current !== undefined
    signal changed(var value)

    Kirigami.Separator {
        Layout.fillWidth: true
        visible: !row.profileEdit
        opacity: 0.45
    }

    function pair(on, value) { return {on: on ? 1 : 0, [spec.field]: value} }
    function optionName(option) { return controller.text(option.pt, option.en) }
    function optionHelp(option) { return controller.text(option.tip, option.help) }

    RowLayout {
        Layout.fillWidth: true
        PC.Label {
            Layout.maximumWidth: Math.max(100, row.width - info.width - (toggle.visible ? toggle.width : 0) - 3 * Kirigami.Units.smallSpacing)
            wrapMode: Text.WordWrap
            text: row.controller.label(row.setting) +
                (row.controller.settings.original && row.controller.portuguese ? " · " + row.spec.name : "")
            font.weight: Font.Medium
        }
        PC.ToolButton {
            id: info
            visible: !row.forceHelp
            icon.name: "help-about"
            icon.width: Kirigami.Units.iconSizes.small
            icon.height: Kirigami.Units.iconSizes.small
            opacity: hovered || activeFocus || checked ? 1 : 0.72
            text: i18n("Help for %1", row.controller.label(row.setting))
            display: QQC.AbstractButton.IconOnly
            Accessible.name: text
            checkable: true
            checked: row.showHelp
            onClicked: row.showHelp = !row.showHelp
            QQC.ToolTip.visible: !row.showHelp && (hovered || activeFocus)
            QQC.ToolTip.text: row.controller.settings.helpLevel === 0 ? text :
                row.controller.settings.helpLevel === 2 ? row.helpText : row.summary
            QQC.ToolTip.delay: Kirigami.Units.toolTipDelay
        }
        Item { Layout.fillWidth: true }
        PC.Switch {
            id: toggle
            visible: !row.forceHelp && row.available && (row.spec.kind === "toggle" || row.spec.kind === "pair")
            enabled: row.editable
            checked: row.spec.field ? !!row.current?.on : row.current === 1
            text: ""
            Accessible.name: row.controller.label(row.setting)
            onToggled: {
                const next = checked
                checked = Qt.binding(() => row.spec.field ? !!row.current?.on : row.current === 1)
                row.changed(row.spec.field ? row.pair(next, row.current[row.spec.field]) : next ? 1 : 0)
            }
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: checked ? i18n("On") : i18n("Off")
        }

    }
    PC.Label {
        Layout.fillWidth: true
        visible: row.forceHelp
        text: row.helpText
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
    }
    readonly property string restriction: !forceHelp && !profileEdit && controller.connected && available &&
        !spec.readonly && !editable && !controller.busy
        ? (spec.mode ? i18n("Select %1 to adjust", controller.display("mode", spec.mode))
                     : i18n("Unavailable with the current settings")) : ""
    readonly property string helpText: [summary, restriction].filter(Boolean).concat(options
        .filter(option => optionHelp(option) !== summary)
        .map(option => optionName(option) + " · " + optionHelp(option))).join("\n\n")
    QQC.Popup {
        id: helpPopup
        visible: row.showHelp
        focus: true
        width: Math.min(row.width, Kirigami.Units.gridUnit * 23)
        y: info.height
        margins: Kirigami.Units.smallSpacing
        onClosed: row.showHelp = false
        contentItem: PC.Label {
            id: details
            text: row.helpText
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }
    }
    PC.Label {
        Layout.fillWidth: true
        visible: !row.forceHelp && !row.profileEdit && (!row.available || !row.controller.connected || !!row.spec.readonly)
        text: {
            const quality = row.controller.snapshot.quality?.[row.setting]
            if (!row.available)
                return quality === "unknown" ? i18n("Unknown value") : i18n("Unavailable")
            if (!row.controller.connected)
                return i18n("Last confirmed · %1", row.controller.display(row.setting, row.current))
            return row.controller.display(row.setting, row.current)
        }
    }
    RowLayout {
        Layout.fillWidth: true
        visible: !row.forceHelp && row.available && row.setting === "mode"
        Repeater {
            model: row.setting === "mode" ? row.options : []
            PC.Button {
                required property var modelData
                Layout.fillWidth: true
                text: row.optionName(modelData)
                icon.name: modelData.value === "anc" ? "audio-volume-muted" :
                    modelData.value === "ambient" ? "audio-volume-high" : "audio-headphones"
                highlighted: checked
                checkable: true
                checked: row.current === modelData.value
                enabled: row.editable
                onClicked: {
                    checked = Qt.binding(() => row.current === modelData.value)
                    row.changed(modelData.value)
                }
                QQC.ToolTip.visible: hovered || activeFocus
                QQC.ToolTip.text: row.optionHelp(modelData)
            }
        }
    }
    PC.ComboBox {
        implicitWidth: Kirigami.Units.gridUnit * 10
        implicitHeight: Kirigami.Units.gridUnit * 1.5
        Layout.fillWidth: true
        visible: !row.forceHelp && row.available && row.setting !== "mode" &&
            ((row.spec.kind === "enum") || (!!row.spec.field && row.options.length > 0))
        enabled: row.editable && (!row.spec.field || !!row.current?.on)
        model: row.options.map(row.optionName)
        currentIndex: row.options.indexOf(row.selected)
        Accessible.name: row.controller.label(row.setting)
        onActivated: index => {
            const value = row.options[index].value
            currentIndex = Qt.binding(() => row.options.indexOf(row.selected))
            row.changed(row.spec.field ? row.pair(true, value) : value)
        }
        delegate: QQC.ItemDelegate {
            required property int index
            required property string modelData
            width: parent ? parent.width : implicitWidth
            text: modelData
            Accessible.description: row.optionHelp(row.options[index])
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: row.optionHelp(row.options[index])
        }
        QQC.ToolTip.visible: (hovered || activeFocus) && !!row.selected
        QQC.ToolTip.text: row.selected ? row.optionHelp(row.selected) : ""
    }
    RowLayout {
        Layout.fillWidth: true
        visible: !row.forceHelp && row.available && !!row.spec.limits &&
            !row.spec.readonly && row.setting !== "smart_talk" && row.setting !== "auto_off"
        PC.Slider {
            id: slider
            Layout.fillWidth: true
            enabled: row.editable && (!row.spec.field || !!row.current?.on)
            from: row.spec.limits?.[0] ?? 0
            to: row.spec.limits?.[1] ?? 100
            stepSize: 1
            snapMode: QQC.Slider.SnapAlways
            value: row.spec.field ? row.current?.[row.spec.field] ?? from : row.current ?? from
            Accessible.name: row.controller.label(row.setting)
            onMoved: delay.restart()
            onPressedChanged: if (!pressed && delay.running) delay.restart()
            Timer {
                id: delay
                interval: 300
                onTriggered: {
                    if (slider.pressed) {
                        start()
                        return
                    }
                    const target = Math.round(slider.value)
                    slider.value = Qt.binding(() => row.spec.field ? row.current?.[row.spec.field] ?? slider.from : row.current ?? slider.from)
                    if (row.editable && target !== slider.value)
                        row.changed(row.spec.field ? row.pair(true, target) : target)
                }
            }
        }
        PC.Label { text: String(Math.round(slider.value)) }
        PC.Button {
            visible: row.setting === "balance"
            enabled: row.editable
            text: i18n("Center")
            onClicked: row.changed(row.pair(row.current.on, 100))
        }
    }
    RowLayout {
        Layout.fillWidth: true
        visible: !row.forceHelp && row.available && (row.setting === "smart_talk" || row.setting === "auto_off")
        PC.ComboBox {
            implicitWidth: Kirigami.Units.gridUnit * 6
            implicitHeight: Kirigami.Units.gridUnit * 1.5
            Layout.fillWidth: true
            enabled: row.editable && !!row.current?.on
            model: (row.spec.presets || []).map(n => row.setting === "auto_off" ? i18n("%1 min", n) : String(n))
            currentIndex: (row.spec.presets || []).indexOf(row.current?.[row.spec.field])
            Accessible.name: row.controller.label(row.setting)
            onActivated: index => {
                currentIndex = Qt.binding(() => (row.spec.presets || []).indexOf(row.current?.[row.spec.field]))
                row.changed(row.pair(true, row.spec.presets[index]))
            }
        }
        QQC.SpinBox {
            visible: row.setting === "auto_off"
            enabled: row.editable && !!row.current?.on
            from: 1
            to: 1092
            editable: true
            value: row.current?.min ?? 1
            Accessible.name: i18n("Custom duration in minutes")
            onValueModified: {
                const target = value
                value = Qt.binding(() => row.current?.min ?? 1)
                row.changed(row.pair(true, target))
            }
        }
        PC.Label { text: row.current?.[row.spec.field] ?? "—" }
    }
    PC.Button {
        visible: !row.forceHelp && row.setting === "mic_gain"
        text: i18n("Open KDE Audio Settings")
        icon.name: "audio-input-microphone"
        onClicked: row.controller.send("kde_audio")
    }
}
