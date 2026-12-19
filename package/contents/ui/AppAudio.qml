import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    property var report: ({streams: [], sinks: []})
    property bool loaded: false
    function refresh() {
        if (!controller.inFlight)
            controller.send("system_apps")
    }
    onVisibleChanged: if (visible) Qt.callLater(refresh)
    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (result.appAudio) {
                const changed = JSON.stringify(root.report) !== JSON.stringify(result.appAudio)
                if (changed || op !== "system_apps")
                    root.report = result.appAudio
                root.loaded = true
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Kirigami.Heading { text: "Aplicativos"; level: 2; Layout.fillWidth: true }
        PC.ToolButton {
            text: "Atualizar streams"
            icon.name: "view-refresh"
            enabled: !root.controller.inFlight
            onClicked: root.refresh()
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
        }
    }
    PC.Label {
        Layout.fillWidth: true
        text: root.loaded ? "Nenhum aplicativo de reprodução disponível." : "Atualize para consultar os aplicativos de reprodução."
        visible: root.report.streams.length === 0
        wrapMode: Text.WordWrap
    }
    Repeater {
        model: root.report.streams
        ColumnLayout {
            id: entry
            required property var modelData
            Layout.fillWidth: true
            PC.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                textFormat: Text.PlainText
                font.bold: true
                text: entry.modelData.app + (entry.modelData.paused ? " · Pausado" : "")
            }
            RowLayout {
                Layout.fillWidth: true
                PC.Slider {
                    id: volume
                    Layout.fillWidth: true
                    from: 0
                    to: Math.max(100, entry.modelData.volume)
                    value: entry.modelData.volume
                    stepSize: 1
                    enabled: !root.controller.busy
                    Accessible.name: "Volume de " + entry.modelData.app
                    onMoved: commit.restart()
                    Timer {
                        id: commit
                        interval: 280
                        onTriggered: {
                            if (volume.pressed) {
                                restart()
                                return
                            }
                            root.controller.send("system_app_volume", {
                                token: entry.modelData.token, value: Math.min(100, Math.round(volume.value))
                            })
                        }
                    }
                }
                PC.Label { text: Math.round(volume.value) + "%" }
                PC.Button {
                    text: entry.modelData.muted ? "Reativar" : "Silenciar"
                    enabled: !root.controller.busy
                    onClicked: root.controller.send("system_app_mute",
                        {token: entry.modelData.token, value: !entry.modelData.muted})
                }
            }
            RowLayout {
                Layout.fillWidth: true
                PC.ComboBox {
                    Layout.fillWidth: true
                    implicitWidth: Kirigami.Units.gridUnit * 12
                    model: root.report.sinks
                    textRole: "label"
                    currentIndex: model.findIndex(sink => sink.name === entry.modelData.sink)
                    enabled: currentIndex >= 0 && !root.controller.busy
                    Accessible.name: "Saída de " + entry.modelData.app
                    onActivated: index => root.controller.send("system_app_route",
                        {token: entry.modelData.token, value: model[index].name})
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: "Muda a saída só deste stream. A opção EasyEffects encaminha o áudio pelo processamento."
                }
                PC.ToolButton {
                    text: "Restaurar saída"
                    icon.name: "edit-undo"
                    enabled: entry.modelData.canRestore && !root.controller.busy
                    onClicked: root.controller.send("system_app_restore", {token: entry.modelData.token})
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: text
                }
            }
            Kirigami.Separator { Layout.fillWidth: true }
        }
    }
}
