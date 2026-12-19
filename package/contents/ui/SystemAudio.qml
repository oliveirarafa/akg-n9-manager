import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    property var report: ({})
    function refresh() { controller.send("system_status") }
    onVisibleChanged: if (visible) Qt.callLater(refresh)
    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (op.startsWith("system_") && result.audio)
                root.report = result
        }
    }
    Kirigami.Heading { text: "Áudio do sistema"; level: 2 }
    Repeater {
        model: ["output", "input"]
        ColumnLayout {
            id: channel
            required property string modelData
            readonly property var state: root.report.audio?.[modelData] || ({})
            Layout.fillWidth: true
            PC.Label { text: channel.modelData === "output" ? "Saída" : "Microfone" }
            PC.ComboBox {
                Layout.fillWidth: true
                implicitWidth: Kirigami.Units.gridUnit * 12
                model: channel.state.devices || []
                textRole: "name"
                currentIndex: model.findIndex(device => device.default)
                onActivated: index => root.controller.send("system_default",
                    {direction: channel.modelData, value: model[index].name})
                QQC.ToolTip.visible: hovered || activeFocus
                QQC.ToolTip.text: "Escolhe o dispositivo padrão do WirePlumber."
            }
            RowLayout {
                Layout.fillWidth: true
                PC.Slider {
                    id: gain
                    Layout.fillWidth: true
                    from: 0
                    to: 100
                    stepSize: 1
                    value: channel.state.volume ?? 0
                    enabled: channel.state.volume !== undefined
                    Accessible.name: channel.modelData === "output" ? "Volume de saída" : "Ganho do microfone"
                    onMoved: commit.restart()
                    Timer {
                        id: commit
                        interval: 300
                        onTriggered: {
                            if (gain.pressed) {
                                restart()
                                return
                            }
                            root.controller.send("system_volume", {direction: channel.modelData, value: Math.round(gain.value)})
                        }
                    }
                }
                PC.Label { text: channel.state.volume === undefined ? "—" : Math.round(gain.value) + "%" }
                PC.Button {
                    text: channel.state.muted ? "Reativar" : "Silenciar"
                    enabled: channel.state.muted !== undefined && !root.controller.busy
                    onClicked: root.controller.send("system_mute",
                        {direction: channel.modelData, value: !channel.state.muted})
                }
            }
        }
    }
    Kirigami.Heading { text: "EasyEffects"; level: 2 }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        text: root.report.effects?.bypass === undefined ? "Servidor local indisponível" :
            "Saída: " + (root.report.effects.output || "—") + "\nEntrada: " + (root.report.effects.input || "—")
    }
    PC.ComboBox {
        id: condition
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        model: ["EQ interno não confirmado", "ANC ligado · EQ interno padrão", "ANC ligado · Studio"]
        enabled: root.controller.connected && root.controller.values.mode === "anc"
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Confirme o EQ interno configurado no app da AKG. O N9Ctrl não lê o preset interno."
    }
    Repeater {
        model: ["output", "input"]
        PC.ComboBox {
            required property string modelData
            Layout.fillWidth: true
            implicitWidth: Kirigami.Units.gridUnit * 12
            model: (root.report.effects?.presets?.[modelData] || []).filter(name =>
                modelData !== "output" || !name.startsWith("AKG N9 Hybrid - AutoEq ANC") ||
                (condition.enabled && condition.currentIndex === (name.endsWith(" Studio") ? 2 : 1)))
            currentIndex: model.indexOf(root.report.effects?.[modelData])
            displayText: currentIndex >= 0 ? currentText :
                modelData === "output" ? "Preset de saída" : "Preset de entrada"
            enabled: model.length > 0 && !root.controller.busy
            onActivated: index => root.controller.send("system_preset",
                {direction: modelData, value: model[index], eq_condition: ["", "anc", "studio"][condition.currentIndex]})
        }
    }
    PC.Button {
        enabled: root.report.effects?.bypass !== undefined && !root.controller.busy
        text: root.report.effects?.bypass ? "Ativar processamento" : "Ignorar processamento"
        onClicked: root.controller.send("system_bypass", {value: !root.report.effects.bypass})
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "O bypass global afeta a entrada e a saída do EasyEffects. Os efeitos internos do fone são independentes."
    }
    Flow {
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing
        Repeater {
            model: [{name: "EasyEffects", id: "effects"}, {name: "QPWGraph", id: "graph"},
                    {name: "Pavucontrol-Qt", id: "mixer"}]
            PC.Button {
                required property var modelData
                text: modelData.name
                onClicked: root.controller.send("system_open", {target: modelData.id})
            }
        }
        PC.Button { text: "Atualizar estado"; onClicked: root.refresh() }
    }
}
