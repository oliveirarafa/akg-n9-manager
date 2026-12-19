import org.kde.plasma.configuration

ConfigModel {
    ConfigCategory {
        name: i18n("General")
        icon: "configure"
        source: "config/General.qml"
    }
    ConfigCategory {
        name: i18n("Refresh")
        icon: "configure"
        source: "config/Refresh.qml"
    }
    ConfigCategory {
        name: i18n("Notifications")
        icon: "configure"
        source: "config/Notifications.qml"
    }
    ConfigCategory {
        name: i18n("Help")
        icon: "configure"
        source: "config/Help.qml"
    }
    ConfigCategory {
        name: i18n("Backend")
        icon: "configure"
        source: "config/Backend.qml"
    }
    ConfigCategory {
        name: i18n("Advanced")
        icon: "configure"
        source: "config/Advanced.qml"
    }
}
