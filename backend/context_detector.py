"""Read local context and suggest a profile without changing audio."""
import json
import re
import shutil
import subprocess

STREAMS = {"Stream/Output/Audio": "playback", "Stream/Input/Audio": "capture"}
SIGNALS = {"playback", "capture", "mpris"}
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
                or not isinstance(apps, str) or not apps.strip() or len(apps) > 300
                or not isinstance(profile, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", profile)
                or type(priority) is not int or not 0 <= priority <= 999
                or not isinstance(signal, str) or signal not in SIGNALS):
            raise ValueError("Nome, aplicativos, perfil, sinal ou prioridade inválidos")
        entry = dict(name=name.strip(), apps=identity(apps), profile=profile,
                     priority=priority, signal=signal)
        if "automatic" in rule:
            from context_automation import approved
            entry["automatic"] = approved(rule["automatic"])
        if "automaticEffects" in rule:
            from system_audio import profile_effects
            entry["automaticEffects"] = profile_effects(rule["automaticEffects"])
        valid.append(entry)
    return valid


def choose(rules, signals):
    for index, rule in sorted(enumerate(rules), key=lambda pair: -pair[1]["priority"]):
        aliases = {identity(app) for app in rule["apps"].split(",")} - {""}
        matching = sorted(app for signal, app in signals if signal == rule["signal"] and app in aliases)
        if matching:
            return dict(rule=rule["name"], profile=rule["profile"], app=matching[0],
                        signal=rule["signal"], priority=rule["priority"], ruleIndex=index)
    return None
