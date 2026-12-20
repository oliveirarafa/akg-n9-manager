import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    property var report: null
    signal exportRequested()
    function refresh() { controller.send("system_diagnostics") }

    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (result.audioDiagnostics)
                root.report = result.audioDiagnostics
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Kirigami.Heading { text: "Diagnóstico de áudio"; level: 3; Layout.fillWidth: true }
        PC.ToolButton {
            icon.name: "view-refresh"
            text: "Verificar agora"
            display: QQC.AbstractButton.IconOnly
            enabled: !root.controller.busy
            onClicked: root.refresh()
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
        }
        PC.ToolButton {
            icon.name: "document-save"
            text: "Salvar relatório sem dados privados"
            display: QQC.AbstractButton.IconOnly
            enabled: !!root.report && !root.controller.busy
            onClicked: root.exportRequested()
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
        }
    }
    PC.Button {
        text: root.controller.operation === "system_diagnostics_measure" && root.controller.inFlight
            ? "Amostrando PipeWire…" : "Medir período e erros"
        enabled: !root.controller.busy && (!root.report || root.report.tools["pw-top"])
        onClicked: root.controller.send("system_diagnostics_measure")
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: "Amostra o áudio em reprodução na sessão. O período é o intervalo de trabalho do grafo, não a latência de ponta a ponta."
    }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        text: {
            const data = root.report
            if (!data)
                return "Verifique a conexão, os dispositivos e os caminhos do EasyEffects."
            const graph = data.graph
            let items = [
                data.hid.accessible ? "Dongle AKG acessível" : data.hid.detected
                    ? "Dongle detectado. Verifique a regra udev." : "Interface de controle AKG não detectada",
                data.pipewire_available ? "PipeWire " + (graph?.pipewire || "") : "PipeWire indisponível",
                data.wireplumber ? "Controle de volume disponível" : "Controle de volume indisponível",
                !data.effects.available ? "Servidor local do EasyEffects indisponível"
                    : data.effects.bypass ? "EasyEffects em bypass global" : "EasyEffects com efeitos habilitados"
            ]
            if (data.effects.available)
                items.push((data.effects.output_preset ? "Preset de saída carregado" : "Preset de saída sem confirmação")
                    + " · " + (data.effects.input_preset ? "Preset de entrada carregado" : "Preset de entrada sem confirmação"))
            if (data.automation)
                items.push("Observação de contexto em andamento")
            if (graph) {
                const playback = graph.playback.active
                const capture = graph.capture.active
                items.push(playback.via_effects > 0 ? "Reprodução ativa pelo EasyEffects até o AKG: " + playback.via_effects
                    : graph.playback.connected.effects_reach_akg ? "Saída do EasyEffects ligada ao AKG, sem stream ativo comprovado"
                    : "Caminho do EasyEffects até a saída AKG não observado")
                if (playback.direct > 0)
                    items.push("Streams ativos ligados diretamente ao AKG: " + playback.direct)
                items.push(capture.via_effects > 0 ? "Captura ativa do AKG pelo EasyEffects: " + capture.via_effects
                    : graph.capture.other_source_feeds_effects ? "Outra fonte alimenta a entrada do EasyEffects"
                    : graph.capture.connected.akg_feeds_effects ? "Microfone AKG ligado ao EasyEffects"
                    : "Caminho do microfone AKG pelo EasyEffects não observado")
            }
            if (data.measurement) {
                const measurement = data.measurement
                const labels = {akg_output: "Saída AKG", akg_input: "Microfone AKG",
                    effects_output: "Saída EasyEffects", effects_input: "Entrada EasyEffects",
                    effects_output_stage: "Etapas do EasyEffects na saída", effects_input_stage: "Etapas do EasyEffects na entrada"}
                items.push("Amostra PipeWire · " + measurement.frames_requested + " leituras")
                if (!measurement.stable_devices)
                    items.push("Alguns dispositivos foram reconectados. Suas amostras foram descartadas.")
                for (const node of measurement.nodes) {
                    const period = node.period_ms_min === null ? "" :
                        " · período " + node.period_ms_min + "–" + node.period_ms_max + " ms"
                    const errors = node.errors_observed === null ? "indisponível" : String(node.errors_observed)
                    const busy = node.processing_us_max === null ? "" : " · processamento máx. " + node.processing_us_max + " µs"
                    const count = node.stages ? " · " + node.stages + " etapas observadas" : " · " + node.samples + " amostras"
                    items.push(labels[node.node] + period + busy + (node.stages ? " · maior contagem em uma etapa: "
                                                                                : " · erros/XRuns: ") + errors + count)
                }
                if (!measurement.nodes.length)
                    items.push("Nenhum nó do AKG ou EasyEffects esteve ativo durante a amostra.")
            }
            const missing = Object.keys(data.tools).filter(name => !data.tools[name])
            if (missing.length) items.push("Ferramentas ausentes: " + missing.join(", "))
            return items.join("\n")
        }
    }
}
