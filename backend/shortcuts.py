"""Named desktop actions with no default keyboard assignments."""

from html import escape
import json
import os
from pathlib import Path

DESKTOP_ID = "io.github.akgn9manager.Shortcuts.desktop"
PROFILE_ACTIONS = {"profile-gaming": "gaming-competitive", "profile-cinema": "cinema",
                   "profile-meeting": "meeting-direct", "profile-focus": "focus-measured"}
ACTIONS = {
    "battery": ("Check headset battery", "Consultar bateria do fone"),
    "cycle-noise": ("Cycle noise modes", "Alternar modos de ruído"),
    "anc": ("Enable ANC", "Ativar ANC"),
    "ambient": ("Enable ambient mode", "Ativar modo ambiente"),
    "off": ("Disable noise control", "Desativar controle de ruído"),
    "mic-mute": ("Mute default microphone", "Silenciar microfone padrão"),
    "effects-bypass": ("Toggle EasyEffects bypass", "Alternar bypass do EasyEffects"),
    "automation-toggle": ("Toggle authorized automation", "Alternar automação autorizada"),
    "profile-gaming": ("Review competitive gaming profile", "Revisar perfil Jogos competitivos"),
    "profile-cinema": ("Review cinema profile", "Revisar perfil Cinema"),
    "profile-meeting": ("Review meeting profile", "Revisar perfil Reunião"),
    "profile-focus": ("Review focus profile", "Revisar perfil Estudos"),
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


def format_value(key, value, catalog):
    if value is None:
        return "Indisponível"
    setting = catalog.get(key, {})
    if isinstance(value, bool):
        return "Ativado" if value else "Desativado"
    if isinstance(value, dict):
        if value.get("on") == 0:
            return "Desativado"
        field = setting.get("field")
        if field == "min":
            return f"{value[field]} min"
        if field in value:
            value = value[field]
        else:
            return json.dumps(value, ensure_ascii=False)
    for entry in setting.get("options", []):
        if entry["value"] == value:
            return entry.get("pt", str(value))
    if setting.get("kind") == "toggle" and value in (0, 1):
        return "Ativado" if value else "Desativado"
    return str(value) or "Indisponível"


def preview_text(result, catalog):
    profile = result["profile"]
    lines = []
    for section, prior in (("diff", "before"), ("effectDiff", "effectBefore")):
        for key, value in result[section].items():
            label = catalog.get(key, {}).get("label", key)
            if section == "effectDiff":
                label = "EasyEffects · " + {"input": "Entrada", "output": "Saída", "bypass": "Bypass"}[key]
            before = format_value(key, result[prior].get(key), catalog)
            after = format_value(key, value, catalog)
            lines.append(f"{label} · {before} → {after}")
    body = "<p>" + escape(str(profile.get("pt") or profile["name"])) + "</p><ul>"
    body += "".join("<li>" + escape(line) + "</li>" for line in lines) + "</ul>"
    condition = profile.get("effects", {}).get("eq_condition")
    if condition and result["effectDiff"]:
        internal = "Studio" if condition == "studio" else "padrão, sem Studio"
        body += f"<p>Confirme que o EQ interno do fone está no modo {internal}.</p>"
    return body
