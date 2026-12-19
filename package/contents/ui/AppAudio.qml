import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as Support
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var controller
    required property bool observing
    readonly property string direction: category.currentIndex === 1 ? "capture" : "playback"
    readonly property bool capture: direction === "capture"
    property var report: ({streams: [], devices: []})
    property bool loaded: false
    property bool refreshPending: false
    property string listenerSource: ""
    readonly property bool watching: observing && visible && !controller.settings.demo

    function subscribe() {
        if (!watching || listenerSource.length)
            return
        listenerSource = controller.commandFor({op: "system_app_events", direction: direction,
                                                nonce: Date.now()})
        eventSource.connectSource(listenerSource)
    }
    function restartListener() {
        if (listenerSource.length) {
            eventSource.disconnectSource(listenerSource)
            listenerSource = ""
        }
        if (watching)
            retry.restart()
    }
    function flushRefresh() {
        for (let index = 0; index < streamRows.count; index++) {
            if (streamRows.itemAt(index)?.interacting) {
                deferRefresh.restart()
                return
            }
        }
        if (controller.inFlight) {
            deferRefresh.restart()
            return
        }
        if (watching && refreshPending) {
            refreshPending = false
            refresh()
        }
    }
    onWatchingChanged: restartListener()
    Support.DataSource {
        id: eventSource
        engine: "executable"
        onNewData: (source, data) => {
            if (root.listenerSource !== source)
                return
            disconnectSource(source)
            root.listenerSource = ""
            try {
                const result = JSON.parse(data.stdout)
                if (result.changed) {
                    root.refreshPending = true
                    deferRefresh.restart()
                }
                retry.interval = result.ok ? 120 : 2500
            } catch (error) {
                retry.interval = 2500
            }
            if (root.watching)
                retry.restart()
        }
    }
    Timer { id: retry; interval: 120; onTriggered: root.subscribe() }
    Timer { id: deferRefresh; interval: 250; onTriggered: root.flushRefresh() }
    function refresh() {
        if (!controller.inFlight)
            controller.send("system_apps", {direction: root.direction})
    }
    onDirectionChanged: {
        restartListener()
        root.report = {streams: [], devices: []}
        root.loaded = false
        if (visible)
            Qt.callLater(refresh)
    }
    onVisibleChanged: if (visible) Qt.callLater(refresh)
    Connections {
        target: root.controller
        function onCompleted(op, result) {
            if (result.appAudio?.direction === root.direction) {
                const changed = JSON.stringify(root.report) !== JSON.stringify(result.appAudio)
                if (changed || op !== "system_apps")
                    root.report = result.appAudio
                root.loaded = true
            } else if (result.appAudio && root.visible) {
                Qt.callLater(root.refresh)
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
    PC.TabBar {
        id: category
        objectName: "audioDirectionTabs"
        Layout.fillWidth: true
        PC.TabButton { text: "Reprodução" }
        PC.TabButton { text: "Captura" }
    }
    PC.Label {
        Layout.fillWidth: true
        text: root.loaded ? (root.capture ? "Nenhum aplicativo capturando áudio." : "Nenhum aplicativo de reprodução disponível.")
                          : "Atualize para consultar os streams disponíveis."
        visible: root.report.streams.length === 0
        wrapMode: Text.WordWrap
    }
    Repeater {
        id: streamRows
        model: root.report.streams
        ColumnLayout {
            id: entry
            required property var modelData
            readonly property bool interacting: volume.pressed || commit.running || deviceSelector.popup.visible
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
                    Accessible.name: (root.capture ? "Ganho de " : "Volume de ") + entry.modelData.app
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
                                direction: root.direction, token: entry.modelData.token, value: Math.min(100, Math.round(volume.value))
                            })
                        }
                    }
                }
                PC.Label { text: Math.round(volume.value) + "%" }
                PC.Button {
                    text: entry.modelData.muted ? "Reativar" : "Silenciar"
                    enabled: !root.controller.busy
                    onClicked: root.controller.send("system_app_mute",
                        {direction: root.direction, token: entry.modelData.token, value: !entry.modelData.muted})
                }
            }
            RowLayout {
                Layout.fillWidth: true
                PC.ComboBox {
                    id: deviceSelector
                    Layout.fillWidth: true
                    implicitWidth: Kirigami.Units.gridUnit * 12
                    implicitHeight: Kirigami.Units.gridUnit * 1.5
                    model: root.report.devices
                    textRole: "label"
                    currentIndex: model.findIndex(device => device.name === entry.modelData.device)
                    enabled: currentIndex >= 0 && !root.controller.busy
                    Accessible.name: (root.capture ? "Microfone de " : "Saída de ") + entry.modelData.app
                    onActivated: index => root.controller.send("system_app_route",
                        {direction: root.direction, token: entry.modelData.token, value: model[index].name})
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: root.capture
                        ? "Troca o microfone deste aplicativo. A opção EasyEffects usa o processamento de entrada."
                        : "Muda a saída deste aplicativo. A opção EasyEffects usa o processamento de saída."
                }
                PC.ToolButton {
                    text: root.capture ? "Restaurar microfone" : "Restaurar saída"
                    icon.name: "edit-undo"
                    enabled: entry.modelData.canRestore && !root.controller.busy
                    onClicked: root.controller.send("system_app_restore", {direction: root.direction, token: entry.modelData.token})
                    QQC.ToolTip.visible: hovered || activeFocus
                    QQC.ToolTip.text: text
                }
            }
            Kirigami.Separator { Layout.fillWidth: true }
        }
    }
}
