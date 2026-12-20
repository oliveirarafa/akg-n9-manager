import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    required property var profiles
    property var entries: []
    property int page: 0
    property bool loaded: false
    readonly property var filtered: entries.filter(entry => filter.currentIndex === 0 ||
        (filter.currentIndex === 1 && (entry.kind === "applied" || entry.kind === "restored")) ||
        (filter.currentIndex === 2 && entry.kind === "failed") ||
        (filter.currentIndex === 3 && entry.kind === "manual"))
    readonly property var labels: ({applied: "Perfil aplicado", restored: "Estado restaurado",
                                  failed: "Falha de automação", manual: "Controle manual"})

    function profileName(id) {
        const profile = profiles.find(item => item.id === id)
        return profile ? (profile.pt || profile.name) : (id || "")
    }
    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (!result.contextHistory)
                return
            root.entries = result.contextHistory
            enabledHistory.checked = result.historyEnabled
            retention.value = result.historyRetention
            root.loaded = true
            root.page = 0
        }
    }
    onVisibleChanged: if (visible) Qt.callLater(() => controller.send("context_history"))
    Kirigami.Heading { text: "Histórico de automação"; level: 2 }
    PC.Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        text: "O registro é local e opcional. Inclui o nome do aplicativo que disparou a regra e os ajustes envolvidos."
    }
    PC.CheckBox {
        id: enabledHistory
        text: "Registrar eventos neste computador"
        enabled: root.loaded && !root.controller.settings.demo
    }
    RowLayout {
        PC.Label { text: "Retenção em dias" }
        QQC.SpinBox {
            id: retention
            from: 1
            to: 90
            value: 14
            editable: true
            Accessible.name: "Retenção em dias"
        }
        PC.Button {
            text: "Salvar"
            enabled: root.loaded && !root.controller.busy && !root.controller.settings.demo
            onClicked: root.controller.send("context_history_settings", {
                enabled: enabledHistory.checked, retention: retention.value
            })
        }
    }
    RowLayout {
        Layout.fillWidth: true
        PC.ComboBox {
            id: filter
            Layout.fillWidth: true
            implicitWidth: Kirigami.Units.gridUnit * 10
            implicitHeight: Kirigami.Units.gridUnit * 1.5
            model: ["Todos os eventos", "Perfis e restaurações", "Falhas", "Controle manual"]
            Accessible.name: "Filtrar eventos"
            onActivated: root.page = 0
        }
        PC.ToolButton {
            icon.name: "view-refresh"
            text: "Atualizar histórico"
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
            onClicked: root.controller.send("context_history")
        }
        PC.ToolButton {
            icon.name: "edit-delete"
            text: "Apagar histórico"
            enabled: root.entries.length > 0 && !root.controller.busy
            QQC.ToolTip.visible: hovered || activeFocus
            QQC.ToolTip.text: text
            onClicked: clearDialog.open()
        }
    }
    QQC.Dialog {
        id: clearDialog
        parent: QQC.Overlay.overlay || root
        anchors.centerIn: parent
        title: "Apagar o histórico local?"
        standardButtons: QQC.Dialog.Ok | QQC.Dialog.Cancel
        onAccepted: root.controller.send("context_history_clear")
    }
    PC.Label {
        visible: root.filtered.length === 0
        text: root.loaded ? "Nenhum evento neste filtro." : "Atualize para abrir o histórico."
    }
    Repeater {
        model: root.filtered.slice(root.page * 8, root.page * 8 + 8)
        PC.Label {
            required property var modelData
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
            text: [new Date(modelData.at * 1000).toLocaleString(), root.labels[modelData.kind],
                root.profileName(modelData.profile), modelData.rule, modelData.app,
                modelData.fields?.map(key => root.controller.label(key)).join(", "),
                modelData.code ? root.controller.connection(modelData.code) : ""].filter(Boolean).join(" · ")
        }
    }
    RowLayout {
        visible: root.filtered.length > 8
        PC.Button { text: "Anteriores"; enabled: root.page > 0; onClicked: root.page-- }
        PC.Button { text: "Próximos"; enabled: (root.page + 1) * 8 < root.filtered.length; onClicked: root.page++ }
    }
}
