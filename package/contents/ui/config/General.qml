import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property string cfg_language: "auto"
    QQC.ComboBox {
        id: language
        Kirigami.FormData.label: i18n("Catalog language")
        model: [{name: i18n("System language"), code: "auto"}, {name: i18n("Português (Brasil)"), code: "pt"}, {name: i18n("English"), code: "en"}]
        textRole: "name"
        valueRole: "code"
        currentIndex: indexOfValue(cfg_language)
        onActivated: cfg_language = currentValue
    }

    property alias cfg_indicator: indicator.currentIndex
    QQC.ComboBox {
        id: indicator
        Kirigami.FormData.label: i18n("Panel display")
        model: [i18n("Icon"), i18n("Icon and battery"), i18n("Icon and noise mode"), i18n("Icon, battery and noise mode"), i18n("Battery only")]
    }

    property alias cfg_panelProfile: panelProfile.checked
    QQC.CheckBox {
        id: panelProfile
        Kirigami.FormData.label: i18n("Show active profile on the panel")
    }

    property alias cfg_panelAutomation: panelAutomation.checked
    QQC.CheckBox {
        id: panelAutomation
        Kirigami.FormData.label: i18n("Show automation status on the panel")
    }

    property alias cfg_panelMic: panelMic.checked
    QQC.CheckBox {
        id: panelMic
        Kirigami.FormData.label: i18n("Show when the default microphone is muted")
    }

    property alias cfg_hideBattery: hideBattery.checked
    QQC.CheckBox {
        id: hideBattery
        Kirigami.FormData.label: i18n("Hide unavailable battery")
    }

    property alias cfg_hideDisconnected: hideDisconnected.checked
    QQC.CheckBox {
        id: hideDisconnected
        Kirigami.FormData.label: i18n("Hide widget when disconnected")
    }

    property alias cfg_popupWidth: popupWidth.value
    QQC.SpinBox {
        id: popupWidth
        Kirigami.FormData.label: i18n("Popup width")
        from: 330
        to: 700
        editable: true
    }

    property alias cfg_middle: middle.checked
    QQC.CheckBox {
        id: middle
        Kirigami.FormData.label: i18n("Middle click cycles noise modes")
    }

    property alias cfg_wheel: wheel.checked
    QQC.CheckBox {
        id: wheel
        Kirigami.FormData.label: i18n("Mouse wheel adjusts the active noise level")
    }

}
