"""Single session observer for the automation simulator."""
import fcntl
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import time

from context_detector import DEFAULT_RULES, choose, signals_now, validate_rules

DEFAULT_SETTINGS = {"enabled": False, "activation": 5, "release": 20, "hold": 30}


def validate_settings(settings):
    if not isinstance(settings, dict) or set(settings) != set(DEFAULT_SETTINGS):
        raise ValueError("Configuração de monitoramento inválida")
    if type(settings["enabled"]) is not bool:
        raise ValueError("Estado do monitoramento inválido")
    for key, limit in (("activation", 60), ("release", 120), ("hold", 300)):
        if type(settings[key]) is not int or not 0 <= settings[key] <= limit:
            raise ValueError(f"Tempo inválido: {key}")
    return dict(settings)


class Stability:
    def __init__(self):
        self.active = None
        self.candidate = None
        self.candidate_since = 0
        self.active_since = 0
        self.absent_since = None

    def update(self, suggestion, now, settings):
        # Changes in evidence for the same rule/profile do not restart its timer.
        def key(match):
            return (match["profile"], match["rule"]) if match else None

        if key(suggestion) != key(self.candidate):
            self.candidate_since = now
        self.candidate = suggestion

        if key(suggestion) == key(self.active):
            self.active = suggestion
            self.absent_since = None
            return

        if self.active and self.absent_since is None:
            self.absent_since = now
        if self.active and now - self.active_since < settings["hold"]:
            return
        if self.active and not suggestion and now - self.absent_since < settings["release"]:
            return
        higher = suggestion and self.active and suggestion["priority"] > self.active["priority"]
        if self.active and not higher and now - self.absent_since < settings["release"]:
            return
        if suggestion and now - self.candidate_since < settings["activation"]:
            return
        self.active = suggestion
        self.active_since = now
        self.absent_since = None


class PipeWireEvents:
    def __init__(self):
        self.pending = bytearray()
        self.nodes = set()

    def changed(self, data):
        self.pending.extend(data)
        changed = False
        while (end := self.pending.find(b"\n]")) >= 0:
            record = bytes(self.pending[:end + 2])
            del self.pending[:end + 2]
            try:
                objects = json.loads(record)
            except ValueError:
                continue
            for item in objects:
                identifier = item.get("id")
                info = item.get("info")
                if info is None and identifier in self.nodes:
                    self.nodes.discard(identifier)
                    changed = True
                elif item.get("type") == "PipeWire:Interface:Node" and (
                    identifier in self.nodes or (info or {}).get("props", {}).get("media.class")
                    in ("Stream/Output/Audio", "Stream/Input/Audio")
                ):
                    self.nodes.add(identifier)
                    changed = True
        if len(self.pending) > 8 * 1024 * 1024:
            self.pending.clear()
        return changed


def watch(base, runtime):
    from manager import read, save

    runtime.mkdir(mode=0o700, exist_ok=True, parents=True)
    with (runtime / "context-monitor.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        monitor(base, runtime, read, save)


def monitor(base, runtime, read, save):
    config = base / "context-monitor.json"
    pause = runtime / "context-pause.json"
    status_file = runtime / "context-status.json"
    children = {}
    selector = selectors.DefaultSelector()
    commands = (("pw-dump", "-N", "--monitor"),
                ("playerctl", "--all-players", "--follow", "status"))
    stability = Stability()
    snapshot_due = time.monotonic()
    reconnect_at = {}
    previous_rules = None
    pipewire = PipeWireEvents()
    signals, missing = set(), []
    last_report = None
    last_write = 0
    try:
        while True:
            settings = validate_settings(read(config, DEFAULT_SETTINGS))
            if not settings["enabled"] or not Path(__file__).is_file():
                return
            now = time.monotonic()
            for args in commands:
                name = args[0]
                if name not in children and now >= reconnect_at.get(name, 0):
                    if not shutil.which(name):
                        reconnect_at[name] = now + 30
                        continue
                    child = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                    children[name] = child
                    if name == "pw-dump":
                        pipewire = PipeWireEvents()
                    selector.register(child.stdout, selectors.EVENT_READ, name)
                    snapshot_due = now + 0.35

            rules = validate_rules(read(base / "context-rules.json", DEFAULT_RULES))
            if rules != previous_rules:
                stability = Stability()
                previous_rules = rules
            if snapshot_due is not None and now >= snapshot_due:
                signals, missing = signals_now()
                snapshot_due = None

            pause_state = read(pause, {})
            paused = pause_state.get("session") is True or pause_state.get("until", 0) > time.time()
            if paused:
                stability = Stability()
            else:
                stability.update(choose(rules, signals), now, settings)
            report = dict(running=True, paused=paused, candidate=stability.candidate,
                          suggestion=stability.active, missing=missing,
                          signals=[dict(kind=kind, app=app) for kind, app in sorted(signals)])
            if report != last_report or now - last_write >= 4:
                save(status_file, dict(report, updated=time.time()))
                last_report, last_write = report, now
            for event, _ in selector.select(timeout=1):
                data = os.read(event.fd, 65536)
                if data:
                    # A burst triggers one fresh snapshot rather than a query per event.
                    if (event.data != "pw-dump" or pipewire.changed(data)) and snapshot_due is None:
                        snapshot_due = time.monotonic() + 0.35
                else:
                    name = event.data
                    child = children.pop(name)
                    selector.unregister(event.fileobj)
                    child.stdout.close()
                    stop(child)
                    reconnect_at[name] = time.monotonic() + 10
                    snapshot_due = time.monotonic() + 0.35
    finally:
        selector.close()
        for child in children.values():
            stop(child)
        status_file.unlink(missing_ok=True)


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


if __name__ == "__main__":
    os.umask(0o077)
    watch(Path(sys.argv[1]), Path(sys.argv[2]))
