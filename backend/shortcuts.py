"""Named desktop actions with no default keyboard assignments."""

import os
from pathlib import Path

DESKTOP_ID = "io.github.akgn9manager.Shortcuts.desktop"
ACTIONS = {
    "battery": ("Check headset battery", "Consultar bateria do fone"),
    "cycle-noise": ("Cycle noise modes", "Alternar modos de ruído"),
    "anc": ("Enable ANC", "Ativar ANC"),
    "ambient": ("Enable ambient mode", "Ativar modo ambiente"),
    "off": ("Disable noise control", "Desativar controle de ruído"),
    "mic-mute": ("Mute default microphone", "Silenciar microfone padrão"),
    "effects-bypass": ("Toggle EasyEffects bypass", "Alternar bypass do EasyEffects"),
    "automation-toggle": ("Toggle authorized automation", "Alternar automação autorizada"),
}


def launcher_path():
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return data / "applications" / DESKTOP_ID


def entry(executable):
    # Exec quoting precedes Desktop Entry string escaping.
    argument = str(executable).replace("%", "%%").replace("\\", "\\\\")
    for character in ('"', "`", '$'):
        argument = argument.replace(character, "\\" + character)
    argument = argument.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
    command = f'/usr/bin/python3 "{argument}" --shortcut'
    lines = ["[Desktop Entry]", "Type=Application", "Name=AKG N9 Manager — Audio shortcuts",
             "Name[pt_BR]=AKG N9 Manager — Atalhos de áudio", "Icon=audio-headphones",
             "Categories=AudioVideo;Audio;", "Terminal=false", f"Exec={command} battery",
             "Actions=" + ";".join(ACTIONS) + ";"]
    for key, (english, portuguese) in ACTIONS.items():
        lines.extend(("", f"[Desktop Action {key}]", f"Name={english}", f"Name[pt_BR]={portuguese}",
                      f"Exec={command} {key}"))
    return "\n".join(lines) + "\n"


def configure(executable):
    path = launcher_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = entry(executable)
    if not path.is_file() or path.read_text() != payload:
        path.write_text(payload)
