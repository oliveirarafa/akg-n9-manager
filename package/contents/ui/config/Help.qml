import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_helpLevel: helpLevel.currentIndex
    QQC.ComboBox {
        id: helpLevel
        Kirigami.FormData.label: i18n("Help detail")
        model: [i18n("Compact"), i18n("Explanatory"), i18n("Detailed")]
    }

    property alias cfg_original: original.checked
    QQC.CheckBox {
        id: original
        Kirigami.FormData.label: i18n("Show original English names")
    }

}
