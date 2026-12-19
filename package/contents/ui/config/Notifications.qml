import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_notifications: notifications.checked
    QQC.CheckBox {
        id: notifications
        Kirigami.FormData.label: i18n("Enable notifications")
    }

    property alias cfg_connectionAlerts: connectionAlerts.checked
    QQC.CheckBox {
        id: connectionAlerts
        Kirigami.FormData.label: i18n("Connection and communication events")
    }

    property alias cfg_profileAlerts: profileAlerts.checked
    QQC.CheckBox {
        id: profileAlerts
        Kirigami.FormData.label: i18n("Profile results")
    }

    property alias cfg_batteryAlerts: batteryAlerts.checked
    QQC.CheckBox {
        id: batteryAlerts
        Kirigami.FormData.label: i18n("Low battery warnings")
    }

    property alias cfg_warning: warning.value
    QQC.SpinBox {
        id: warning
        Kirigami.FormData.label: i18n("First battery warning (%)")
        from: 1
        to: 99
        editable: true
    }

    property alias cfg_critical: critical.value
    QQC.SpinBox {
        id: critical
        Kirigami.FormData.label: i18n("Second battery warning (%)")
        from: 1
        to: 99
        editable: true
    }

    property alias cfg_reserve: reserve.value
    QQC.SpinBox {
        id: reserve
        Kirigami.FormData.label: i18n("Third battery warning (%)")
        from: 1
        to: 99
        editable: true
    }

}
