import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

MouseArea {
    id: root
    required property var widget
    required property var controller
    readonly property var config: Plasmoid.configuration
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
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

    Layout.minimumWidth: vertical ? Kirigami.Units.iconSizes.smallMedium : content.implicitWidth
    Layout.minimumHeight: vertical ? content.implicitHeight : Kirigami.Units.iconSizes.smallMedium
    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: "AKG N9 Hybrid " + summary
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
        columns: root.vertical ? 1 : 2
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
    }
}
