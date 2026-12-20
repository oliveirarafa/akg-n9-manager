"""Explicit operations for WirePlumber and the EasyEffects local server."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import time

TARGETS = {"output": "@DEFAULT_AUDIO_SINK@", "input": "@DEFAULT_AUDIO_SOURCE@"}


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True,
                          timeout=3, env={**os.environ, "LC_ALL": "C"}).stdout.strip()


def effects(message, reply=True):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(0.7)
        client.connect(str(Path(os.environ["XDG_RUNTIME_DIR"]) / "EasyEffectsServer"))
        client.sendall((message + "\n").encode())
        return client.recv(4096).decode().strip() if reply else None


def devices(direction):
    kind = {"output": "sinks", "input": "sources"}[direction]
    result = []
    for line in command("wpctl", "list", "audio", kind).splitlines():
        fields = line.split("\t")
        if len(fields) == 4 and fields[0].isdecimal():
            result.append(dict(id=fields[0], name=fields[1], default=fields[3] == "*"))
    return result


def preset_folders(direction):
    if direction not in TARGETS:
        raise ValueError("Selecione entrada ou saída")
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    flatpak = Path.home() / ".var/app/com.github.wwmm.easyeffects"
    roots = [data / "easyeffects", flatpak / "data/easyeffects",
             config / "easyeffects", flatpak / "config/easyeffects"]
    return [root / direction for root in roots]


def preset_names(direction):
    return sorted({path.stem for folder in preset_folders(direction) for path in folder.glob("*.json")
                   if re.fullmatch(r"[^:\r\n]{1,160}", path.stem)})


def volume(direction):
    reply = command("wpctl", "get-volume", TARGETS[direction])
    match = re.fullmatch(r"Volume: ([0-9.]+)( \[MUTED\])?", reply)
    if not match:
        return {}
    return dict(volume=round(float(match[1]) * 100), muted=bool(match[2]))


def status():
    result = {"ok": True, "audio": {}, "effects": {}, "tools": {
        name: bool(shutil.which(name)) for name in ("wpctl", "pw-dump", "playerctl", "n9ctrl", "easyeffects")
    }}
    for direction in TARGETS:
        try:
            snapshot = volume(direction)
            if snapshot:
                result["audio"][direction] = dict(snapshot, devices=devices(direction))
        except (OSError, subprocess.SubprocessError) as error:
            result["audio"][direction] = {"error": str(error)}
    result["effects"] = effects_status()
    return result


def comparison_status():
    try:
        reply = effects("get_global_bypass")
    except (OSError, KeyError):
        reply = None
    return {"bypass": reply == "1"} if reply in ("1", "2") else {}


def compare(value, expected, on_write=None):
    if type(value) is not bool or type(expected) is not bool:
        raise ValueError("Estado de bypass inválido")
    current = comparison_status()
    if not current:
        return dict(ok=False, state="effects_offline", effects={})
    if current["bypass"] != expected:
        return dict(ok=False, state="changed", effects=current)
    if current["bypass"] == value:
        return dict(ok=True, effects=current)
    try:
        effects(f"global_bypass:{int(value)}", reply=False)
    except (OSError, KeyError):
        return dict(ok=False, state="effects_offline", effects={})
    if on_write:
        on_write()
    for attempt in range(5):
        if attempt:
            time.sleep(0.1)
        current = comparison_status()
        if not current or current["bypass"] == value:
            break
    if current.get("bypass") == value:
        return dict(ok=True, effects=current)
    return dict(ok=False, state="unconfirmed" if current else "effects_offline", effects=current)


def effects_status(include_presets=True):
    try:
        bypass = effects("get_global_bypass")
        if bypass in ("1", "2"):
            result = dict(bypass=bypass == "1", output=effects("get_last_loaded_preset:output"),
                          input=effects("get_last_loaded_preset:input"))
            if include_presets:
                result["presets"] = {direction: preset_names(direction) for direction in TARGETS}
            return result
    except (OSError, KeyError):
        pass
    return {}


def profile_effects(data):
    if not isinstance(data, dict) or set(data) - {"input", "output", "bypass", "eq_condition"}:
        raise ValueError("Invalid profile effects")
    for direction in TARGETS:
        if direction in data and (not isinstance(data[direction], str)
                                 or not re.fullmatch(r"[^:\r\n]{1,160}", data[direction])):
            raise ValueError("Invalid preset name")
    if "bypass" in data and type(data["bypass"]) is not bool:
        raise ValueError("Invalid bypass state")
    if "eq_condition" in data and data["eq_condition"] not in ("anc", "studio"):
        raise ValueError("Invalid internal EQ condition")
    return dict(data)


def effect_changes(desired, mode):
    if not desired:
        return {}, {}
    current = status()["effects"]
    if "bypass" not in current:
        raise ValueError("Servidor local EasyEffects indisponível")
    for direction in TARGETS:
        if direction in desired and desired[direction] not in current["presets"][direction]:
            raise ValueError(f"Preset indisponível: {desired[direction]}")
    output = desired.get("output", "")
    if output.startswith("AKG N9 Hybrid - AutoEq ANC"):
        condition = "studio" if output.endswith(" Studio") else "anc"
        if mode != "anc" or desired.get("eq_condition") != condition:
            raise ValueError("O preset AutoEq exige ANC e confirmação do EQ interno correspondente")
    diff = {key: desired[key] for key in (*TARGETS, "bypass")
            if key in desired and current.get(key) != desired[key]}
    return diff, {key: current.get(key) for key in diff}


def operate(request):
    action = request["op"]
    if action == "system_status":
        return status()
    if action == "system_open":
        tools = {"effects": ["easyeffects"], "graph": ["qpwgraph"], "mixer": ["pavucontrol-qt"],
                 "shortcuts": ["kcmshell6", "kcm_keys"]}
        subprocess.Popen(tools[request["target"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return {"ok": True}
    if action == "system_bypass":
        if type(request["value"]) is not bool:
            raise ValueError("Invalid bypass state")
        effects("global_bypass:" + str(int(request["value"])), reply=False)
        result = status()
        result["ok"] = result["effects"].get("bypass") == request["value"]
        return result
    if action == "system_preset":
        pipeline = request["direction"]
        name = request["value"]
        if pipeline not in TARGETS or name not in preset_names(pipeline):
            raise ValueError("Unknown EasyEffects preset")
        if pipeline == "output" and name.startswith("AKG N9 Hybrid - AutoEq ANC"):
            condition = "studio" if name.endswith(" Studio") else "anc"
            if request.get("eq_condition") != condition:
                raise ValueError("Confirm the matching ANC and internal EQ condition")
        effects(f"load_preset:{pipeline}:{name}", reply=False)
        for _ in range(5):
            if effects(f"get_last_loaded_preset:{pipeline}") == name:
                return status()
            time.sleep(0.15)
        return dict(ok=False, state="command", detail="EasyEffects did not confirm the preset")
    direction = request["direction"]
    target = TARGETS[direction]
    value = request["value"]
    if action == "system_volume" and type(value) is int and 0 <= value <= 100:
        command("wpctl", "set-volume", target, f"{value}%")
    elif action == "system_mute" and type(value) is bool:
        command("wpctl", "set-mute", target, str(int(value)))
    elif action == "system_default" and isinstance(value, str):
        device = next((item for item in devices(direction) if item["name"] == value), None)
        if not device:
            raise ValueError("Device is no longer available")
        command("wpctl", "set-default", device["id"])
    else:
        raise ValueError("Invalid audio operation")
    return status()
