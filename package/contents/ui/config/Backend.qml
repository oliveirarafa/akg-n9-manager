import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_executable: executable.text
    QQC.TextField {
        id: executable
        Kirigami.FormData.label: i18n("Absolute path to N9Ctrl (empty for automatic detection)")
    }

    property alias cfg_retention: retention.value
    QQC.SpinBox {
        id: retention
        Kirigami.FormData.label: i18n("Automatic backups to keep")
        from: 1
        to: 100
        editable: true
    }

    property alias cfg_demo: demo.checked
    QQC.CheckBox {
        id: demo
        Kirigami.FormData.label: i18n("Enable demonstration mode")
    }

    property string cfg_scenario: "normal"
    QQC.ComboBox {
        id: scenario
        Kirigami.FormData.label: i18n("Demonstration scenario")
        model: [{name: i18n("Normal"), code: "normal"}, {name: i18n("Headset offline"), code: "offline"}, {name: i18n("Dongle unavailable"), code: "dongle"}, {name: i18n("Permission denied"), code: "permission"}, {name: i18n("Timeout"), code: "timeout"}, {name: i18n("Reconnecting"), code: "reconnecting"}, {name: i18n("Rejected change"), code: "rejected"}, {name: i18n("Partial profile"), code: "partial"}, {name: i18n("Incomplete status"), code: "incomplete"}, {name: i18n("Invalid JSON"), code: "invalid"}]
        textRole: "name"
        valueRole: "code"
        currentIndex: indexOfValue(cfg_scenario)
        onActivated: cfg_scenario = currentValue
    }

}
