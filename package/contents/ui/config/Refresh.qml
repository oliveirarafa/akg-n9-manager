import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_foreground: foreground.value
    QQC.SpinBox {
        id: foreground
        Kirigami.FormData.label: i18n("Open popup refresh interval (seconds)")
        from: 5
        to: 600
        editable: true
    }

    property alias cfg_background: background.value
    QQC.SpinBox {
        id: background
        Kirigami.FormData.label: i18n("Background battery interval (seconds)")
        from: 5
        to: 600
        editable: true
    }

    property alias cfg_fullInterval: fullInterval.value
    QQC.SpinBox {
        id: fullInterval
        Kirigami.FormData.label: i18n("Full background refresh interval (seconds)")
        from: 15
        to: 900
        editable: true
    }

}
