import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Layouts
import org.kde.plasma.components as PC

GridLayout {
    id: root
    columns: 2
    property alias activation: activationTime.value
    property alias release: releaseTime.value
    property alias hold: holdTime.value

    PC.Label { text: i18n("Ativação (s)") }
    QQC.SpinBox {
        id: activationTime
        objectName: "activationTime"
        from: 0
        to: 60
        editable: true
        Accessible.name: i18n("Tempo de ativação em segundos")
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Tempo durante o qual a condição precisa permanecer ativa antes de trocar de perfil.")
    }
    PC.Label { text: i18n("Tolerância ao encerrar (s)") }
    QQC.SpinBox {
        id: releaseTime
        from: 0
        to: 120
        editable: true
        Accessible.name: i18n("Tolerância ao encerrar em segundos")
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Mantém o perfil durante uma pausa breve ou enquanto uma regra de prioridade igual ou menor aguarda a troca.")
    }
    PC.Label { text: i18n("Permanência mínima (s)") }
    QQC.SpinBox {
        id: holdTime
        from: 0
        to: 300
        editable: true
        Accessible.name: i18n("Permanência mínima em segundos")
        QQC.ToolTip.visible: hovered || activeFocus
        QQC.ToolTip.text: i18n("Tempo mínimo antes de outra troca automática. Uma suspensão ou ação manual pode interromper a espera.")
    }
}
