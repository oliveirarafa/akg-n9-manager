#!/usr/bin/python3
"""Session helper. The widget passes a single hex-encoded UTF-8 JSON request."""
import fcntl
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote, urlsplit

import app_audio
import audio_diagnostics
import context_automation
import browser_context
import context_detector
import context_monitor
import environment_backup
import shortcuts
import system_audio

DATA = Path(__file__).resolve().parent
if not (DATA / "catalog.json").exists():
    DATA = DATA.parent / "package/contents/data"
CATALOG = json.loads((DATA / "catalog.json").read_text())
PREFERENCES = json.loads((DATA / "preferences.json").read_text())
BUILTIN_PROFILES = json.loads((DATA / "profiles.json").read_text())
BASE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "akg-n9-manager"
RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"]) / "akg-n9-manager" if os.environ.get("XDG_RUNTIME_DIR") else BASE / "runtime"


class Failure(Exception):
    def __init__(self, code, detail="", result=None):
        super().__init__(detail)
        self.code = code
        self.result = result or {}


def integer(value, limits=None):
    if type(value) is not int or (limits and not limits[0] <= value <= limits[1]):
        raise ValueError("integer outside supported range")
    return value


def toggle(value):
    if type(value) is bool:
        return int(value)
    return integer(value, (0, 1))


def normalized(key, value):
    spec = CATALOG[key]
    kind = spec["kind"]
    if kind == "toggle":
        return toggle(value)
    if kind == "number":
        return integer(value, spec.get("limits"))
    if kind == "pair":
        field = spec["field"]
        if not isinstance(value, dict) or "on" not in value or field not in value:
            raise ValueError("incomplete setting")
        return {"on": toggle(value["on"]), field: normalized_option(spec, value[field])}
    return normalized_option(spec, value)


def normalized_option(spec, value):
    if "options" not in spec:
        return integer(value, spec["limits"])
    for option in spec["options"]:
        allowed = option["value"]
        if type(value) is type(allowed) and value == allowed:
            return value
    raise ValueError("unknown option")


def status(data):
    if not isinstance(data, dict) or any(type(data.get(k)) is not bool for k in ("dongle", "headset")):
        raise Failure("incompatible", "Invalid status envelope")
    if not data["dongle"]:
        raise Failure("dongle")
    if not data["headset"]:
        raise Failure("offline")
    settings = data.get("settings") or {}
    if not isinstance(settings, dict):
        raise Failure("incompatible", "Invalid settings map")
    raw = dict(settings, battery=data.get("battery"), mode=data.get("mode"))
    values, quality = {}, {}
    for key in CATALOG:
        try:
            if raw.get(key) is None:
                quality[key] = "missing"
            else:
                values[key] = normalized(key, raw[key])
                quality[key] = "confirmed"
        except ValueError:
            quality[key] = "unknown"
    return dict(values=values, quality=quality, updated=time.time(), raw=data)


def arguments(key, value):
    spec = CATALOG[key]
    if spec.get("readonly"):
        raise ValueError("read-only setting")
    value = normalized(key, value)
    if key == "mode":
        return ["mode", value]
    if key == "source":
        return ["source", ("bt", "dongle", "aux")[value]]
    tail = [str(value)]
    if spec["kind"] == "pair":
        tail = ["on" if value["on"] else "off", str(value[spec["field"]])]
    if key == "hires":
        tail.append("-y")
    return ["set", key, *tail]


def read(path, default=None):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def save(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
            out.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def local_file(url):
    parts = urlsplit(url)
    if parts.scheme != "file" or parts.netloc or not parts.path.startswith("/"):
        raise ValueError("local file URL required")
    return Path(unquote(parts.path))


def load_file(url):
    path = local_file(url)
    if not path.is_file():
        raise ValueError("regular file required")
    with path.open("rb") as source:
        payload = source.read(262145)
    if len(payload) > 262144:
        raise ValueError("file too large")
    return json.loads(payload)


def preferences(settings):
    if not isinstance(settings, dict):
        raise ValueError("invalid preferences map")
    output = {}
    for key, value in settings.items():
        spec = PREFERENCES.get(key)
        if spec is None:
            raise ValueError("unsupported preference")
        if spec["type"] == "Int":
            output[key] = integer(value, spec["limits"])
        elif spec["type"] == "Bool" and type(value) is bool:
            output[key] = value
        elif spec["type"] == "String" and value in spec["options"]:
            output[key] = value
        else:
            raise ValueError("invalid preference")
    return output


def executable(request):
    custom = request.get("executable")
    if custom:
        if not isinstance(custom, str) or not os.path.isabs(custom) or not os.access(custom, os.X_OK) or not os.path.isfile(custom):
            raise Failure("missing_backend", "O executável selecionado do N9Ctrl está indisponível.")
        return custom
    found = shutil.which("n9ctrl", path=os.pathsep.join((os.environ.get("PATH", ""), "/usr/local/bin", str(Path.home() / ".local/bin"))))
    if not found:
        raise Failure("missing_backend")
    return found


def classify(stderr):
    lower = stderr.lower()
    if "permission" in lower and ("denied" in lower or "operation not permitted" in lower):
        return "permission"
    if "dongle not found" in lower:
        paths = Path("/sys/class/hidraw").glob("hidraw*/device/uevent")
        for path in paths:
            try:
                if ":00000ECB:000020D9" in path.read_text().upper():
                    if not os.access("/dev/" + path.parent.parent.name, os.R_OK | os.W_OK):
                        return "permission"
            except OSError:
                continue
        return "dongle"
    if "did not respond" in lower:
        return "offline"
    if "unknown command" in lower or "unknown flag" in lower:
        return "incompatible"
    return "command"


class Backend:
    def __init__(self, request):
        self.request = request
        self.demo = request.get("demo", False)
        self.cache = RUNTIME / ("demo-cache.json" if self.demo else "cache.json")
        self.saved = BASE / ("demo" if self.demo else "device")
        self.demo_state = RUNTIME / "demo-state.json"
        self.last = {}
        self.identity = request.get("scenario", "normal") if self.demo else request.get("executable") or "auto"

    def run(self, args, timeout=24):
        if self.demo:
            return self.simulate(args)
        try:
            result = subprocess.run([executable(self.request), *args], stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, errors="replace", timeout=timeout,
                                    env=dict(os.environ, LC_ALL="C"))
        except subprocess.TimeoutExpired as error:
            self.last = dict(args=args, exit=None, stdout=str(error.stdout or ""), stderr=str(error.stderr or ""))
            raise Failure("timeout", "", self.last) from error
        self.last = dict(args=args, exit=result.returncode, stdout=result.stdout[:12000], stderr=result.stderr[:12000])
        if result.returncode:
            raise Failure(classify(result.stderr), result.stderr.strip(), self.last)
        return result.stdout

    def simulate(self, args):
        scenario = self.request.get("scenario", "normal")
        failures = {"offline", "dongle", "permission", "timeout", "reconnecting"}
        if scenario in failures:
            raise Failure(scenario, scenario)
        if scenario == "invalid" and args[0] == "status":
            return "{"
        state = read(self.demo_state, read(DATA / "demo.json"))
        if args == ["source", "--help"]:
            return "source [bt|dongle|aux]"
        if args[0] == "battery":
            return f'{state["battery"]}%'
        if args[0] == "status":
            state["battery"] = max(4, 100 - int(time.monotonic() / 10) % 97)
            save(self.demo_state, state)
            if scenario == "incomplete":
                state["settings"].pop("anc_adapt", None)
                state["settings"]["source"] = 42
            return json.dumps(state)
        if args[0] == "export":
            return json.dumps(dict(device=state["device"], mode=state["mode"], settings=state["settings"]))
        if args[:2] == ["import", "--dry-run"]:
            return "[demo] " + Path(args[-1]).read_text()
        if scenario == "rejected" or (scenario == "partial" and args[:2] == ["set", "anc_adapt"]):
            raise Failure("command", "Simulated refusal")
        if args[0] == "mode":
            state["mode"] = args[1]
        elif args[0] == "source":
            state["settings"]["source"] = ("bt", "dongle", "aux").index(args[1])
        else:
            key, raw = args[1:3]
            spec = CATALOG[key]
            if spec["kind"] == "pair":
                value = {"on": int(raw == "on"), spec["field"]: int(args[3])}
            else:
                value = int(raw)
            state["settings"][key] = value
        save(self.demo_state, state)
        return ""

    def refresh(self):
        try:
            result = status(json.loads(self.run(["status", "--json"])))
        except json.JSONDecodeError as error:
            raise Failure("incompatible", str(error), self.last) from error
        result.update(ok=True, state="connected", full=result["updated"],
                      attempt=time.time(), identity=self.identity)
        save(self.cache, result)
        return result

    def poll(self, cached):
        now = time.time()
        delay = integer(self.request.get("interval", 10), (5, 600))
        full_delay = integer(self.request.get("fullInterval", 60), (15, 900))
        retry_pending = cached.get("attempt", 0) + max(delay, cached.get("backoff", 0)) > now
        if not self.request.get("force") and retry_pending:
            dongle_returned = not self.demo and cached.get("state") == "dongle" and audio_diagnostics.hid_access()["accessible"]
            if not dongle_returned:
                return cached
        if (cached.get("state") == "connected" and not self.request.get("full")
                and not self.request.get("force") and now - cached.get("full", 0) < full_delay):
            raw = self.run(["battery"]).strip()
            if not re.fullmatch(r"(?:100|[0-9]{1,2})%", raw):
                raise Failure("incompatible", raw, self.last)
            cached["values"]["battery"] = int(raw[:-1])
            cached["quality"]["battery"] = "confirmed"
            cached.update(attempt=now)
            save(self.cache, cached)
            return cached
        return self.refresh()

    def reconnect(self, target):
        save(self.cache, dict(state="reconnecting", ok=True, attempt=time.time()))
        deadline = time.monotonic() + 50
        while time.monotonic() < deadline:
            time.sleep(1 if self.demo else 2)
            try:
                result = self.refresh()
                if result["values"].get("hires") == target:
                    return result
            except Failure:
                pass
            save(self.cache, dict(state="reconnecting", ok=True, attempt=time.time()))
        raise Failure("reconnecting", "Hi-Res readback pending")

    def changes(self, raw, profile=False):
        if not isinstance(raw, dict):
            raise ValueError("settings object required")
        result = {}
        for key, value in raw.items():
            spec = CATALOG.get(key)
            if not spec or spec.get("readonly") or (profile and key == "source"):
                raise ValueError(f"unsupported setting: {key}")
            if key == "audio3d" and value == {"on": 0} and profile:
                result[key] = value
            else:
                result[key] = normalized(key, value)
        return result

    def backup(self):
        data = json.loads(self.run(["export"]))
        folder = self.saved / "backups"
        save(folder / f"{time.time_ns()}.json", data)
        retain = integer(self.request.get("retention", 10), (1, 100))
        for old in sorted(folder.glob("*.json"), reverse=True)[retain:]:
            old.unlink()
        return data

    def candidate(self, before, wanted):
        current = before["values"]
        wanted = dict(wanted)
        if wanted.get("audio3d") == {"on": 0} and "audio3d" in current:
            wanted["audio3d"] = dict(current["audio3d"], on=0)
        return {k: v for k, v in wanted.items() if current.get(k) != v}

    def apply(self, before, wanted, bulk):
        current = dict(before["values"])
        initial_mode = current.get("mode")
        changes = self.candidate(before, wanted)
        target_mode = changes.get("mode", current.get("mode"))
        for key, value in changes.items():
            spec = CATALOG[key]
            if key not in current:
                raise Failure("unsupported", key)
            if spec.get("confirm") and self.request.get("confirmed") is not True:
                raise Failure("confirmation", key)
            if spec.get("experimental") and self.request.get("experimental") is not True:
                raise Failure("restricted", key)
            if key == "smart_talk" and current.get("source") != 0 and self.request.get("smart") is not True:
                raise Failure("restricted", key)
            if spec.get("requires_standard") and self.request.get("combination") is not True:
                enabled = value["on"] if isinstance(value, dict) else value
                if enabled and (changes.get("hires", current.get("hires")) != 0):
                    raise Failure("restricted", key)
            if spec.get("mode") and (not target_mode or (not bulk and target_mode != spec["mode"])):
                raise Failure("restricted", key)
        if not changes:
            return dict(before, report=dict(applied=[], failed=[], pending=[]))
        if "source" in changes and "[bt|dongle|aux]" not in self.run(["source", "--help"], timeout=5):
            raise Failure("unsupported", "source")
        if bulk:
            self.backup()
        applied, failed, pending = [], [], list(changes)
        order = list(changes)
        order.sort(key=lambda k: (-1 if k == "hires" and changes[k] == 0 else
                                  3 if k in ("hires", "source") else
                                  2 if k == "mode" else 1 if CATALOG[k].get("mode") else 0))
        result = before
        error_code = ""
        detail = ""
        for key in order:
            value = changes[key]
            spec = CATALOG[key]
            try:
                if spec.get("mode") and current.get("mode") != spec["mode"]:
                    self.run(arguments("mode", spec["mode"]))
                    current["mode"] = spec["mode"]
                self.run(arguments(key, value))
                if key == "hires":
                    result = self.reconnect(value)
                    current = dict(result["values"])
                else:
                    current[key] = value
                applied.append(key)
            except (Failure, ValueError) as error:
                failed.append(key)
                error_code = getattr(error, "code", "command")
                detail = str(error)
                break
            finally:
                pending.remove(key)
        restore_mode = initial_mode if failed else target_mode
        if (current.get("mode") != restore_mode and restore_mode in ("anc", "ambient", "off")
                and error_code != "reconnecting"):
            try:
                self.run(arguments("mode", restore_mode))
            except Failure as error:
                failed.append("mode")
                error_code, detail = error.code, str(error)
        if error_code != "reconnecting":
            try:
                result = self.refresh()
            except Failure as error:
                result = dict(before, state=error.code, detail=str(error))
                error_code = error.code
        else:
            result = dict(before, state="reconnecting")
        for key in applied[:]:
            if result["state"] != "connected" or result["values"].get(key) != changes[key]:
                applied.remove(key)
                failed.append(key)
        report = dict(applied=applied, failed=list(dict.fromkeys(failed)), pending=pending,
                      previous={k: before["values"][k] for k in changes}, error=error_code, detail=detail)
        result = dict(result, ok=not (failed or pending or error_code), report=report, diagnostic=self.last)
        if result.get("state") != "connected":
            result["quality"] = {key: "stale" for key in before["values"]}
        return result

    def profiles(self, request):
        path = self.saved / "profiles.json"
        entries = read(path, dict(version=1, profiles=[]))
        op = request["op"]
        if op == "profiles":
            return entries
        if op == "profiles_export":
            save(local_file(request["file"]), entries)
        elif op == "profiles_save":
            items = request["profiles"]
            entries = self.validate_profiles(dict(version=1, profiles=items))
            save(path, entries)
        elif op == "profiles_import":
            other = self.validate_profiles(load_file(request["file"]))
            merged = {profile["id"]: profile for profile in entries["profiles"]}
            merged.update({profile["id"]: profile for profile in other["profiles"]})
            entries = self.validate_profiles(dict(version=1, profiles=list(merged.values())))
            save(path, entries)
        return entries

    def validate_profiles(self, data):
        if not isinstance(data, dict):
            raise ValueError("invalid profile container")
        items = data.get("profiles")
        if type(data.get("version")) is not int or data["version"] != 1 or not isinstance(items, list) or len(items) > 100:
            raise ValueError("unsupported profile schema")
        seen = set()
        for profile in items:
            if not isinstance(profile, dict):
                raise ValueError("invalid profile")
            for key in ("id", "name", "icon"):
                if not isinstance(profile.get(key), str) or not 0 < len(profile[key]) <= 100:
                    raise ValueError("invalid profile metadata")
            if profile["id"] in seen or type(profile.get("favorite")) is not bool:
                raise ValueError("invalid profile metadata")
            seen.add(profile["id"])
            profile["changes"] = self.changes(profile.get("changes"), profile=True)
            if "effects" in profile:
                profile["effects"] = system_audio.profile_effects(profile["effects"])
        return dict(version=1, profiles=items)

    def same_precondition(self, before, diff):
        expected = self.request.get("old")
        return expected is None or (isinstance(expected, dict) and all(
            before["values"].get(key) == expected.get(key) for key in diff
        ))

    def start_context_monitor(self):
        subprocess.Popen([sys.executable, str(Path(__file__).with_name("context_monitor.py")),
                          str(self.saved), str(RUNTIME)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def shortcut(self):
        action = self.request.get("action")
        if not isinstance(action, str) or action not in shortcuts.ACTIONS:
            raise ValueError("Atalho desconhecido")
        config = self.saved / "context-monitor.json"
        settings = context_monitor.validate_settings(read(config, context_monitor.DEFAULT_SETTINGS))
        if action == "automation-toggle":
            if not settings["enabled"]:
                raise Failure("restricted", "Habilite a observação contínua no widget primeiro.")
            settings["apply"] = not settings["apply"]
            save(config, settings)
            monitor = read(RUNTIME / "context-status.json", {})
            if time.time() - monitor.get("updated", 0) >= 10:
                self.start_context_monitor()
            message = ("Aplicação de regras autorizadas habilitada." if settings["apply"]
                       else "Aplicação automática suspensa. O observador pode restaurar os ajustes anteriores.")
            return dict(ok=True, shortcutMessage=message)
        if action == "mic-mute":
            result = system_operation(dict(op="system_mute", direction="input", value=True))
            if result.get("audio", {}).get("input", {}).get("muted") is not True:
                raise Failure("command", "O sistema não confirmou o microfone padrão em mudo.")
            return dict(ok=True, shortcutMessage="Microfone padrão silenciado.")
        if action == "effects-bypass":
            bypass = system_audio.effects_status().get("bypass")
            if type(bypass) is not bool:
                raise Failure("effects_offline", "O servidor local do EasyEffects está indisponível.")
            if settings["apply"]:
                self.pin_manual()
            result = system_operation(dict(op="system_bypass", value=not bypass))
            if not result["ok"]:
                raise Failure("command", "O EasyEffects não confirmou o bypass.")
            return dict(ok=True, shortcutMessage="Bypass desativado." if bypass else "Bypass ativado.")
        if action == "battery":
            battery = self.run(["battery"]).strip()
            if not re.fullmatch(r"(?:100|[0-9]{1,2})%", battery):
                raise Failure("incompatible", "A leitura de bateria está indisponível.")
            return dict(ok=True, shortcutMessage=f"Bateria do AKG N9 Hybrid: {battery}")

        before = self.refresh()
        current = before["values"].get("mode")
        cycle = {"anc": "ambient", "ambient": "off", "off": "anc"}
        if current not in cycle:
            raise Failure("unsupported", "O modo de ruído atual não pôde ser confirmado.")
        desired = cycle[current] if action == "cycle-noise" else action
        if settings["apply"]:
            self.pin_manual()
        result = self.apply(before, {"mode": desired}, bulk=False)
        if not result["ok"]:
            raise Failure("command", "O fone não confirmou a mudança de modo.")
        label = {"anc": "ANC", "ambient": "Ambiente", "off": "Desativado"}
        return dict(ok=True, shortcutMessage=f"Modo de ruído: {label[desired]}")

    def shortcut_profile(self, cached):
        request = self.request
        profile_id = shortcuts.PROFILE_ACTIONS.get(request.get("action"))
        if not profile_id:
            raise ValueError("Atalho de perfil desconhecido")
        stored = self.profiles({"op": "profiles"})["profiles"]
        chosen = next((profile for profile in [*stored, *BUILTIN_PROFILES] if profile["id"] == profile_id), None)
        if chosen is None:
            raise Failure("unsupported", "O perfil deste atalho não está disponível.")
        profile, = self.validate_profiles(dict(version=1, profiles=[dict(chosen)]))["profiles"]
        changes = profile["changes"]
        if any(CATALOG[key].get("reboot") or CATALOG[key].get("experimental") for key in changes) or changes.get("safesound") == 0:
            raise Failure("restricted", "Esse perfil contém ajustes que precisam ser aplicados pelo widget.")
        effects = profile.get("effects", {})
        options = dict(executable=self.request["executable"], changes=changes, effects=effects, profile=profile)
        if request["op"] == "shortcut_profile_preview":
            result = Backend(dict(options, op="preview")).work(cached)
            if result["before"].get("hires") != 0:
                for key, value in result["diff"].items():
                    enabled = value["on"] if isinstance(value, dict) else value
                    if CATALOG[key].get("requires_standard") and enabled:
                        raise Failure("restricted", "O perfil exige ajustes incompatíveis com o estado atual do Hi-Res.")
            return dict(result, profile=profile, backend=self.identity)
        preview = request.get("preview", {})
        if request.get("confirmed") is not True or preview.get("profile") != profile or preview.get("backend") != self.identity:
            raise Failure("changed", "O perfil ou o executável mudou. Abra a prévia novamente.")
        result = Backend(dict(options, op="apply", confirmed=True, expected=preview["diff"],
                              old=preview["before"], expectedEffects=preview["effectDiff"],
                              oldEffects=preview["effectBefore"], shortcut_apply=True)).work(cached)
        if result["ok"]:
            return dict(result, shortcutMessage="Perfil aplicado: " + profile.get("pt", profile["name"]))
        report = result["report"]
        pending = []
        for key, label in (("applied", "Confirmados"), ("failed", "Falharam"), ("pending", "Pendentes")):
            if report[key]:
                pending.append(label + " · " + ", ".join(CATALOG.get(item, {}).get("label", item) for item in report[key]))
        return dict(result, detail="\n".join(pending) or "O perfil não pôde ser confirmado.")

    def record_panel_profile(self, result, wanted, effects):
        profile = self.request.get("profile")
        if self.demo or not result["ok"] or not isinstance(profile, dict):
            return
        name, identifier = profile.get("name"), profile.get("id")
        if not all(isinstance(value, str) and 0 < len(value) <= 100 for value in (identifier, name)):
            return
        localized = profile.get("pt")
        save(RUNTIME / "panel-profile.json", dict(
            id=identifier, name=name, pt=localized if isinstance(localized, str) and len(localized) <= 100 else name,
            identity=self.identity, values={key: result["values"][key] for key in wanted},
            effects={key: value for key, value in effects.items() if key != "eq_condition"}))

    def panel_state(self, snapshot):
        if self.demo:
            return {}
        panel = {}
        monitor = read(RUNTIME / "context-status.json", {})
        if monitor.get("running") and 0 <= time.time() - monitor.get("updated", 0) < 10:
            panel["automation"] = "paused" if monitor.get("paused") else "active" if monitor.get("applying") else "observing"
            if snapshot.get("state") == "connected" and (profile_id := monitor.get("automatic")):
                stored = self.profiles({"op": "profiles"})["profiles"]
                profile = next((profile for profile in [*stored, *BUILTIN_PROFILES] if profile["id"] == profile_id), {})
                panel["profile"] = dict(id=profile_id, name=profile.get("name", profile_id), pt=profile.get("pt"))
                match = monitor.get("suggestion") or {}
                panel["reason"] = match.get("rule", "")
                panel["app"] = match.get("app", "")
                journal = read(RUNTIME / "context-automatic.json", {})
                if preset := journal.get("effects", {}).get("expected", {}).get("output"):
                    panel["preset"] = preset
        marker = RUNTIME / "panel-profile.json"
        manual = read(marker, {})
        if "profile" not in panel and manual.get("identity") == self.identity and snapshot.get("state") == "connected":
            observed = snapshot.get("values", {})
            expected = manual["values"]
            if any(key in observed and observed[key] != value for key, value in expected.items()):
                marker.unlink(missing_ok=True)
            elif expected.keys() <= observed.keys():
                effects = manual["effects"]
                current = system_audio.effects_status(include_presets=False) if effects and self.request.get("panelProfile") is True else {}
                if effects and any(key in current and current[key] != value for key, value in effects.items()):
                    marker.unlink(missing_ok=True)
                elif not effects or effects.keys() <= current.keys():
                    panel["profile"] = {key: manual[key] for key in ("id", "name", "pt")}
                    if current.get("output"):
                        panel["preset"] = current["output"]
        if self.request.get("panelMic") is True:
            try:
                panel["micMuted"] = system_audio.volume("input").get("muted")
            except (OSError, subprocess.SubprocessError):
                pass
        return panel

    def automatic_external_change(self, component):
        detail = f"O estado {component} mudou fora da automação. Revise os ajustes e selecione Retomar agora."
        self.pin_manual(detail)
        return dict(ok=False, state="changed", detail=detail)

    def automatic_transition(self, cached):
        req = self.request
        config = context_monitor.validate_settings(
            read(self.saved / "context-monitor.json", context_monitor.DEFAULT_SETTINGS))
        journal_path = RUNTIME / "context-automatic.json"
        journal = read(journal_path, {})
        pause = read(RUNTIME / "context-pause.json", {})
        match = req.get("match")
        effect_journal = journal.get("effects", {})
        desired = {}
        desired_effects = {}
        if req.get("verifyOnly"):
            if cached.get("state") == "connected":
                values = {key: value for key, value in cached.get("values", {}).items()
                          if cached.get("quality", {}).get(key) == "confirmed"}
                if context_automation.externally_changed(values, journal):
                    return self.automatic_external_change("do fone")
            if effect_journal and context_automation.externally_changed(system_audio.effects_status(), effect_journal):
                return self.automatic_external_change("do EasyEffects")
            return dict(ok=True)
        if match and config["enabled"] and config["apply"] and not context_automation.paused(pause):
            rules = context_detector.validate_rules(
                read(self.saved / "context-rules.json", context_detector.DEFAULT_RULES))
            index = integer(match.get("ruleIndex"), (0, len(rules) - 1))
            rule = rules[index]
            if rule != req.get("expectedRule") or rule["profile"] != match.get("profile") or rule["name"] != match.get("rule"):
                raise Failure("changed", "A regra mudou durante a observação")
            desired = self.changes(context_automation.approved(rule.get("automatic", {})), profile=True)
            desired_effects = system_audio.profile_effects(rule.get("automaticEffects", {}))
        if not desired and not desired_effects and not journal:
            return dict(ok=True, automatic=None)

        needs_headset = desired or journal.get("previous") or desired_effects.get("eq_condition")
        before = self.refresh() if needs_headset else {"values": {}}
        if context_automation.externally_changed(before["values"], journal):
            return self.automatic_external_change("do fone")
        try:
            wanted, pending, final = context_automation.plan(before["values"], journal, desired)
            if desired_effects or effect_journal:
                effects_current = system_audio.effects_status()
                if not effects_current:
                    raise Failure("effects_offline", "O servidor local do EasyEffects está indisponível.")
                if context_automation.externally_changed(effects_current, effect_journal):
                    return self.automatic_external_change("do EasyEffects")
                effect_wanted, effect_pending, effect_final = context_automation.plan_effects(
                    effects_current, effect_journal, desired_effects,
                    wanted.get("mode", before["values"].get("mode")))
            else:
                effect_wanted, effect_pending, effect_final = {}, {}, {}
        except ValueError as error:
            raise Failure("changed", str(error)) from error

        applied = []
        order = sorted(effect_wanted, key=lambda key: 0 if key == "bypass" and effect_wanted[key]
                       else 2 if key == "bypass" else 1)

        def apply_effects(headset_journal):
            save(journal_path, dict(headset_journal, effects=effect_pending))
            for index, key in enumerate(order):
                try:
                    result = system_audio.operate(dict(
                        op="system_bypass" if key == "bypass" else "system_preset",
                        direction=key, value=effect_wanted[key], eq_condition=desired_effects.get("eq_condition")))
                    if not result["ok"]:
                        raise ValueError(result.get("detail", "EasyEffects não confirmou a alteração"))
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    raise Failure("command", f"EasyEffects · {key}: {error}", dict(
                        applied=applied, failed=[f"EasyEffects · {key}"],
                        pending=[f"EasyEffects · {item}" for item in order[index + 1:]])) from error
                applied.append(f"EasyEffects · {key}")

        effects_first = ("mode" in wanted and wanted["mode"] != "anc" and
                         bool(effect_wanted) and effect_pending["observed"].get("output", "")
                         .startswith("AKG N9 Hybrid - AutoEq ANC"))
        if effects_first:
            try:
                apply_effects({key: value for key, value in journal.items() if key != "effects"})
            except Failure as error:
                error.result["pending"].extend(wanted)
                return dict(ok=False, state=error.code, detail=str(error), report=error.result)
            effect_journal = effect_final

        if wanted:
            save(journal_path, dict(pending, effects=effect_journal))
            result = self.apply(before, wanted, True)
            if not result["ok"]:
                result["report"]["applied"] = applied + result["report"]["applied"]
                if not effects_first:
                    result["report"]["pending"].extend(f"EasyEffects · {item}" for item in order)
                return dict(ok=False, state="command", automatic=None, report=result["report"],
                            detail="Parte dos ajustes do fone não foi confirmada. O estado anterior foi registrado.")
            applied.extend(result["report"]["applied"])
        if effect_wanted and not effects_first:
            try:
                apply_effects(final)
            except Failure as error:
                return dict(ok=False, state=error.code, detail=str(error), report=error.result)
        if final["expected"] or effect_final.get("expected"):
            save(journal_path, dict(final, effects=effect_final) if effect_final.get("expected") else final)
        else:
            journal_path.unlink(missing_ok=True)
        return dict(ok=True, automatic=match["profile"] if desired or desired_effects else None, changed=applied)

    def pin_manual(self, detail=""):
        old = read(RUNTIME / "context-pause.json", {})
        save(RUNTIME / "context-pause.json", {"manual": True, "detail": detail})
        settings = read(self.saved / "context-monitor.json", {})
        if old.get("manual") is not True and settings.get("history") is True:
            context_monitor.history(self.saved, RUNTIME, read, save,
                                    event=dict(kind="manual", reason="external" if detail else "manual"))
        (RUNTIME / "context-automatic.json").unlink(missing_ok=True)

    def environment(self):
        req = self.request
        if self.demo:
            raise Failure("restricted", "O backup do ambiente usa apenas dados físicos")
        operation = req["op"]
        effects = preset_install_root()
        validation = dict(profiles=self.validate_profiles, rules=context_detector.validate_rules,
                          observation=context_monitor.validate_settings, presetFavorites=environment_backup.validate_favorites)
        path = local_file(req["file"])
        if operation == "environment_export":
            archive, omitted = environment_backup.export(self.saved, effects, validation, preferences(req.get("settings", {})))
            environment_backup.write_new(path, archive)
            return dict(ok=True, environmentExport=dict(presets=len(archive["presets"]), omitted=omitted))
        entries, preview, portable = environment_backup.restoration(
            self.saved, effects, environment_backup.load(path), validation, preferences)
        if operation == "environment_preview":
            return dict(ok=True, environmentPreview=preview)
        if req.get("confirmed") is not True or preview["fingerprint"] != req.get("expected"):
            raise Failure("changed", "Revise a prévia da restauração")
        result = environment_backup.restore(entries, preview)
        response = dict(ok=not result["failed"], environmentRestore=result)
        if req.get("restorePreferences") is True and not result["failed"]:
            response["preferences"] = portable
        return response

    def work(self, cached):
        req = self.request
        op = req["op"]
        if op in ("environment_export", "environment_preview", "environment_restore"):
            return self.environment()
        if op == "catalog":
            return dict(ok=True, catalog=CATALOG, preferenceKeys=list(PREFERENCES), builtInProfiles=BUILTIN_PROFILES)
        if op in ("context_history", "context_history_clear", "context_history_settings"):
            if self.demo:
                return dict(ok=True, contextHistory=[], historyEnabled=False, historyRetention=14)
            config = self.saved / "context-monitor.json"
            updated = context_monitor.validate_settings(read(config, context_monitor.DEFAULT_SETTINGS))
            if op == "context_history_settings":
                updated = context_monitor.validate_settings(dict(updated, history=req["enabled"],
                                                                  retention=req["retention"]))
                save(config, updated)
            entries = context_monitor.history(self.saved, RUNTIME, read, save,
                                               clear=op == "context_history_clear")
            return dict(ok=True, contextHistory=entries, historyEnabled=updated["history"],
                        historyRetention=updated["retention"])
        if op in ("shortcut_profile_preview", "shortcut_profile_apply") and not self.demo:
            return self.shortcut_profile(cached)
        if op == "shortcut" and not self.demo:
            return self.shortcut()
        if op == "context_automatic" and not self.demo:
            return self.automatic_transition(cached)
        if op == "context_monitor_resume_closed" and not self.demo:
            pause = RUNTIME / "context-pause.json"
            current = read(pause, {})
            if current.get("app") and current == req.get("expected"):
                current = {}
                save(pause, current)
            return dict(ok=True, pause=current)
        if op in ("context_monitor_status", "context_monitor_config", "context_monitor_pause"):
            if self.demo:
                return dict(ok=True, monitor=dict(settings=context_monitor.DEFAULT_SETTINGS, running=False))
            config = self.saved / "context-monitor.json"
            pause = RUNTIME / "context-pause.json"
            if op == "context_monitor_config":
                changes = req.get("settings")
                if not isinstance(changes, dict) or set(changes) - {"enabled", "apply", "kwin", "activation", "release", "hold",
                                                                     "notify_applied", "notify_restored", "notify_failed"}:
                    raise ValueError("Configuração de monitoramento inválida")
                current = context_monitor.validate_settings(read(config, context_monitor.DEFAULT_SETTINGS))
                preferred = req.get("executable") or ""
                if preferred != current["executable"] and (RUNTIME / "context-automatic.json").exists():
                    raise Failure("changed", "Suspenda a automação e aguarde a restauração antes de trocar o N9Ctrl.")
                save(config, context_monitor.validate_settings(dict(current, **changes, executable=preferred)))
            if op == "context_monitor_pause":
                duration = req.get("duration")
                if duration == "manual":
                    self.pin_manual()
                elif duration == "app":
                    state = read(RUNTIME / "context-status.json", {})
                    settings = context_monitor.validate_settings(read(config, context_monitor.DEFAULT_SETTINGS))
                    app = req.get("app")
                    observed = any(item.get("kind") == "open" and item.get("app") == app
                                   for item in state.get("signals", []))
                    if (not settings["enabled"] or not settings["kwin"] or not state.get("kwinReady")
                            or not 0 <= time.time() - state.get("updated", 0) < 10 or not observed):
                        raise Failure("changed", "O KWin não confirma que esse aplicativo está aberto.")
                    save(pause, {"app": app, "started": time.time()})
                elif duration == "session":
                    save(pause, {"session": True})
                elif type(duration) is int and duration in (0, 15, 30, 60):
                    save(pause, {"until": time.time() + duration * 60 if duration else 0})
                else:
                    raise ValueError("Suspensão inválida")
            settings = context_monitor.validate_settings(read(config, context_monitor.DEFAULT_SETTINGS))
            state = read(RUNTIME / "context-status.json", {})
            fresh = time.time() - state.get("updated", 0) < 10
            has_recovery = (RUNTIME / "context-automatic.json").exists()
            if (settings["enabled"] or has_recovery) and (not fresh or op == "context_monitor_config"):
                self.start_context_monitor()
            return dict(ok=True, monitor=dict(state if fresh else {}, settings=settings,
                                              backendMismatch=(req.get("executable") or "") != settings["executable"],
                                              running=fresh and settings["enabled"]))
        if op in ("context_rules", "context_save", "context_simulate"):
            path = self.saved / "context-rules.json"
            if op == "context_save":
                previous = context_detector.validate_rules(read(path, context_detector.DEFAULT_RULES))
                if req.get("expectedRules") != previous:
                    raise Failure("changed", "Recarregue as regras antes de salvar")
                rules = context_detector.validate_rules(req.get("rules"))
                save(path, rules)
                return dict(ok=True, rules=rules)
            rules = context_detector.validate_rules(read(path, context_detector.DEFAULT_RULES))
            if op == "context_rules":
                return dict(ok=True, rules=rules)
            signals, missing = ({("playback", "rpcs3"), ("mpris", "spotify")}, []) if self.demo else context_detector.signals_now()
            if not self.demo:
                signals.update(browser_context.signals_now())
                observation = read(RUNTIME / "context-status.json", {})
                if time.time() - observation.get("updated", 0) < 10:
                    signals.update((item["kind"], item["app"]) for item in observation.get("signals", [])
                                   if item["kind"] in context_detector.WINDOW_SIGNALS)
                    if "KWin" in observation.get("missing", []):
                        missing.append("KWin")
            return dict(ok=True, suggestion=context_detector.choose(
                            rules, signals, battery=context_detector.fresh_battery(cached)),
                        signals=[dict(kind=kind, app=app) for kind, app in sorted(signals)], missing=missing)
        if op.startswith("profiles") and op in {"profiles", "profiles_export", "profiles_import", "profiles_save"}:
            return dict(ok=True, **self.profiles(req))
        if op == "preferences_export":
            save(local_file(req["file"]), dict(type="akg-n9-manager-preferences", version=1,
                                              settings=preferences(req.get("settings"))))
            return dict(ok=True)
        if op == "preferences_import":
            data = load_file(req["file"])
            if (not isinstance(data, dict) or data.get("type") != "akg-n9-manager-preferences"
                    or type(data.get("version")) is not int or data["version"] != 1):
                raise ValueError("unsupported preferences schema")
            return dict(ok=True, preferences=preferences(data.get("settings")))
        if op == "identify":
            if self.demo:
                return dict(ok=True, identification="Demo")
            path = executable(req)
            metadata = ""
            go = shutil.which("go")
            if go:
                result = subprocess.run([go, "version", "-m", path], capture_output=True,
                                        text=True, errors="replace", timeout=4)
                metadata = "\n".join(result.stdout.splitlines()[:3]) if not result.returncode else ""
            return dict(ok=True, identification=metadata or path)
        if op == "poll":
            return self.poll(cached)
        if op == "backup_list":
            return dict(ok=True, files=[str(path) for path in sorted((self.saved / "backups").glob("*.json"), reverse=True)])
        if op == "kde_audio":
            tool = shutil.which("kcmshell6")
            if not tool:
                raise Failure("missing_backend", "kcmshell6")
            subprocess.Popen([tool, "kcm_pulseaudio"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return dict(ok=True)
        if op == "export":
            data = json.loads(self.run(["export"]))
            save(local_file(req["file"]), data)
            return dict(ok=True)
        if op in ("backup_preview", "backup_apply"):
            backup = load_file(req["file"])
            if not isinstance(backup, dict) or backup.get("device") != "AKG N9 Hybrid":
                raise ValueError("not an AKG N9 backup")
            settings = backup.get("settings")
            if not isinstance(settings, dict):
                raise ValueError("invalid backup settings")
            wanted = {k: v for k, v in settings.items() if k not in ("source", "battery", "mic_gain")}
            if "mode" in backup:
                wanted["mode"] = backup["mode"]
            wanted = self.changes(wanted, profile=True)
            before = self.refresh()
            diff = self.candidate(before, wanted)
            if op == "backup_apply":
                if req.get("confirmed") is not True or diff != req.get("expected") or not self.same_precondition(before, diff):
                    raise Failure("changed", "Refresh the preview")
                return self.apply(before, wanted, True)
            with tempfile.TemporaryDirectory(dir=RUNTIME) as directory:
                path = Path(directory) / "backup.json"
                save(path, backup)
                preview = self.run(["import", "--dry-run", "--allow-reboot", str(path)])
            return dict(ok=True, diff=diff, before=before["values"], preview=preview)
        if op in ("preview", "apply", "set"):
            bulk = op != "set"
            wanted = self.changes(req.get("changes"), profile=bulk)
            before = self.refresh()
            diff = self.candidate(before, wanted)
            effects = system_audio.profile_effects(req.get("effects", {})) if bulk else {}
            if effects and self.demo:
                raise Failure("restricted", "A demonstração não altera o EasyEffects")
            effect_diff, effect_before = system_audio.effect_changes(
                effects, wanted.get("mode", before["values"].get("mode")))
            if op == "preview":
                return dict(ok=True, diff=diff, before=before["values"],
                            effectDiff=effect_diff, effectBefore=effect_before)
            if bulk and (req.get("confirmed") is not True or diff != req.get("expected")
                         or not self.same_precondition(before, diff)
                         or effect_diff != req.get("expectedEffects", {})
                         or effect_before != req.get("oldEffects", {})):
                raise Failure("changed", "Refresh the preview")
            if req.get("shortcut_apply") and read(self.saved / "context-monitor.json", {}).get("apply") is True:
                self.pin_manual()
            result = self.apply(before, wanted, bulk)
            if not effect_diff:
                if op == "apply":
                    self.record_panel_profile(result, wanted, effects)
                return result
            report = result["report"]
            report.setdefault("previous", {})
            report["previousEffects"] = effect_before
            remaining = list(effect_diff)
            if result["ok"]:
                for key, value in effect_diff.items():
                    remaining.remove(key)
                    try:
                        action = dict(op="system_bypass" if key == "bypass" else "system_preset",
                                      direction=key, value=value, eq_condition=effects.get("eq_condition"))
                        outcome = system_audio.operate(action)
                        if not outcome["ok"]:
                            raise ValueError(outcome.get("detail", "EasyEffects did not confirm the change"))
                    except (OSError, ValueError, subprocess.SubprocessError) as error:
                        report["failed"].append("EasyEffects · " + key)
                        report["detail"] = str(error)
                        result["ok"] = False
                        break
                    report["applied"].append("EasyEffects · " + key)
            report["pending"].extend("EasyEffects · " + key for key in remaining)
            self.record_panel_profile(result, wanted, effects)
            return result
        raise ValueError("unknown operation")


def preset_install_root():
    native_data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    flatpak_data = Path.home() / ".var/app/com.github.wwmm.easyeffects/data"
    return environment_backup.preset_root(native_data if shutil.which("easyeffects") or not flatpak_data.is_dir() else None)


def preset_library(request):
    operations = {"system_preset_import": ("import", "Preset importado"),
                  "system_preset_export": ("export", "Preset exportado"),
                  "system_preset_duplicate": ("duplicate", "Preset duplicado")}
    operation = request["op"]
    message = ""
    favorites_path = BASE / "device/preset-favorites.json"
    favorites = environment_backup.validate_favorites(read(favorites_path, {}))
    try:
        if operation in operations or operation == "system_preset_inspect":
            pipeline = request.get("direction")
            folders = system_audio.preset_folders(pipeline)
            destination = preset_install_root()
            folders = list(dict.fromkeys([destination / pipeline, *folders]))
            if operation == "system_preset_inspect":
                name = request.get("name")
                data = environment_backup.installed_preset(pipeline, name, folders)
                if request.get("effect") == "rnnoise":
                    _, values = environment_backup.rnnoise(data, pipeline)
                    return dict(ok=True, rnnoiseInspection=dict(direction=pipeline, name=name, values=values,
                                                                fingerprint=environment_backup.preset_digest(data)))
                if request.get("effect") == "compressor":
                    _, values = environment_backup.compressor(data, pipeline)
                    return dict(ok=True, compressorInspection=dict(
                        direction=pipeline, name=name, values=values,
                        fingerprint=environment_backup.preset_digest(data)))
                plugin, gain = environment_backup.equalizer_gain(data, pipeline)
                bands = environment_backup.editable_bands(plugin)
                if gain < -35 and not bands:
                    raise ValueError("Este preset já está próximo do limite de −36 dB.")
                return dict(ok=True, presetInspection=dict(direction=pipeline, name=name, gain=gain, bands=bands,
                                                           fingerprint=environment_backup.preset_digest(data)))
            action, label = operations[operation]
            path = None if action == "duplicate" else local_file(request["file"])
            name = environment_backup.exchange_preset(action, pipeline, path, folders, destination,
                                                      request.get("name"), request.get("copyName"),
                                                      request.get("attenuation"), request.get("expected"), request.get("band"),
                                                      request.get("frequency"), request.get("quality"), request.get("compression"), request.get("voiceDetection"))
            message = f"{label}: {name}"
        elif operation == "system_preset_favorite":
            pipeline, name, selected = (request.get(key) for key in ("direction", "name", "favorite"))
            environment_backup.validate_preset_name(pipeline, name)
            if type(selected) is not bool or (selected and name not in system_audio.preset_names(pipeline)):
                raise ValueError("Preset indisponível. Atualize a lista.")
            entries = [item for item in favorites[pipeline] if item != name]
            favorites[pipeline] = entries + [name] if selected else entries
            save(favorites_path, environment_backup.validate_favorites(favorites))
    except (OSError, ValueError) as error:
        return dict(ok=False, state="preset_file", detail=str(error))
    return dict(ok=True, presetLibrary={direction: system_audio.preset_names(direction)
                                       for direction in system_audio.TARGETS},
                presetFavorites=favorites, presetLibraryMessage=message)


def system_operation(request):
    if request.get("demo"):
        return dict(ok=False, state="restricted", detail="Simulation does not control system audio")
    if request["op"] in ("system_diagnostics", "system_diagnostics_export", "system_diagnostics_measure"):
        measurement_path = RUNTIME / "audio-measurement.json"
        if request["op"] == "system_diagnostics_measure":
            measurement = audio_diagnostics.measure()
            save(measurement_path, dict(at=time.time(), measurement=measurement))
        report = audio_diagnostics.collect(read(RUNTIME / "cache.json", {}),
                                           read(RUNTIME / "context-status.json", {}))
        sampled = read(measurement_path, {})
        if time.time() - sampled.get("at", 0) < 900:
            report["measurement"] = sampled["measurement"]
        if request["op"] == "system_diagnostics_export":
            save(local_file(request["file"]), report)
        return dict(ok=True, audioDiagnostics=report)
    if request["op"] in ("system_preset_list", "system_preset_import", "system_preset_export",
                         "system_preset_favorite", "system_preset_duplicate", "system_preset_inspect"):
        return preset_library(request)
    if request["op"] == "system_compare_status":
        return dict(ok=True, effects=system_audio.comparison_status())
    if request["op"] == "system_app_events":
        return app_audio.wait_for_change(request.get("direction"))
    if request["op"] in ("system_apps", "system_app_volume", "system_app_mute", "system_app_route", "system_app_restore"):
        path = RUNTIME / "app-routes.json"
        try:
            return app_audio.operate(request, read(path, {}), lambda routes: save(path, routes))
        except subprocess.CalledProcessError as error:
            return dict(ok=False, state="command", detail=error.stderr.strip())
    if (request["op"] == "system_preset" and request.get("direction") == "output"
            and str(request.get("value")).startswith("AKG N9 Hybrid - AutoEq ANC")):
        snapshot = read(RUNTIME / "cache.json", {})
        if (snapshot.get("state") != "connected" or snapshot.get("values", {}).get("mode") != "anc"
                or time.time() - snapshot.get("updated", 0) > 60):
            return dict(ok=False, state="restricted", detail="Atualize o estado do fone e confirme ANC ligado.")
    try:
        return system_audio.operate(request)
    except subprocess.CalledProcessError as error:
        return dict(ok=False, state="command", detail=error.stderr.strip())


def dispatch(request):
    if not isinstance(request, dict) or not isinstance(request.get("op"), str):
        raise ValueError("invalid request")
    if request["op"] in ("system_status", "system_open", "system_app_events", "system_compare_status", "system_preset_list", "system_diagnostics", "system_diagnostics_export", "system_diagnostics_measure"):
        return system_operation(request)
    backend = Backend(request)
    RUNTIME.mkdir(mode=0o700, parents=True, exist_ok=True)
    namespace = "demo" if backend.demo else "physical"
    with (RUNTIME / (namespace + ".lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(ok=False, state="busy", cached=read(backend.cache, {}))
        if not backend.demo and request["op"] in (
            "context_automatic", "shortcut", "shortcut_profile_preview", "shortcut_profile_apply"
        ):
            config = context_monitor.validate_settings(
                read(backend.saved / "context-monitor.json", context_monitor.DEFAULT_SETTINGS))
            backend = Backend(dict(request, executable=config["executable"]))
        cached = read(backend.cache, {})
        if cached.get("identity") != backend.identity:
            cached = {}
        try:
            if request["op"] == "system_compare":
                if backend.demo:
                    return dict(ok=False, state="restricted")
                applying = read(backend.saved / "context-monitor.json", {}).get("apply") is True
                return system_audio.compare(request.get("value"), request.get("expected"),
                                            on_write=backend.pin_manual if applying else None)
            if (not backend.demo and request["op"] in ("apply", "set", "backup_apply", "system_preset", "system_bypass")
                    and read(backend.saved / "context-monitor.json", {}).get("apply") is True):
                backend.pin_manual()
            if request["op"].startswith("system_"):
                return system_operation(request)
            result = backend.work(cached)
            if request["op"] in ("poll", "apply", "set"):
                result["panel"] = backend.panel_state(result)
            return result
        except Failure as error:
            result = dict(ok=False, state=error.code, detail=str(error), diagnostic=error.result or backend.last)
            if request["op"] == "poll":
                stale = cached.get("values", {})
                result.update(values=stale, quality={k: "stale" for k in stale},
                              updated=cached.get("updated", 0), attempt=time.time(), identity=backend.identity,
                              backoff=min(120, max(10, cached.get("backoff", 5) * 2)))
                save(backend.cache, result)
                result["panel"] = backend.panel_state(result)
            return result


def run_shortcut(action):
    if action not in shortcuts.PROFILE_ACTIONS:
        return dispatch(dict(op="shortcut", action=action))
    dialog = shutil.which("kdialog")
    if not dialog:
        return dict(ok=False, state="missing_backend", detail="Instale KDialog para revisar perfis por atalhos.")
    preview = dispatch(dict(op="shortcut_profile_preview", action=action))
    if not preview["ok"]:
        return preview
    if not preview["diff"] and not preview["effectDiff"]:
        return dict(ok=True, shortcutMessage="O estado atual já corresponde ao perfil.")
    decision = subprocess.run([dialog, "--title", "AKG N9 Manager", "--yes-label", "Aplicar",
                               "--no-label", "Cancelar", "--yesno", shortcuts.preview_text(preview, CATALOG)],
                              timeout=120, check=False)
    if decision.returncode == 1:
        return dict(ok=True, cancelled=True)
    if decision.returncode != 0:
        return dict(ok=False, state="command", detail="Não foi possível abrir a confirmação do perfil.")
    result = dispatch(dict(op="shortcut_profile_apply", action=action, preview=preview, confirmed=True))
    if result.get("state") == "changed":
        result["detail"] = "O estado, perfil ou executável mudou. Abra a prévia novamente."
    return result


def main():
    try:
        arguments = sys.argv[1:]
        if arguments == ["--install-shortcuts"]:
            shortcuts.configure(Path(__file__).resolve())
            return 0
        if len(arguments) == 2 and arguments[0] == "--shortcut":
            action = arguments[1]
            if action not in shortcuts.ACTIONS:
                raise ValueError("Atalho desconhecido")
            try:
                result = run_shortcut(action)
            except ValueError as error:
                result = dict(ok=False, state="command", detail=str(error))
            except (OSError, subprocess.SubprocessError):
                result = dict(ok=False, state="command")
            message = result.get("shortcutMessage") if result["ok"] else result.get("detail")
            if not result.get("cancelled"):
                context_monitor.desktop_notice("AKG N9 Manager", escape(
                    message or ("Outra operação está em andamento." if result.get("state") == "busy"
                                else "Não foi possível executar a ação. Consulte o diagnóstico do widget.")))
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["ok"] else 1
        if len(arguments) == 2 and arguments[0] == "--restore-environment":
            path = Path(arguments[1]).absolute().as_uri()
            preview = dispatch(dict(op="environment_preview", file=path))
            if not preview["ok"]:
                result = preview
            else:
                result = dispatch(dict(op="environment_restore", file=path, confirmed=True,
                                       expected=preview["environmentPreview"]["fingerprint"]))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["ok"] else 1
        token, = arguments
        if not re.fullmatch(r"[0-9a-f]{2,1048576}", token):
            raise ValueError("invalid request token")
        result = dispatch(json.loads(bytes.fromhex(token)))
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        result = dict(ok=False, state="invalid", detail=str(error))
    print(json.dumps(result, ensure_ascii=True))
    return 1 if arguments and arguments[0] in {"--restore-environment", "--shortcut", "--install-shortcuts"} else 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
