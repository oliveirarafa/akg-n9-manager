import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    required property var profiles
    property var rules: []
    property var result: null
    property var monitor: ({})
    property var timing: ({enabled: false, activation: 5, release: 20, hold: 30})
    function refreshMonitor() {
        if (!controller.inFlight)
            controller.send("context_monitor_status")
    }
    property bool loaded: false
    property int editing: -1
    property var kinds: ["playback", "capture", "mpris"]

    function label(profile) {
        const match = profiles.find(item => item.id === profile)
        return match ? match.pt || match.name : profile
    }
    function load(index) {
        const rule = rules[index]
        editing = index
        ruleName.text = rule ? rule.name : ""
        apps.text = rule ? rule.apps : ""
        kind.currentIndex = rule ? kinds.indexOf(rule.signal) : 0
        target.currentIndex = rule ? profiles.findIndex(item => item.id === rule.profile) : 0
        priority.value = rule ? rule.priority : 50
    }
    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if ((op === "context_rules" || op === "context_save") && result.ok) {
                root.rules = result.rules
                root.loaded = true
                if (op === "context_save")
                    root.result = null
                else if (root.visible)
                    Qt.callLater(root.refreshMonitor)
            }
            if (result.monitor) {
                root.monitor = result.monitor
                if (JSON.stringify(root.timing) !== JSON.stringify(result.monitor.settings))
                    root.timing = result.monitor.settings
            }
            if (op === "context_simulate" && result.ok)
                root.result = result
        }
    }
    onVisibleChanged: if (visible) Qt.callLater(() => controller.send("context_rules"))
    Timer {
        interval: 2000
        running: root.visible && root.timing.enabled && !root.controller.settings.demo
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refreshMonitor()
    }
    Kirigami.Heading { text: "Automações · Simulação"; level: 2 }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        text: "A simulação avalia os aplicativos ativos e mostra o perfil sugerido. O áudio permanece como está."
    }
    RowLayout {
        PC.Button {
            text: "Simular agora"
            enabled: !root.controller.busy
            onClicked: root.controller.send("context_simulate")
        }
        PC.Button {
            text: "Carregar regras"
            enabled: !root.controller.busy
            onClicked: root.controller.send("context_rules")
        }
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        visible: root.result !== null
        text: {
            if (!root.result) return ""
            const match = root.result.suggestion
            const recommendation = match ? root.label(match.profile) + "\n" + match.rule + " · " + match.app
                                         : "Nenhuma regra corresponde aos sinais atuais."
            const evidence = root.result.signals.map(item => item.kind + " · " + item.app).join("\n")
            return [recommendation, evidence,
                    root.result.missing.length ? "Indisponível: " + root.result.missing.join(", ") : ""]
                    .filter(Boolean).join("\n\n")
        }
    }
    Kirigami.Heading { text: "Observação contínua"; level: 3 }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        text: root.monitor.paused ? "Observação suspensa" : root.monitor.suggestion
            ? "Sugestão estável: " + root.label(root.monitor.suggestion.profile) + " · " + root.monitor.suggestion.rule
            : root.monitor.candidate ? "Aguardando estabilidade: " + root.label(root.monitor.candidate.profile)
            : root.monitor.running ? "Observando atividades" : "Observação desligada"
    }
    PC.CheckBox {
        id: watchEnabled
        text: "Observar eventos em segundo plano"
        checked: root.timing.enabled
        enabled: !root.controller.settings.demo
    }
    GridLayout {
        columns: 2
        PC.Label { text: "Ativação (s)" }
        QQC.SpinBox { id: activation; from: 0; to: 60; value: root.timing.activation; editable: true }
        PC.Label { text: "Tolerância ao encerrar (s)" }
        QQC.SpinBox { id: release; from: 0; to: 120; value: root.timing.release; editable: true }
        PC.Label { text: "Permanência mínima (s)" }
        QQC.SpinBox { id: hold; from: 0; to: 300; value: root.timing.hold; editable: true }
    }
    PC.Button {
        text: "Salvar observação"
        enabled: !root.controller.inFlight && !root.controller.settings.demo
        onClicked: root.controller.send("context_monitor_config", {settings: {
            enabled: watchEnabled.checked, activation: activation.value, release: release.value, hold: hold.value
        }})
    }
    PC.ComboBox {
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        model: ["Retomar agora", "Suspender 15 minutos", "Suspender 30 minutos",
                "Suspender 1 hora", "Suspender até o próximo login"]
        enabled: !root.controller.inFlight && root.timing.enabled
        Accessible.name: "Suspensão da observação"
        displayText: "Suspender ou retomar"
        onActivated: index => root.controller.send("context_monitor_pause",
            {duration: [0, 15, 30, 60, "session"][index]})
    }
    PC.ComboBox {
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        currentIndex: root.editing + 1
        model: ["Nova regra"].concat(root.rules.map(rule => rule.name))
        onActivated: index => root.load(index - 1)
        Accessible.name: "Regra para editar"
    }
    PC.TextField {
        id: ruleName
        Layout.fillWidth: true
        placeholderText: "Nome da regra"
        maximumLength: 100
    }
    PC.TextField {
        id: apps
        Layout.fillWidth: true
        placeholderText: "Identificadores de apps separados por vírgulas"
        maximumLength: 300
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Use os nomes exibidos na simulação. A regra aceita qualquer um dos nomes listados."
    }
    PC.ComboBox {
        id: kind
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        model: ["Áudio em reprodução", "Captura de microfone", "Player em reprodução (MPRIS)"]
        Accessible.name: "Sinal da regra"
    }
    PC.ComboBox {
        id: target
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        model: root.profiles.map(item => item.pt || item.name)
        Accessible.name: "Perfil sugerido"
    }
    RowLayout {
        PC.Label { text: "Prioridade" }
        QQC.SpinBox { id: priority; from: 0; to: 999; value: 50; editable: true }
        PC.Button {
            text: "Salvar regra"
            enabled: root.loaded && !root.controller.busy && !!ruleName.text.trim() && !!apps.text.trim() && target.currentIndex >= 0
            onClicked: {
                const updated = root.rules.slice()
                const rule = {name: ruleName.text, apps: apps.text, signal: root.kinds[kind.currentIndex],
                              profile: root.profiles[target.currentIndex].id, priority: priority.value}
                if (root.editing < 0) {
                    root.editing = updated.length
                    updated.push(rule)
                } else {
                    updated[root.editing] = rule
                }
                root.controller.send("context_save", {rules: updated, expectedRules: root.rules})
            }
        }
    }
    PC.Button {
        text: "Excluir regra selecionada"
        enabled: !root.controller.busy && root.editing >= 0 && root.editing < root.rules.length
        onClicked: {
            const updated = root.rules.slice()
            updated.splice(root.editing, 1)
            root.controller.send("context_save", {rules: updated, expectedRules: root.rules})
            root.load(-1)
        }
    }

}
