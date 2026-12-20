"""Read local context and suggest a profile without changing audio."""
from datetime import datetime
import json
import time
import re
import shutil
import subprocess

STREAMS = {"Stream/Output/Audio": "playback", "Stream/Input/Audio": "capture"}
TIMING_LIMITS = {"activation": 60, "release": 120, "hold": 300}
WINDOW_SIGNALS = {"open", "focus", "fullscreen"}
SIGNALS = {"playback", "capture", "mpris", "streaming"} | WINDOW_SIGNALS
DEFAULT_RULES = [
    {"name": "Reunião com captura ativa", "apps": "zoom,teams,discord", "signal": "capture",
     "profile": "meeting-direct", "priority": 100},
    {"name": "Emulador reproduzindo áudio", "apps": "rpcs3,dolphin-emu,pcsx2",
     "signal": "playback", "profile": "gaming-immersive", "priority": 80},
    {"name": "Player de vídeo reproduzindo", "apps": "vlc,mpv",
     "signal": "mpris", "profile": "cinema", "priority": 70},
    {"name": "Player de música reproduzindo", "apps": "spotify,elisa,amarok",
     "signal": "mpris", "profile": "music-measured", "priority": 60},
]


def capture(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=2, check=False)


def identity(value):
    return str(value or "").strip().casefold()


def pipewire_signals(objects):
    signals = set()
    for node in objects:
        if node.get("type") != "PipeWire:Interface:Node":
            continue
        info = node.get("info") or {}
        props = info.get("props") or {}
        signal = STREAMS.get(props.get("media.class"))
        if info.get("state") == "running" and signal:
            for key in ("application.id", "application.name", "application.process.binary"):
                app = identity(props.get(key))
                if app:
                    signals.add((signal, app[:100]))
    return signals


def signals_now():
    signals = set()
    missing = []
    try:
        process = capture(["pw-dump", "-N"])
        if process.returncode:
            raise ValueError("PipeWire snapshot unavailable")
        signals.update(pipewire_signals(json.loads(process.stdout)))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        missing.append("PipeWire")
    if shutil.which("playerctl"):
        try:
            process = capture(["playerctl", "--all-players", "status", "--format",
                               "{{playerName}}\t{{status}}"])
            for line in process.stdout.splitlines():
                app, _, state = line.partition("\t")
                if state == "Playing" and app:
                    signals.add(("mpris", identity(app)[:100]))
        except (OSError, subprocess.TimeoutExpired):
            missing.append("Playerctl")
    else:
        missing.append("Playerctl")
    return signals, missing


def validate_timing(timing):
    if not isinstance(timing, dict) or timing.keys() != TIMING_LIMITS.keys():
        raise ValueError("Defina ativação, tolerância e permanência")
    for key, limit in TIMING_LIMITS.items():
        if type(timing[key]) is not int or not 0 <= timing[key] <= limit:
            raise ValueError(f"Tempo inválido: {key}")
    return {key: timing[key] for key in TIMING_LIMITS}


def validate_rules(rules):
    if not isinstance(rules, list) or len(rules) > 32:
        raise ValueError("São permitidas até 32 regras")
    valid = []
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Regra inválida")
        name, apps, profile = (rule.get(key) for key in ("name", "apps", "profile"))
        priority, signal = rule.get("priority"), rule.get("signal")
        if (not isinstance(name, str) or not name.strip() or len(name) > 100
                or not isinstance(apps, str) or (signal != "limits" and not apps.strip()) or len(apps) > 300
                or not isinstance(profile, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", profile)
                or type(priority) is not int or not 0 <= priority <= 999
                or not isinstance(signal, str) or signal not in SIGNALS | {"limits"}):
            raise ValueError("Nome, aplicativos, perfil, sinal ou prioridade inválidos")
        entry = dict(name=name.strip(), apps=identity(apps), profile=profile,
                     priority=priority, signal=signal)
        if "timing" in rule:
            entry["timing"] = validate_timing(rule["timing"])
        if "second" in rule:
            second = rule["second"]
            operator = rule.get("operator")
            if (signal == "limits" or not isinstance(second, dict) or operator not in ("all", "any")
                    or not isinstance(second.get("signal"), str) or second["signal"] not in SIGNALS or not isinstance(second.get("apps"), str)
                    or not second["apps"].strip() or len(second["apps"]) > 300):
                raise ValueError("Segunda condição inválida")
            entry.update(second=dict(apps=identity(second["apps"]), signal=second["signal"]), operator=operator)
        if "batteryBelow" in rule:
            value = rule["batteryBelow"]
            if type(value) is not int or not 1 <= value <= 100:
                raise ValueError("Limite de bateria inválido")
            entry["batteryBelow"] = value
        if "hours" in rule:
            hours = rule["hours"]
            if (not isinstance(hours, list) or len(hours) != 2 or hours[0] == hours[1]
                    or any(not isinstance(value, str) or not re.fullmatch(
                        r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value) for value in hours)):
                raise ValueError("Use dois horários diferentes no formato HH:MM")
            entry["hours"] = hours
        if signal == "limits" and not ({"batteryBelow", "hours"} & entry.keys()):
            raise ValueError("Defina horário ou limite de bateria para esta regra")
        if "automatic" in rule:
            from context_automation import approved
            entry["automatic"] = approved(rule["automatic"])
        if "automaticEffects" in rule:
            from system_audio import profile_effects
            entry["automaticEffects"] = profile_effects(rule["automaticEffects"])
        valid.append(entry)
    return valid


def fresh_battery(snapshot, now=None):
    now = time.time() if now is None else now
    battery = snapshot.get("values", {}).get("battery")
    updated = snapshot.get("attempt", snapshot.get("updated", 0))
    if (snapshot.get("state") == "connected" and type(battery) is int and 0 <= battery <= 100
            and type(updated) in (int, float) and 0 <= now - updated <= 120):
        return battery
    return None


def matches(condition, signals):
    aliases = {identity(app) for app in condition["apps"].split(",")} - {""}
    signal = condition["signal"]
    return [dict(signal=signal, app=app) for app in sorted(app for kind, app in signals
                                                            if kind == signal and app in aliases)]


def choose(rules, signals, *, battery=None, clock=None):
    clock = datetime.now().strftime("%H:%M") if clock is None else clock
    for index, rule in sorted(enumerate(rules), key=lambda pair: -pair[1]["priority"]):
        if "batteryBelow" in rule and (battery is None or battery >= rule["batteryBelow"]):
            continue
        if "hours" in rule:
            start, end = rule["hours"]
            inside = start <= clock < end if start < end else clock >= start or clock < end
            if not inside:
                continue
        if rule["signal"] == "limits":
            reasons = ([dict(signal="limite", app="Bateria")] if "batteryBelow" in rule else [])
            if "hours" in rule:
                reasons.append(dict(signal="limite", app="Horário local"))
            primary = reasons
        else:
            primary = matches(rule, signals)
        secondary = matches(rule["second"], signals) if "second" in rule else []
        if "second" in rule and rule.get("operator") == "all" and (not primary or not secondary):
            continue
        evidence = primary + [item for item in secondary if item not in primary]
        if evidence:
            return dict(rule=rule["name"], profile=rule["profile"], app=evidence[0]["app"],
                        signal=evidence[0]["signal"], evidence=evidence,
                        priority=rule["priority"], ruleIndex=index, timing=rule.get("timing", {}))
    return None
