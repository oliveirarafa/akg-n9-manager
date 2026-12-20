import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.notification as Notifications

PlasmoidItem {
    id: appletRoot
    preferredRepresentation: compactRepresentation
    switchWidth: 0
    switchHeight: 0
    Plasmoid.status: Plasmoid.configuration.hideDisconnected && !sessionController.connected && !sessionController.busy
        ? PlasmaCore.Types.HiddenStatus : PlasmaCore.Types.ActiveStatus

    property int requestedPage: 0

    toolTipMainText: "AKG N9 Hybrid"
    toolTipSubText: {
        const v = sessionController.values
        const current = sessionController.connected
        const rows = [sessionController.connection(sessionController.snapshot.state)]
        for (const key of ["battery", "source", "mode", v.mode === "ambient" ? "amb_level" : "anc_level", "anc_adapt"])
            rows.push(sessionController.label(key) + " · " + sessionController.display(key, current ? v[key] : undefined))
        rows.push(i18n("Profile · %1", sessionController.panelProfileName || appletRoot.fullRepresentationItem?.profileName || i18n("Custom")))
        if (sessionController.automationLabel)
            rows.push(sessionController.automationLabel)
        if (sessionController.panelState.reason)
            rows.push(i18n("Rule · %1", sessionController.panelState.reason))
        if (sessionController.panelState.app)
            rows.push(i18n("Application · %1", sessionController.panelState.app))
        if (sessionController.panelState.preset)
            rows.push(i18n("EasyEffects · %1", sessionController.panelState.preset))
        if (sessionController.panelState.micMuted === true)
            rows.push(i18n("Default microphone muted"))
        if (sessionController.snapshot.updated)
            rows.push(i18n("Last sync · %1", new Date(sessionController.snapshot.updated * 1000).toLocaleString()))
        return rows.join("\n")
    }

    Controller {
        id: sessionController
        settings: Plasmoid.configuration
        expanded: appletRoot.expanded
        onNotification: (title, message) => {
            notice.title = title
            notice.text = message
            notice.sendEvent()
        }
    }
    Notifications.Notification {
        id: notice
        componentName: "akg-n9-manager"
        eventId: "notification"
        iconName: "audio-headphones"
    }

    compactRepresentation: Compact {
        controller: sessionController
        widget: appletRoot
        config: Plasmoid.configuration
        vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    }
    fullRepresentation: Full {
        controller: sessionController
        widget: appletRoot
    }
    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: i18n("Refresh status")
            icon.name: "view-refresh"
            onTriggered: sessionController.poll(true)
        },
        PlasmaCore.Action {
            text: i18n("Enable ANC")
            enabled: sessionController.canEdit("mode")
            onTriggered: sessionController.send("set", {changes: {mode: "anc"}})
        },
        PlasmaCore.Action {
            text: i18n("Enable ambient mode")
            enabled: sessionController.canEdit("mode")
            onTriggered: sessionController.send("set", {changes: {mode: "ambient"}})
        },
        PlasmaCore.Action {
            text: i18n("Disable noise control")
            enabled: sessionController.canEdit("mode")
            onTriggered: sessionController.send("set", {changes: {mode: "off"}})
        },
        PlasmaCore.Action {
            text: i18n("Keyboard shortcuts")
            icon.name: "preferences-desktop-keyboard"
            onTriggered: sessionController.send("system_open", {target: "shortcuts"})
        },
        PlasmaCore.Action {
            text: i18n("Profiles")
            onTriggered: { appletRoot.requestedPage = 4; appletRoot.expanded = true }
        },
        PlasmaCore.Action {
            text: i18n("Diagnostics")
            onTriggered: { appletRoot.requestedPage = 6; appletRoot.expanded = true }
        },
        PlasmaCore.Action {
            text: i18n("Help")
            onTriggered: { appletRoot.requestedPage = 7; appletRoot.expanded = true }
        }
    ]
}
