import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    readonly property var bypass: controller.effectsBypass
    readonly property bool available: !controller.settings.demo && typeof bypass === "boolean"

    function refresh() {
        if (!controller.inFlight && !controller.settings.demo)
            controller.send("system_compare_status")
    }

    onVisibleChanged: if (visible) Qt.callLater(refresh)
    Timer {
        interval: 5000
        running: root.visible && !root.controller.settings.demo
        repeat: true
        onTriggered: root.refresh()
    }
    RowLayout {
        Layout.fillWidth: true
        Kirigami.Heading { level: 4; text: i18n("EasyEffects A/B") }
        Item { Layout.fillWidth: true }
        Repeater {
            model: [{label: i18n("A · Processed"), bypass: false}, {label: i18n("B · Bypass"), bypass: true}]
            PC.Button {
                required property var modelData
                objectName: modelData.bypass ? "compareBypass" : "compareProcessed"
                text: modelData.label
                highlighted: root.available && root.bypass === modelData.bypass
                enabled: root.available && !root.controller.busy
                Accessible.description: highlighted ? i18n("Current audio processing") : ""
                QQC.ToolTip.visible: hovered || activeFocus
                QQC.ToolTip.text: i18n("Compares EasyEffects processing on input and output and keeps the headset settings.")
                onClicked: {
                    if (root.bypass !== modelData.bypass)
                        root.controller.send("system_compare", {value: modelData.bypass, expected: root.bypass})
                }
            }
        }
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        visible: text.length > 0
        text: root.controller.settings.demo ? i18n("Comparison is unavailable in demonstration mode.") :
              root.controller.comparisonError || (root.available ? "" : i18n("EasyEffects bypass unavailable."))
    }
}
