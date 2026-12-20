"""Single session observer for the automation simulator."""
import fcntl
from html import escape
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import time

import browser_context
from context_automation import paused as is_paused
from context_detector import (DEFAULT_RULES, TIMING_LIMITS, choose, fresh_battery, signals_now,
                              validate_rules, validate_timing)
from kwin_context import Observer

DEFAULT_SETTINGS = {"enabled": False, "apply": False, "kwin": False, "activation": 5, "release": 20,
                    "hold": 30, "history": False, "retention": 14, "notify_applied": False,
                    "notify_restored": False, "notify_failed": False, "executable": ""}


def validate_settings(settings):
    if not isinstance(settings, dict) or set(settings) - DEFAULT_SETTINGS.keys():
        raise ValueError("Configuração de monitoramento inválida")
    settings = dict(DEFAULT_SETTINGS, **settings)
    if any(type(settings[key]) is not bool for key in ("enabled", "apply", "kwin", "history",
                                                               "notify_applied", "notify_restored", "notify_failed")):
        raise ValueError("Estado do monitoramento inválido")
    validate_timing({key: settings[key] for key in TIMING_LIMITS})
    if type(settings["retention"]) is not int or not 1 <= settings["retention"] <= 90:
        raise ValueError("A retenção deve ficar entre 1 e 90 dias")
    path = settings["executable"]
    if not isinstance(path, str) or len(path) > 4096 or "\x00" in path or (path and not os.path.isabs(path)):
        raise ValueError("Use um caminho absoluto para o executável do N9Ctrl")
    return settings


def history(base, runtime, read, save, *, event=None, clear=False):
    path = base / "context-history.json"
    settings = validate_settings(read(base / "context-monitor.json", DEFAULT_SETTINGS))
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (runtime / "context-history.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if clear:
            path.unlink(missing_ok=True)
            return []
        now = time.time()
        entries = read(path, [])
        cutoff = now - settings["retention"] * 86400
        kept = [item for item in entries if item["at"] >= cutoff][-500:]
        if event is not None and settings["history"]:
            last = kept[-1] if kept else None
            duplicate = last and all(last.get(key) == value for key, value in event.items())
            if not duplicate or now - last["at"] >= 60:
                kept.append(dict(event, at=now))
                kept = kept[-500:]
        if entries != kept:
            save(path, kept)
        return list(reversed(kept))


def desktop_notice(title, body):
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        return
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                      "org.freedesktop.Notifications", "Notify",
                      GLib.Variant("(susssasa{sv}i)", ("AKG N9 Manager", 0, "audio-headphones",
                                                     title, body, [], {}, -1)),
                      None, Gio.DBusCallFlags.NO_AUTO_START, 750, None)
    except GLib.Error:
        # A missing desktop daemon must not affect changes to the audio state.
        pass


class AutomationNotices:
    def __init__(self):
        self.failed = set()

    def transition(self, result, match, previous, settings):
        if result["ok"]:
            self.failed.clear()
            current = result.get("automatic")
            if current and (current != previous or result.get("changed")) and settings["notify_applied"]:
                desktop_notice("Perfil automático aplicado", escape(match["rule"]))
            elif not current and result.get("changed") and settings["notify_restored"]:
                desktop_notice("Áudio restaurado", "A automação restaurou os ajustes anteriores.")
            return

        if not settings["notify_failed"] or result.get("state") == "busy":
            return
        partial = bool(result.get("report", {}).get("applied"))
        identity = (match["ruleIndex"], match["profile"]) if match else None
        key = (identity, partial)
        if key in self.failed:
            return
        self.failed.add(key)
        if partial:
            desktop_notice("Perfil aplicado parcialmente", "Veja em Automações quais ajustes precisam de revisão.")
        else:
            desktop_notice("Falha na automação de áudio", "Consulte Automações para ver os detalhes.")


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
            return (match.get("ruleIndex"), match["profile"], match["rule"]) if match else None

        if key(suggestion) != key(self.candidate):
            self.candidate_since = now
        self.candidate = suggestion

        if key(suggestion) == key(self.active):
            self.active = suggestion
            self.absent_since = None
            return

        if self.active:
            if self.absent_since is None:
                self.absent_since = now
            timing = self.active.get("timing", {})
            if now - self.active_since < timing.get("hold", settings["hold"]):
                return
            higher = suggestion and suggestion["priority"] > self.active["priority"]
            if not higher and now - self.absent_since < timing.get("release", settings["release"]):
                return
        if suggestion:
            activation = suggestion.get("timing", {}).get("activation", settings["activation"])
            if now - self.candidate_since < activation:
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
    from manager import dispatch, read, save

    runtime.mkdir(mode=0o700, exist_ok=True, parents=True)
    with (runtime / "context-monitor.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        monitor(base, runtime, read, save, dispatch)


def monitor(base, runtime, read, save, dispatch):
    config = base / "context-monitor.json"
    pause = runtime / "context-pause.json"
    status_file = runtime / "context-status.json"
    children = {}
    selector = selectors.DefaultSelector()
    commands = (("pw-dump", "-N", "--monitor"),
                ("playerctl", "--all-players", "--follow", "status"))
    stability = Stability()
    notices = AutomationNotices()
    snapshot_due = time.monotonic()
    reconnect_at = {}
    previous_rules = None
    pipewire = PipeWireEvents()
    signals, missing = set(), []
    last_report = None
    last_write = 0
    last_transition = object()
    applied = None
    automation_error = ""
    automation_report = {}
    retry_at = 0
    previous_backend = None
    verify_at = 0
    window_observer = None
    window_check_at = 0
    absent_since = None
    previous_pause = None

    def transition(match):
        try:
            return dispatch({"op": "context_automatic", "match": match,
                             "expectedRule": rules[match["ruleIndex"]] if match else None})
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return dict(ok=False, state="command", detail=str(error))
    try:
        while True:
            settings = validate_settings(read(config, DEFAULT_SETTINGS))
            if not Path(__file__).is_file():
                return
            if not settings["enabled"] and not (runtime / "context-automatic.json").exists():
                return
            now = time.monotonic()
            if settings["executable"] != previous_backend:
                previous_backend = settings["executable"]
                retry_at = now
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

            window_signals = set()
            ready = False
            unavailable = list(missing)
            if settings["enabled"] and settings["kwin"]:
                check_window = now >= window_check_at
                if check_window:
                    window_check_at = now + 10
                    if window_observer is None:
                        try:
                            window_observer = Observer()
                        except (ImportError, RuntimeError):
                            pass
                if window_observer is not None:
                    window_signals, ready = window_observer.sample(check_script=check_window)
                if not ready:
                    unavailable.append("KWin")
            elif window_observer is not None:
                window_observer.close()
                window_observer = None
                window_check_at = 0
            streaming = any(rule["signal"] == "streaming" or rule.get("second", {}).get("signal") == "streaming"
                            for rule in rules)
            current_signals = signals | window_signals
            if streaming:
                current_signals.update(browser_context.signals_now())

            pause_state = read(pause, {})
            if pause_state != previous_pause:
                absent_since = None
                previous_pause = pause_state
            paused_app = pause_state.get("app", "")
            if paused_app and ready and ("open", paused_app) not in window_signals:
                if absent_since is None:
                    absent_since = now
                elif now - absent_since >= 2:
                    result = dispatch({"op": "context_monitor_resume_closed", "expected": pause_state})
                    if result.get("ok"):
                        pause_state = result["pause"]
            else:
                absent_since = None
            paused = is_paused(pause_state)
            if paused:
                stability = Stability()
            else:
                battery = None
                if any("batteryBelow" in rule for rule in rules):
                    cached = read(runtime / "cache.json", {})
                    if cached.get("identity") == (settings["executable"] or "auto"):
                        battery = fresh_battery(cached)
                stability.update(choose(rules, current_signals, battery=battery), now, settings)
            match = stability.active if settings["enabled"] and settings["apply"] and not paused else None
            fingerprint = (match, previous_rules, pause_state, settings["apply"], settings["executable"])
            journal = (runtime / "context-automatic.json").exists()
            if (match or journal) and fingerprint != last_transition and now >= retry_at:
                result = transition(match)
                if result.get("state") == "missing_backend":
                    retry_at = now + 30
                elif result.get("state") in ("busy", "offline", "dongle", "timeout", "effects_offline"):
                    retry_at = now + 5
                else:
                    last_transition = fingerprint
                previous = applied
                applied = result.get("automatic")
                notices.transition(result, match, previous, settings)
                if settings["history"]:
                    if result["ok"] and (applied or previous or result.get("changed")):
                        history(base, runtime, read, save, event=dict(
                            kind="applied" if applied else "restored", profile=applied or previous,
                            rule=match["rule"] if match else "", app=match["app"] if match else "",
                            fields=result.get("changed", [])))
                    elif not result["ok"] and result.get("state") != "busy":
                        history(base, runtime, read, save, event=dict(
                            kind="failed", profile=match["profile"] if match else previous,
                            rule=match["rule"] if match else "", app=match["app"] if match else "",
                            code=result.get("state", "command")))
                automation_error = "" if result["ok"] else result.get("detail", result.get("state", ""))
                automation_report = result.get("report", {}) if not result["ok"] else {}
            elif not match and not journal:
                notices.failed.clear()
                last_transition = fingerprint
                applied = None
                automation_error = pause_state.get("detail", "")
                automation_report = {}
            elif journal and not paused and now >= verify_at:
                verify_at = now + 15
                checked = dispatch({"op": "context_automatic", "verifyOnly": True})
                if checked.get("state") == "changed":
                    automation_error = checked["detail"]
                    automation_report = {}
                    notices.transition(checked, None, applied, settings)
                    applied = None
            report = dict(running=settings["enabled"], applying=settings["apply"], paused=paused, candidate=stability.candidate,
                          pausedApp=pause_state.get("app", ""), kwinReady=ready,
                          manual=pause_state.get("manual", False), automatic=applied, automationError=automation_error,
                          suggestion=stability.active, missing=unavailable, automationReport=automation_report,
                          signals=[dict(kind=kind, app=app) for kind, app in sorted(current_signals)])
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
        if window_observer is not None:
            window_observer.close()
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
