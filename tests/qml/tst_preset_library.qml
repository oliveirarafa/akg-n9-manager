import QtQuick
import QtTest
import "../../package/contents/ui" as Widget

Item {
    width: 420
    height: 370
    function i18n(message) { return message }
    QtObject {
        id: fake
        property bool busy: false
        property var settings: ({demo: false})
        signal completed(string operation, var result)
        property var request: ({})
        function send(op, options) { request = {op, options} }
    }
    Widget.PresetLibrary {
        id: library
        width: parent.width
        controller: fake
    }
    SignalSpy { id: imported; target: library; signalName: "imported" }
    TestCase {
        name: "PresetLibrary"
        when: windowShown
        function test_favorite_request_keeps_the_selected_preset() {
            fake.completed("system_preset_list", {ok: true, presetLibrary: {output: ["Cinema", "Jogos"]},
                           presetFavorites: {output: ["Cinema"]}})
            library.selected = "Jogos"
            const favorite = findChild(library, "presetFavorite")
            favorite.clicked()
            compare(fake.request.options, {direction: "output", name: "Jogos", favorite: true})
            fake.completed("system_preset_favorite", {ok: true, presetFavorites: {output: ["Cinema", "Jogos"]}})
            compare(library.selected, "Jogos")
            verify(favorite.favorite)
        }
        function test_import_updates_library_and_failed_export_preserves_listing() {
            const presets = {input: ["Entrada nova"], output: []}
            fake.completed("system_preset_import", {ok: true, presetLibrary: presets,
                           presetLibraryMessage: "Preset importado"})
            compare(imported.count, 1)
            compare(library.presets.input, ["Entrada nova"])
            compare(library.feedback, "Preset importado")
            fake.completed("system_preset_export", {ok: false, detail: "O arquivo existe"})
            compare(imported.count, 1)
            compare(library.presets.input, ["Entrada nova"])
            compare(library.feedback, "O arquivo existe")
        }
    }
}
