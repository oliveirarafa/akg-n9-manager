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
    property var timing: ({enabled: false, apply: false, activation: 5, release: 20, hold: 30})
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
        approve.checked = !!rule?.automatic
        approveEffects.checked = !!rule?.automaticEffects
    }
    function approvedChanges(profile) {
        const keys = ["mode", "anc_level", "amb_level", "anc_adapt", "auto_comp", "audio_mode",
            "limiter", "sound_effect", "mic_effect", "voice_prompt", "auto_off", "safesound"]
        const changes = profile?.changes || {}
        const approved = {}
        for (const key of keys) {
            if (changes[key] !== undefined && (key !== "safesound" || changes[key] === 1))
                approved[key] = changes[key]
        }
        return approved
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
        text: "A simulação avalia os aplicativos ativos. A aplicação automática exige que você habilite a opção e autorize cada regra."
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
        text: root.monitor.manual ? "Controle manual fixado · retome para voltar às regras"
            : root.monitor.paused ? "Observação suspensa" : root.monitor.suggestion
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
    PC.CheckBox {
        id: applyEnabled
        text: "Aplicar regras autorizadas"
        checked: root.timing.apply
        enabled: watchEnabled.checked && !root.controller.settings.demo
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Aplica apenas os ajustes do fone e do EasyEffects aprovados em cada regra. Volume, fonte, Hi-Res e mudo são preservados."
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        visible: !!root.monitor.automatic || !!root.monitor.automationError
        text: root.monitor.automationError || ("Perfil aplicado: " + root.label(root.monitor.automatic))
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
            enabled: watchEnabled.checked, apply: watchEnabled.checked && applyEnabled.checked, activation: activation.value, release: release.value, hold: hold.value
        }})
    }
    PC.ComboBox {
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        model: ["Retomar agora", "Suspender 15 minutos", "Suspender 30 minutos",
                "Suspender 1 hora", "Suspender até o próximo login", "Fixar estado atual"]
        enabled: !root.controller.inFlight && root.timing.enabled
        Accessible.name: "Suspensão da observação"
        displayText: "Suspender ou retomar"
        onActivated: index => root.controller.send("context_monitor_pause",
            {duration: [0, 15, 30, 60, "session", "manual"][index]})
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
        onActivated: {
            approve.checked = false
            approveEffects.checked = false
        }
    }
    PC.CheckBox {
        id: approve
        text: "Autorizar ajustes do fone para esta regra"
        enabled: !root.controller.settings.demo
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Salva uma cópia dos ajustes permitidos. Mudanças futuras no perfil exigem salvar a regra novamente."
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: approve.checked
        text: {
            const keys = Object.keys(root.approvedChanges(root.profiles[target.currentIndex]))
            return keys.length ? keys.map(key => root.controller.label(key)).join(" · ")
                               : "Este perfil não contém ajustes autorizáveis no fone."
        }
    }
    PC.CheckBox {
        id: approveEffects
        text: "Autorizar EasyEffects para esta regra"
        enabled: !root.controller.settings.demo && Object.keys(root.profiles[target.currentIndex]?.effects || {}).length > 0
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Requer presets iniciais que possam ser restaurados. Ao autorizar AutoEq, confirme que o EQ interno corresponde à condição exibida."
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        visible: approveEffects.checked
        text: {
            const e = root.profiles[target.currentIndex]?.effects || {}
            return [e.output ? "Saída: " + e.output : "", e.input ? "Entrada: " + e.input : "",
                    e.bypass === undefined ? "" : "Bypass: " + (e.bypass ? "ativo" : "desativado"),
                    e.eq_condition ? "Confirme ANC e EQ interno " + (e.eq_condition === "studio" ? "Studio" : "padrão") : ""]
                       .filter(Boolean).join("\n")
        }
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
                if (approve.checked)
                    rule.automatic = root.approvedChanges(root.profiles[target.currentIndex])
                if (approveEffects.checked && approveEffects.enabled)
                    rule.automaticEffects = root.profiles[target.currentIndex].effects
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
