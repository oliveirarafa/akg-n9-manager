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
    property var originalRules: []
    property var openApps: []
    property string selectedProfile: ""
    readonly property var draftProfile: profiles.find(item => item.id === selectedProfile)
    property int pendingSelection: -1
    property string ruleError: ""
    property var result: null
    property var monitor: ({})
    property var timing: ({enabled: false, apply: false, activation: 5, release: 20, hold: 30})
    function refreshMonitor() {
        if (!controller.inFlight)
            controller.send("context_monitor_status")
    }
    property bool loaded: false
    property int editing: -1
    property var kinds: ["playback", "capture", "mpris", "focus", "fullscreen", "streaming", "open"]
    readonly property real selectorHeight: Kirigami.Units.gridUnit * 1.5
    readonly property bool limitsOnly: kind.currentIndex === root.kinds.length
    readonly property bool rulesChanged: JSON.stringify(rules) !== JSON.stringify(originalRules)
    property var kindNames: ["Áudio em reprodução", "Captura de microfone", "Player em reprodução (MPRIS)",
                                 i18n("Janela em foco (KWin)"), i18n("Janela em tela cheia (KWin)"),
                                 i18n("Serviço com áudio no navegador"), i18n("Aplicativo com janela aberta (KWin)")]

    function label(profile) {
        const match = profiles.find(item => item.id === profile)
        return match ? match.pt || match.name : profile
    }
    function load(index) {
        const rule = rules[index]
        editing = index
        originalRules = rules
        ruleError = ""
        ruleName.text = rule ? rule.name : ""
        apps.text = rule ? rule.apps : ""
        kind.currentIndex = rule ? (rule.signal === "limits" ? kinds.length : Math.max(0, kinds.indexOf(rule.signal))) : 0
        selectedProfile = rule ? rule.profile : profiles[0]?.id || ""
        priority.value = rule ? rule.priority : 50
        approve.checked = !!rule?.automatic
        approveEffects.checked = !!rule?.automaticEffects
        operator.currentIndex = rule?.operator === "all" ? 1 : rule?.operator === "any" ? 2 : 0
        secondApps.text = rule?.second?.apps || ""
        secondKind.currentIndex = rule ? Math.max(0, kinds.indexOf(rule.second?.signal)) : 0
        lowBattery.checked = rule?.batteryBelow !== undefined
        batteryLimit.value = rule?.batteryBelow ?? 20
        limitHours.checked = !!rule?.hours
        startHour.text = rule?.hours?.[0] || "22:00"
        endHour.text = rule?.hours?.[1] || "07:00"
        overrideTiming.checked = !!rule?.timing
        ruleTiming.activation = rule?.timing?.activation ?? timing.activation
        ruleTiming.release = rule?.timing?.release ?? timing.release
        ruleTiming.hold = rule?.timing?.hold ?? timing.hold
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
            if (op === "context_rules" && result.ok) {
                root.rules = result.rules
                if (!root.loaded)
                    root.load(-1)
                root.loaded = true
                if (root.visible)
                    Qt.callLater(root.refreshMonitor)
            }
            if (op === "context_save") {
                if (result.ok) {
                    root.rules = result.rules
                    root.load(root.pendingSelection)
                    root.result = null
                } else {
                    root.ruleError = result.detail || i18n("Não foi possível salvar a regra. Tente novamente.")
                }
                root.pendingSelection = -1
            }
            if (result.monitor) {
                root.monitor = result.monitor
                const apps = (result.monitor.signals || []).filter(item => item.kind === "open").map(item => item.app)
                if (JSON.stringify(root.openApps) !== JSON.stringify(apps))
                    root.openApps = apps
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
            text: i18n("Atualizar lista de regras")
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
            const recommendation = match ? root.label(match.profile) + "\n" + match.rule + " · "
                                             + (match.evidence || [match]).map(item => item.app + " (" + item.signal + ")").join(", ")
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
            : root.monitor.pausedApp ? i18n("Suspenso até fechar %1", root.monitor.pausedApp)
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
        id: watchKwin
        text: i18n("Detectar janelas, foco e tela cheia no KWin")
        checked: !!root.timing.kwin
        enabled: watchEnabled.checked && !root.controller.settings.demo
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Usa os identificadores dos aplicativos com janelas abertas e detecta qual está em foco ou em tela cheia. Combine com áudio em reprodução para distinguir um jogo de seu launcher.")
    }
    PC.Label {
        visible: root.monitor.missing?.includes("KWin") ?? false
        text: i18n("Sinais do KWin indisponíveis")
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
        objectName: "automationResult"
        visible: !!root.monitor.automatic || !!root.monitor.automationError
        text: {
            const report = root.monitor.automationReport || {}
            const fields = [
                [i18n("Confirmados"), report.applied], [i18n("Falharam"), report.failed],
                [i18n("Pendentes"), report.pending]
            ]
            return [root.monitor.automationError || i18n("Perfil aplicado: %1", root.label(root.monitor.automatic)),
                    ...fields.filter(entry => entry[1]?.length).map(entry =>
                        entry[0] + " · " + entry[1].map(key => root.controller.label(key)).join(", "))]
                   .join("\n")
        }
    }
    AutomationTiming {
        id: sessionTiming
        activation: root.timing.activation
        release: root.timing.release
        hold: root.timing.hold
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        visible: !!root.monitor.backendMismatch
        text: i18n("O modo automático usa outro executável do N9Ctrl. Salve a observação para usar o executável deste widget.")
    }
    PC.Button {
        id: noticeOptions
        checkable: true
        text: i18n("Notificações da automação")
        icon.name: "preferences-desktop-notification"
    }
    PC.CheckBox {
        id: notifyApplied
        visible: noticeOptions.checked
        text: i18n("Avisar ao aplicar um perfil")
        checked: !!root.timing.notify_applied
        enabled: applyEnabled.checked && applyEnabled.enabled
    }
    PC.CheckBox {
        id: notifyRestored
        visible: noticeOptions.checked
        text: i18n("Avisar ao restaurar o áudio")
        checked: !!root.timing.notify_restored
        enabled: applyEnabled.checked && applyEnabled.enabled
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Avisa quando a automação devolve os ajustes de antes da atividade.")
    }
    PC.CheckBox {
        id: notifyFailed
        objectName: "notifyAutomationFailed"
        visible: noticeOptions.checked
        text: i18n("Avisar sobre falhas na automação")
        checked: !!root.timing.notify_failed
        enabled: applyEnabled.checked && applyEnabled.enabled
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Inclui aplicação parcial. Tentativas repetidas da mesma regra não geram novos avisos.")
    }
    PC.Button {
        text: "Salvar observação"
        objectName: "saveObservation"
        enabled: !root.controller.inFlight && !root.controller.settings.demo
        onClicked: root.controller.send("context_monitor_config", {settings: {
            enabled: watchEnabled.checked, kwin: watchKwin.checked, apply: watchEnabled.checked && applyEnabled.checked,
            activation: sessionTiming.activation, release: sessionTiming.release, hold: sessionTiming.hold,
            notify_applied: notifyApplied.checked, notify_restored: notifyRestored.checked, notify_failed: notifyFailed.checked
        }})
    }
    PC.ComboBox {
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        implicitHeight: root.selectorHeight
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
        implicitHeight: root.selectorHeight
        objectName: "pauseAppSelector"
        model: root.openApps
        enabled: !root.controller.inFlight && !!root.monitor.kwinReady && count > 0
        currentIndex: -1
        displayText: i18n("Suspender até fechar um aplicativo")
        Accessible.name: displayText
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Retoma depois que a última janela do aplicativo selecionado for fechada. Trocas de foco e janelas minimizadas mantêm a suspensão.")
        onActivated: index => {
            root.controller.send("context_monitor_pause", {duration: "app", app: model[index]})
            currentIndex = -1
        }
    }
    PC.ComboBox {
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        implicitHeight: root.selectorHeight
        objectName: "ruleSelector"
        currentIndex: root.rulesChanged ? -1 : root.editing + 1
        model: [i18n("Nova regra")].concat(root.rules.map(rule => rule.name))
        onActivated: index => root.load(index - 1)
        Accessible.name: "Regra para editar"
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        visible: text.length > 0
        text: root.ruleError || (root.rulesChanged
              ? i18n("Selecione uma regra na lista atualizada para editar.") : "")
    }
    PC.TextField {
        id: ruleName
        objectName: "ruleName"
        Layout.fillWidth: true
        placeholderText: "Nome da regra"
        maximumLength: 100
    }
    PC.TextField {
        id: apps
        objectName: "ruleApps"
        visible: !root.limitsOnly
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
        implicitHeight: root.selectorHeight
        model: root.kindNames.concat(["Somente bateria ou horário"])
        Accessible.name: "Sinal da regra"
    }
    PC.ComboBox {
        id: operator
        visible: !root.limitsOnly
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        implicitHeight: root.selectorHeight
        model: ["Um sinal", "E · exigir os dois sinais", "OU · aceitar qualquer sinal"]
        Accessible.name: "Combinação de condições"
    }
    PC.TextField {
        id: secondApps
        visible: !root.limitsOnly && operator.currentIndex > 0
        Layout.fillWidth: true
        placeholderText: "Aplicativos para o segundo sinal"
        maximumLength: 300
    }
    PC.ComboBox {
        id: secondKind
        visible: !root.limitsOnly && operator.currentIndex > 0
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        implicitHeight: root.selectorHeight
        model: root.kindNames
        Accessible.name: "Segundo sinal da regra"
    }
    RowLayout {
        PC.CheckBox { id: lowBattery; text: "Exigir bateria abaixo de" }
        QQC.SpinBox {
            id: batteryLimit
            visible: lowBattery.checked
            from: 1
            to: 100
            value: 20
            editable: true
            Accessible.name: "Percentual limite da bateria"
        }
        PC.Label { text: "%"; visible: lowBattery.checked }
    }
    PC.CheckBox { id: limitHours; text: "Restringir ao horário local" }
    RowLayout {
        visible: limitHours.checked
        PC.TextField { id: startHour; text: "22:00"; maximumLength: 5; Accessible.name: "Horário inicial" }
        PC.TextField { id: endHour; text: "07:00"; maximumLength: 5; Accessible.name: "Horário final" }
    }
    PC.CheckBox {
        id: overrideTiming
        objectName: "ruleTimingOverride"
        text: i18n("Usar tempos próprios nesta regra")
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Use tempos diferentes para ativar ou manter este perfil. Ao desmarcar, a regra volta a usar os tempos da observação.")
    }
    AutomationTiming {
        id: ruleTiming
        objectName: "ruleTiming"
        visible: overrideTiming.checked
    }
    PC.ComboBox {
        id: target
        Layout.fillWidth: true
        implicitWidth: Kirigami.Units.gridUnit * 14
        implicitHeight: root.selectorHeight
        objectName: "ruleProfile"
        model: root.profiles.map(item => ({label: item.pt || item.name, id: item.id}))
        textRole: "label"
        valueRole: "id"
        currentValue: root.selectedProfile
        Accessible.name: "Perfil sugerido"
        onActivated: {
            root.selectedProfile = currentValue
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
            const keys = Object.keys(root.approvedChanges(root.draftProfile))
            return keys.length ? keys.map(key => root.controller.label(key)).join(" · ")
                               : "Este perfil não contém ajustes autorizáveis no fone."
        }
    }
    PC.CheckBox {
        id: approveEffects
        text: "Autorizar EasyEffects para esta regra"
        enabled: !root.controller.settings.demo && Object.keys(root.draftProfile?.effects || {}).length > 0
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Requer presets iniciais que possam ser restaurados. Ao autorizar AutoEq, confirme que o EQ interno corresponde à condição exibida."
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        visible: approveEffects.checked
        text: {
            const e = root.draftProfile?.effects || {}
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
            objectName: "saveRule"
            enabled: root.loaded && !root.rulesChanged && !root.controller.busy && !!ruleName.text.trim() && !!root.draftProfile &&
                (root.limitsOnly ? lowBattery.checked || limitHours.checked :
                    !!apps.text.trim() && (operator.currentIndex === 0 || !!secondApps.text.trim()))
            onClicked: {
                const updated = root.originalRules.slice()
                const rule = {name: ruleName.text, apps: root.limitsOnly ? "" : apps.text, signal: root.limitsOnly ? "limits" : root.kinds[kind.currentIndex],
                              profile: root.draftProfile.id, priority: priority.value}
                if (!root.limitsOnly && operator.currentIndex) {
                    rule.operator = operator.currentIndex === 1 ? "all" : "any"
                    rule.second = {apps: secondApps.text, signal: root.kinds[secondKind.currentIndex]}
                }
                if (lowBattery.checked)
                    rule.batteryBelow = batteryLimit.value
                if (limitHours.checked)
                    rule.hours = [startHour.text, endHour.text]
                if (overrideTiming.checked)
                    rule.timing = {activation: ruleTiming.activation, release: ruleTiming.release, hold: ruleTiming.hold}
                if (approve.checked)
                    rule.automatic = root.approvedChanges(root.draftProfile)
                if (approveEffects.checked && approveEffects.enabled)
                    rule.automaticEffects = root.draftProfile.effects
                root.pendingSelection = root.editing < 0 ? updated.length : root.editing
                updated[root.pendingSelection] = rule
                root.ruleError = ""
                root.controller.send("context_save", {rules: updated, expectedRules: root.originalRules})
            }
        }
    }
    PC.Button {
        text: "Excluir regra selecionada"
        objectName: "deleteRule"
        enabled: !root.rulesChanged && !root.controller.busy && root.editing >= 0 && root.editing < root.rules.length
        onClicked: {
            const updated = root.originalRules.slice()
            updated.splice(root.editing, 1)
            root.pendingSelection = -1
            root.ruleError = ""
            root.controller.send("context_save", {rules: updated, expectedRules: root.originalRules})
        }
    }

}
