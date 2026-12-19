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


def preset_names(direction):
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    flatpak = Path.home() / ".var/app/com.github.wwmm.easyeffects"
    folders = [data / "easyeffects", flatpak / "data/easyeffects",
               config / "easyeffects", flatpak / "config/easyeffects"]
    return sorted({path.stem for folder in folders for path in (folder / direction).glob("*.json")
                   if re.fullmatch(r"[^:\r\n]{1,160}", path.stem)})


def status():
    result = {"ok": True, "audio": {}, "effects": {}, "tools": {
        name: bool(shutil.which(name)) for name in ("wpctl", "pw-dump", "playerctl", "n9ctrl", "easyeffects")
    }}
    for direction, target in TARGETS.items():
        try:
            reply = command("wpctl", "get-volume", target)
            match = re.fullmatch(r"Volume: ([0-9.]+)( \[MUTED\])?", reply)
            if match:
                result["audio"][direction] = dict(volume=round(float(match[1])*100),
                                                   muted=bool(match[2]), devices=devices(direction))
        except (OSError, subprocess.SubprocessError) as error:
            result["audio"][direction] = {"error": str(error)}
    try:
        bypass = effects("get_global_bypass")
        if bypass in ("1", "2"):
            result["effects"] = dict(bypass=bypass == "1",
                output=effects("get_last_loaded_preset:output"),
                input=effects("get_last_loaded_preset:input"),
                presets={direction: preset_names(direction) for direction in TARGETS})
    except (OSError, KeyError):
        pass
    return result


def operate(request):
    action = request["op"]
    if action == "system_status":
        return status()
    if action == "system_open":
        tool = {"effects": "easyeffects", "graph": "qpwgraph", "mixer": "pavucontrol-qt"}[request["target"]]
        subprocess.Popen([tool], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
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
