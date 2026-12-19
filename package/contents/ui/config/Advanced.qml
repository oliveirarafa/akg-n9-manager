import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_experimental: experimental.checked
    QQC.CheckBox {
        id: experimental
        Kirigami.FormData.label: i18n("Allow experimental settings")
    }

    property alias cfg_combination: combination.checked
    QQC.CheckBox {
        id: combination
        Kirigami.FormData.label: i18n("Allow experimental Hi-Res and audio processing combination")
    }

    property alias cfg_smart: smart.checked
    QQC.CheckBox {
        id: smart
        Kirigami.FormData.label: i18n("Allow Smart Talk over the dongle")
    }

    property alias cfg_showRaw: showRaw.checked
    QQC.CheckBox {
        id: showRaw
        Kirigami.FormData.label: i18n("Show raw status JSON in diagnostics")
    }

}
