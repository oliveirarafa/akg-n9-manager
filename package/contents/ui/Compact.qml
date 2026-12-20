import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

MouseArea {
    id: root
    required property var widget
    required property var controller
    required property var config
    required property bool vertical
    readonly property var v: controller.values
    readonly property string battery: controller.connected && v.battery !== undefined ? v.battery + "%" :
        (config.hideBattery ? "" : "—")
    readonly property string mode: controller.connected && v.mode !== undefined
        ? controller.display("mode", v.mode) : ""
    readonly property bool showIcon: config.indicator !== 4 || battery.length === 0
    readonly property string summary: [
        config.indicator === 1 || config.indicator >= 3 ? battery : "",
        !vertical && (config.indicator === 2 || config.indicator === 3) ? mode : ""
    ].filter(x => x.length).join(" · ")

    readonly property string profile: config.panelProfile && !vertical ? controller.panelProfileName : ""
    readonly property bool showAutomation: config.panelAutomation && !!controller.automationLabel
    readonly property bool showMicMuted: config.panelMic && controller.panelState.micMuted === true

    Layout.minimumWidth: vertical ? Kirigami.Units.iconSizes.smallMedium : content.implicitWidth
    Layout.minimumHeight: vertical ? content.implicitHeight : Kirigami.Units.iconSizes.smallMedium
    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: ["AKG N9 Hybrid", summary, profile,
                      showAutomation ? controller.automationLabel : "",
                      showMicMuted ? i18n("Default microphone muted") : ""].filter(Boolean).join(" · ")
    Keys.onSpacePressed: widget.expanded = !widget.expanded
    Keys.onReturnPressed: widget.expanded = !widget.expanded
    onClicked: mouse => {
        if (mouse.button === Qt.LeftButton)
            widget.expanded = !widget.expanded
        else if (config.middle && controller.canEdit("mode"))
            controller.send("set", {changes: {mode: v.mode === "anc" ? "ambient" : v.mode === "ambient" ? "off" : "anc"}})
    }
    onWheel: wheel => {
        const key = v.mode === "anc" ? "anc_level" : v.mode === "ambient" ? "amb_level" : ""
        if (!config.wheel || !controller.canEdit(key)) {
            wheel.accepted = false
            return
        }
        const value = Math.min(7, Math.max(1, v[key] + (wheel.angleDelta.y > 0 ? 1 : -1)))
        if (value !== v[key])
            controller.send("set", {changes: {[key]: value}})
    }
    GridLayout {
        id: content
        anchors.centerIn: parent
        columns: root.vertical ? 1 : 5
        columnSpacing: Kirigami.Units.smallSpacing
        rowSpacing: 0
        Kirigami.Icon {
            visible: root.showIcon
            Layout.alignment: Qt.AlignHCenter
            implicitWidth: Kirigami.Units.iconSizes.smallMedium
            implicitHeight: implicitWidth
            source: "audio-headphones"
            opacity: controller.connected ? 1 : 0.55
        }
        PC.Label {
            visible: text.length > 0
            Layout.alignment: Qt.AlignHCenter
            text: root.summary
        }
        PC.Label {
            visible: text.length > 0
            objectName: "panelProfileLabel"
            text: root.profile
            Layout.maximumWidth: Kirigami.Units.gridUnit * 9
            elide: Text.ElideRight
        }
        Kirigami.Icon {
            visible: root.showAutomation
            source: controller.panelState.automation === "paused" ? "media-playback-pause" : "system-run"
            Layout.preferredWidth: Kirigami.Units.iconSizes.small
            Layout.preferredHeight: Kirigami.Units.iconSizes.small
            Layout.alignment: Qt.AlignHCenter
        }
        Kirigami.Icon {
            visible: root.showMicMuted
            source: "microphone-sensitivity-muted"
            Layout.preferredWidth: Kirigami.Units.iconSizes.small
            Layout.preferredHeight: Kirigami.Units.iconSizes.small
            Layout.alignment: Qt.AlignHCenter
        }
    }
}
