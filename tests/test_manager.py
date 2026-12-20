import fcntl
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
import manager


class ManagerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for key, value in {"BASE": self.root, "RUNTIME": self.root / "runtime"}.items():
            patcher = patch.object(manager, key, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = patch.dict(os.environ, {"AKG_FAKE_STATE": str(self.root / "device.json")})
        env.start()
        self.addCleanup(env.stop)
        self.options = dict(executable=str(HERE / "fake_n9ctrl.py"))
        self.original = json.loads((HERE / "fixtures/status.json").read_text())

    def call(self, op, **options):
        return manager.dispatch(dict(self.options, op=op, **options))

    def test_status_unknown_missing_and_zero(self):
        self.original["settings"].pop("anc_adapt")
        self.original["settings"]["source"] = 42
        self.original["battery"] = 0
        result = manager.status(self.original)
        self.assertEqual(result["values"]["battery"], 0)
        self.assertEqual(result["values"]["mic_gain"], 0)
        self.assertEqual(result["quality"]["anc_adapt"], "missing")
        self.assertEqual(result["quality"]["source"], "unknown")
        self.assertEqual(result["values"]["auto_off"], {"on": 1, "min": 15})

    def test_allowlist(self):
        for key, value in [("mode", "anc;true"), ("battery", 1), ("mic_gain", 0),
                           ("anc_level", 8), ("safesound", 4), ("source", True),
                           ("audio3d", {"on": 1, "type": 9}), ("mode", "--help")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                manager.arguments(key, value)
        self.assertEqual(manager.arguments("hires", 1), ["set", "hires", "1", "-y"])
        self.assertEqual(manager.arguments("audio3d", {"on": 0, "type": 3}), ["set", "audio3d", "off", "3"])

    def test_combined_profile_preflight_and_partial_failure(self):
        desired = {"bypass": True}
        with patch.object(manager.system_audio, "status", return_value={"effects": {"bypass": False}}), \
             patch.object(manager.system_audio, "operate", side_effect=OSError("EasyEffects ausente")):
            changes = {"mode": "ambient"}
            preview = self.call("preview", changes=changes, effects=desired)
            self.assertEqual(preview["effectDiff"], desired)
            result = self.call("apply", changes=changes, confirmed=True, expected=preview["diff"],
                               old=preview["before"], effects=desired, expectedEffects=desired,
                               oldEffects=preview["effectBefore"])
            self.assertFalse(result["ok"])
            self.assertEqual(result["report"]["applied"], ["mode"])
            self.assertEqual(result["report"]["failed"], ["EasyEffects · bypass"])

    def test_pause_until_last_window_requires_recent_kwin_confirmation(self):
        config = manager.BASE / "device" / "context-monitor.json"
        manager.save(config, {"enabled": True, "kwin": True})
        state = manager.RUNTIME / "context-status.json"
        snapshot = {"kwinReady": True, "signals": [{"kind": "open", "app": "org.kde.konsole"}]}
        manager.save(state, dict(snapshot, updated=0))
        rejected = self.call("context_monitor_pause", duration="app", app="org.kde.konsole")
        self.assertEqual(rejected["state"], "changed")
        manager.save(state, dict(snapshot, updated=manager.time.time()))
        self.assertTrue(self.call("context_monitor_pause", duration="app", app="org.kde.konsole")["ok"])
        pause = manager.read(manager.RUNTIME / "context-pause.json", {})
        self.assertTrue(manager.context_automation.paused(pause))
        self.assertEqual(self.call("context_monitor_resume_closed", expected=dict(pause, started=0))["pause"], pause)
        self.assertEqual(self.call("context_monitor_resume_closed", expected=pause)["pause"], {})

    def test_context_rules_persist_and_stale_edit_is_rejected(self):
        previous = self.call("context_rules")["rules"]
        rules = [dict(previous[0], priority=120)]
        self.assertTrue(self.call("context_save", rules=rules, expectedRules=previous)["ok"])
        self.assertEqual(self.call("context_rules")["rules"], rules)
        stale = self.call("context_save", rules=previous, expectedRules=previous)
        self.assertEqual(stale["state"], "changed")
        self.assertEqual(self.call("context_rules")["rules"], rules)

    def test_automation_uses_shared_executable_and_blocks_switch_during_recovery(self):
        config_path = self.root / "device/context-monitor.json"
        with patch.object(manager.subprocess, "Popen"):
            configured = self.call("context_monitor_config", settings={"enabled": True, "apply": True})
        self.assertFalse(configured["monitor"]["backendMismatch"])
        self.assertEqual(manager.read(config_path, {})["executable"], self.options["executable"])
        rule = dict(manager.context_detector.DEFAULT_RULES[0], automatic={"mode": "ambient"})
        manager.save(self.root / "device/context-rules.json", [rule])
        match = dict(ruleIndex=0, profile=rule["profile"], rule=rule["name"])
        second = dict(executable=str(self.root / "missing-n9ctrl"))
        # The monitor request has no executable and must still use the shared selection.
        result = manager.dispatch(dict(op="context_automatic", match=match, expectedRule=rule))
        self.assertEqual(result["changed"], ["mode"])
        self.assertEqual(self.call("poll", force=True)["values"]["mode"], "ambient")
        with patch.object(manager.subprocess, "Popen"):
            status = manager.dispatch(dict(op="context_monitor_status", **second))
            self.assertTrue(status["monitor"]["backendMismatch"])
            blocked = manager.dispatch(dict(op="context_monitor_config", settings={}, **second))
            self.assertEqual(blocked["state"], "changed")
        self.assertEqual(manager.read(config_path, {})["executable"], self.options["executable"])
        self.assertTrue(manager.dispatch(dict(op="context_automatic", match=None))["ok"])

        with patch.object(manager.subprocess, "Popen"):
            updated = manager.dispatch(dict(op="context_monitor_config", settings={}, **second))
        self.assertTrue(updated["ok"])
        # A supplied executable on an individual request cannot replace the saved one.
        result = self.call("context_automatic", match=match, expectedRule=rule)
        self.assertEqual(result["state"], "missing_backend")

    def test_automatic_rules_and_manual_takeover(self):
        config = self.root / "device/context-monitor.json"
        manager.save(config, dict(manager.context_monitor.DEFAULT_SETTINGS, enabled=True, apply=True, executable=self.options["executable"]))
        rules = self.call("context_rules")["rules"]
        rules[0]["automatic"] = {"mode": "ambient"}
        manager.save(self.root / "device/context-rules.json", rules)
        match = {"ruleIndex": 0, "profile": rules[0]["profile"], "rule": rules[0]["name"]}
        original = self.call("poll")["values"]["mode"]

        def apply_automatic():
            return self.call("context_automatic", match=match, expectedRule=rules[0])

        self.assertTrue(apply_automatic()["ok"])
        self.assertEqual(self.call("poll", force=True)["values"]["mode"], "ambient")
        self.assertTrue(self.call("context_automatic", match=None)["ok"])
        self.assertEqual(self.call("poll", force=True)["values"]["mode"], original)
        self.assertTrue(apply_automatic()["ok"])
        self.assertTrue(self.call("set", changes={"mode": "off"})["ok"])
        self.assertIsNone(apply_automatic()["automatic"])
        self.assertEqual(self.call("poll", force=True)["values"]["mode"], "off")

    def test_external_headset_changes_pause_automation_before_it_can_write_again(self):
        manager.save(self.root / "device/context-monitor.json", {"enabled": True, "apply": True, "executable": self.options["executable"]})
        rule = dict(manager.context_detector.DEFAULT_RULES[0], automatic={"mode": "ambient"})
        manager.save(self.root / "device/context-rules.json", [rule])
        match = dict(ruleIndex=0, profile=rule["profile"], rule=rule["name"])
        for verify in (True, False):
            with self.subTest(verify=verify):
                manager.save(manager.RUNTIME / "context-pause.json", {})
                self.assertTrue(self.call("context_automatic", match=match, expectedRule=rule)["ok"])
                subprocess.run([self.options["executable"], "mode", "off"], check=True)
                if verify:
                    with patch.dict(os.environ, {"AKG_FAKE_CASE": "offline"}):
                        self.assertEqual(self.call("poll", force=True)["state"], "offline")
                    self.assertTrue(self.call("context_automatic", verifyOnly=True)["ok"])
                    self.call("poll", force=True)
                    with patch.object(manager.Backend, "run", side_effect=AssertionError("verify used the dongle")):
                        result = self.call("context_automatic", verifyOnly=True)
                else:
                    result = self.call("context_automatic", match=None)
                self.assertEqual(result["state"], "changed")
                self.assertTrue(manager.read(manager.RUNTIME / "context-pause.json", {})["manual"])
                self.assertFalse((manager.RUNTIME / "context-automatic.json").exists())
                self.assertIsNone(self.call("context_automatic", match=match, expectedRule=rule)["automatic"])
                self.assertEqual(self.call("poll", force=True)["values"]["mode"], "off")

    def test_automatic_effects_recovery_and_external_takeover(self):
        manager.save(self.root / "device/context-monitor.json",
                     dict(manager.context_monitor.DEFAULT_SETTINGS, enabled=True, apply=True, executable=self.options["executable"]))
        rule = dict(manager.context_detector.DEFAULT_RULES[0], automaticEffects={"output": "Meeting"})
        manager.save(self.root / "device/context-rules.json", [rule])
        match = {"ruleIndex": 0, "profile": rule["profile"], "rule": rule["name"]}
        state = {"output": "Daily", "input": "Direct", "bypass": False,
                 "presets": {"output": ["Daily", "Meeting", "External"], "input": ["Direct"]}}

        def apply_effect(request):
            state[request["direction"]] = request["value"]
            return {"ok": True}

        with patch.object(manager.system_audio, "effects_status", side_effect=lambda: dict(state)), \
             patch.object(manager.system_audio, "operate", side_effect=apply_effect):
            self.assertTrue(self.call("context_automatic", match=match, expectedRule=rule)["ok"])
            self.assertEqual(state["output"], "Meeting")
            self.assertTrue(self.call("context_automatic", match=None)["ok"])
            self.assertEqual(state["output"], "Daily")
            self.assertTrue(self.call("context_automatic", match=match, expectedRule=rule)["ok"])
            state["output"] = "External"
            self.assertEqual(self.call("context_automatic", verifyOnly=True)["state"], "changed")
            self.assertIsNone(self.call("context_automatic", match=match, expectedRule=rule)["automatic"])
            self.assertEqual(state["output"], "External")

            manager.save(manager.RUNTIME / "context-pause.json", {})
            self.assertTrue(self.call("context_automatic", match=match, expectedRule=rule)["ok"])
            state["output"] = "Daily"
            self.assertEqual(self.call("context_automatic", match=None)["state"], "changed")
            self.assertEqual(state["output"], "Daily")
            self.assertTrue(manager.read(manager.RUNTIME / "context-pause.json", {})["manual"])

    def test_poll_cache_backoff_and_invalid_json(self):
        first = self.call("poll")
        self.assertEqual(first["values"]["battery"], 100)
        with patch.dict(os.environ, {"AKG_FAKE_CASE": "invalid"}):
            self.assertEqual(first, self.call("poll"))
            stale = self.call("poll", force=True)
            self.assertEqual(stale["state"], "incompatible")
            self.assertEqual(stale["quality"]["battery"], "stale")
            self.assertEqual(stale["backoff"], 10)
            self.assertEqual(self.call("poll", force=True)["backoff"], 20)
        self.assertEqual(self.call("poll", force=True)["state"], "connected")

    def test_shortcuts_use_confirmed_audio_controls(self):
        config = self.root / "device/context-monitor.json"
        manager.save(config, {"enabled": True, "apply": True, "executable": self.options["executable"]})
        self.assertEqual(self.call("shortcut", action="battery")["shortcutMessage"], "Bateria do AKG N9 Hybrid: 100%")
        self.assertFalse((self.root / "device.json").exists())
        subprocess.run([self.options["executable"], "mode", "anc"], check=True)
        for expected in ("ambient", "off", "anc"):
            self.assertTrue(self.call("shortcut", action="cycle-noise")["ok"])
            self.assertEqual(self.call("poll", force=True)["values"]["mode"], expected)
        self.assertTrue(manager.read(manager.RUNTIME / "context-pause.json", {})["manual"])
        with self.assertRaises(ValueError):
            self.call("shortcut", action="--help")

        with patch.object(manager.system_audio, "operate", return_value={"ok": True, "audio": {"input": {"muted": True}}}) as run:
            self.assertTrue(self.call("shortcut", action="mic-mute")["ok"])
            run.assert_called_once_with(dict(op="system_mute", direction="input", value=True))
        with patch.object(manager.system_audio, "effects_status", return_value={"bypass": False}), \
             patch.object(manager.system_audio, "operate", return_value={"ok": True}) as run:
            self.assertTrue(self.call("shortcut", action="effects-bypass")["ok"])
            run.assert_called_once_with(dict(op="system_bypass", value=True))
        with patch.object(manager.Backend, "start_context_monitor") as start:
            self.assertTrue(self.call("shortcut", action="automation-toggle")["ok"])
            self.assertFalse(manager.read(config, {})["apply"])
            start.assert_called_once()

    def test_built_in_profiles_are_shared_and_safe(self):
        profiles = self.call("catalog")["builtInProfiles"]
        self.assertEqual(len(profiles), 22)
        self.assertEqual(len({profile["id"] for profile in profiles}), len(profiles))
        self.assertTrue(set(manager.shortcuts.PROFILE_ACTIONS.values()) <= {profile["id"] for profile in profiles})
        for profile in profiles:
            if profile["id"] == "original":
                self.assertTrue(profile["effects"]["bypass"])
            else:
                self.assertEqual(profile["changes"]["safesound"], 1)
            self.assertNotIn("hires", profile["changes"])
            self.assertNotIn("source", profile["changes"])

    def test_profile_shortcut_cancel_and_stale_preview_do_not_write(self):
        config = self.root / "device/context-monitor.json"
        manager.save(config, {"executable": self.options["executable"]})
        profile = dict(id="cinema", name="<Meu cinema>", favorite=True, icon="video-display", changes={"mode": "off"})
        self.call("profiles_save", profiles=[profile])
        preview = self.call("shortcut_profile_preview", action="profile-cinema")
        self.assertEqual(preview["diff"], {"mode": "off"})
        self.assertIn("&lt;Meu cinema&gt;", manager.shortcuts.preview_text(preview, manager.CATALOG))
        self.assertFalse((self.root / "device.json").exists())
        with patch.object(manager, "dispatch", return_value=preview) as dispatch, \
             patch.object(manager.shutil, "which", return_value="/usr/bin/kdialog"), \
             patch.object(manager.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as dialog:
            self.assertTrue(manager.run_shortcut("profile-cinema")["cancelled"])
            dispatch.assert_called_once_with(dict(op="shortcut_profile_preview", action="profile-cinema"))
            self.assertIn("--yesno", dialog.call_args.args[0])
        self.assertFalse((self.root / "device.json").exists())
        self.call("profiles_save", profiles=[dict(profile, changes={"mode": "ambient"})])
        stale = self.call("shortcut_profile_apply", action="profile-cinema", preview=preview, confirmed=True)
        self.assertEqual(stale["state"], "changed")
        self.assertFalse((self.root / "device.json").exists())
        preview = self.call("shortcut_profile_preview", action="profile-cinema")
        subprocess.run([self.options["executable"], "mode", "off"], check=True)
        stale = self.call("shortcut_profile_apply", action="profile-cinema", preview=preview, confirmed=True)
        self.assertEqual(stale["state"], "changed")
        self.assertEqual(self.call("poll", force=True)["values"]["mode"], "off")
        with patch.object(manager.shutil, "which", wraps=manager.shutil.which) as lookup, \
             patch.object(manager, "dispatch", wraps=manager.dispatch):
            lookup.side_effect = lambda cmd, **kwargs: "/usr/bin/true" if cmd == "kdialog" else self.options["executable"]
            self.assertTrue(manager.run_shortcut("profile-cinema")["ok"])
        self.assertEqual(self.call("poll", force=True)["values"]["mode"], "ambient")

    def test_profile_shortcut_blocks_hires_and_protection_changes(self):
        manager.save(self.root / "device/context-monitor.json", {"executable": self.options["executable"]})
        profile = dict(id="cinema", name="Cinema", favorite=False, icon="video-display")
        for unsafe in ({"hires": 0}, {"safesound": 0}):
            self.call("profiles_save", profiles=[dict(profile, changes=unsafe)])
            self.assertEqual(self.call("shortcut_profile_preview", action="profile-cinema")["state"], "restricted")
        self.call("profiles_save", profiles=[dict(profile, changes={"audio3d": {"on": 1, "type": 2}})])
        self.assertEqual(self.call("shortcut_profile_preview", action="profile-cinema")["state"], "restricted")
        self.assertFalse((self.root / "device.json").exists())

    def test_panel_reports_confirmed_manual_profile_and_expires_automation(self):
        profile = dict(id="my-cinema", name="Cinema pessoal", changes={"mode": "ambient"})
        preview = self.call("preview", changes=profile["changes"])
        self.assertTrue(self.call("apply", changes=profile["changes"], profile=profile,
                                  confirmed=True, expected=preview["diff"], old=preview["before"])["ok"])
        with patch.object(manager.system_audio, "volume") as volume:
            panel = self.call("poll")["panel"]
            self.assertEqual(panel["profile"]["id"], "my-cinema")
            volume.assert_not_called()
            volume.return_value = {"muted": True}
            self.assertTrue(self.call("poll", panelMic=True)["panel"]["micMuted"])
            volume.assert_called_once_with("input")

        path = manager.RUNTIME / "context-status.json"
        status = dict(running=True, applying=True, automatic="cinema", suggestion={"rule": "Filmes"},
                      updated=manager.time.time())
        manager.save(path, status)
        panel = self.call("poll")["panel"]
        self.assertEqual(panel["profile"]["id"], "cinema")
        self.assertEqual(panel["reason"], "Filmes")
        self.assertEqual(panel["automation"], "active")
        manager.save(path, dict(status, updated=0))
        panel = self.call("poll")["panel"]
        self.assertNotIn("automation", panel)
        self.assertEqual(panel["profile"]["id"], "my-cinema")
        self.call("set", changes={"mode": "off"})
        self.assertNotIn("profile", self.call("poll")["panel"])
        self.call("set", changes={"mode": "ambient"})
        self.assertNotIn("profile", self.call("poll")["panel"])

    def test_effects_comparison_uses_manual_priority_only_after_write(self):
        manager.save(self.root / "device/context-monitor.json", {"enabled": True, "apply": True})
        pause = manager.RUNTIME / "context-pause.json"
        with patch.object(manager.system_audio, "effects", return_value="1"):
            self.assertEqual(self.call("system_compare", value=True, expected=False)["state"], "changed")
        self.assertFalse(pause.exists())
        with patch.object(manager.system_audio, "effects", side_effect=["2", None, "1"]):
            self.assertTrue(self.call("system_compare", value=True, expected=False)["ok"])
        self.assertTrue(manager.read(pause)["manual"])
        with patch.object(manager.system_audio, "compare") as compare:
            self.assertFalse(self.call("system_compare", value=False, expected=True, demo=True)["ok"])
            compare.assert_not_called()

    def test_preset_library_roundtrip_and_collision_without_loading(self):
        incoming = self.root / "Entrada nova.json"
        exported = self.root / "Exportado.json"
        preset = {"input": {"plugins_order": [], "blocklist": []}}
        manager.save(incoming, preset)
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(self.root / "data"),
                                     "XDG_CONFIG_HOME": str(self.root / "config")}), \
             patch.object(manager.system_audio, "effects") as effects:
            imported = self.call("system_preset_import", direction="input", file=incoming.as_uri())
            self.assertTrue(imported["ok"], imported)
            self.assertIn("Entrada nova", imported["presetLibrary"]["input"])
            self.assertFalse(self.call("system_preset_import", direction="input", file=incoming.as_uri())["ok"])
            self.assertFalse(self.call("system_preset_import", direction="output", file=incoming.as_uri())["ok"])
            self.assertTrue(self.call("system_preset_export", direction="input", name="Entrada nova",
                                      file=exported.as_uri())["ok"])
            self.assertEqual(json.loads(exported.read_text()), preset)
            self.assertFalse(self.call("system_preset_export", direction="input", name="Entrada nova",
                                       file=exported.as_uri())["ok"])
            self.assertFalse(self.call("system_preset_export", direction="input", name="../Entrada nova",
                                       file=exported.as_uri())["ok"])
            self.assertFalse(self.call("system_preset_import", direction="input",
                                       file=incoming.as_uri(), demo=True)["ok"])
            effects.assert_not_called()

    def test_preset_favorites_and_duplication_preserve_the_original(self):
        data = self.root / "data"
        name = "AKG N9 Hybrid - AutoEq ANC Studio"
        clone = "AKG N9 Hybrid - AutoEq ANC - Cópia Studio"
        directory = data / "easyeffects/output"
        original = directory / f"{name}.json"
        payload = {"output": {"plugins_order": [], "blocklist": []}}
        manager.save(original, payload)
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(data), "XDG_CONFIG_HOME": str(self.root / "config")}), \
             patch.object(manager.system_audio, "effects") as effects, \
             patch.object(manager, "preset_install_root", return_value=data / "easyeffects"):
            args = dict(direction="output", name=name)
            marked = self.call("system_preset_favorite", **args, favorite=True)
            self.assertEqual(marked["presetFavorites"]["output"], [name])
            self.assertEqual(self.call("system_preset_list")["presetFavorites"]["output"], [name])
            self.assertFalse(self.call("system_preset_duplicate", **args, copyName="Cópia")["ok"])
            self.assertTrue(self.call("system_preset_duplicate", **args, copyName=clone)["ok"])
            self.assertFalse(self.call("system_preset_duplicate", **args, copyName=clone)["ok"])
            self.assertEqual(json.loads((directory / f"{clone}.json").read_text()), payload)
            self.assertEqual(json.loads(original.read_text()), payload)
            self.assertEqual(self.call("system_preset_favorite", **args, favorite=False)["presetFavorites"]["output"], [])
            effects.assert_not_called()

    def test_preset_gain_copy_rejects_stale_inspection_and_preserves_source(self):
        data = self.root / "data"
        original = data / "easyeffects/output/Cinema.json"
        payload = {"output": {"plugins_order": ["equalizer#0"], "equalizer#0": {"input-gain": -4.5}}}
        manager.save(original, payload)
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(data)}), \
             patch.object(manager, "preset_install_root", return_value=data / "easyeffects"):
            args = dict(direction="output", name="Cinema")
            inspection = self.call("system_preset_inspect", **args)["presetInspection"]
            self.assertEqual(inspection["gain"], -4.5)
            copy = dict(args, copyName="Cinema Cópia", attenuation=2)
            self.assertFalse(self.call("system_preset_duplicate", **copy, expected="outdated")["ok"])
            self.assertTrue(self.call("system_preset_duplicate", **copy, expected=inspection["fingerprint"])["ok"])
            self.assertEqual(manager.read(original), payload)
            variant = manager.read(original.with_name("Cinema Cópia.json"))
            self.assertEqual(variant["output"]["equalizer#0"]["input-gain"], -6.5)

    def test_stereo_band_attenuation_preserves_other_equalizer_parameters(self):
        data = self.root / "data"
        path = data / "easyeffects/output/Cinema.json"
        bell = dict(type="Bell", frequency=500, q=1.3, gain=2.5)
        plugin = {"input-gain": -5, "num-bands": 1, "split-channels": False,
                  "left": {"band0": bell}, "right": {"band0": dict(bell)}}
        original = {"output": {"plugins_order": ["equalizer#0"], "equalizer#0": plugin}}
        manager.save(path, original)
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(data)}), \
             patch.object(manager, "preset_install_root", return_value=data / "easyeffects"):
            source = dict(direction="output", name="Cinema")
            inspection = self.call("system_preset_inspect", **source)["presetInspection"]
            self.assertEqual(inspection["bands"], [{"index": 0, "frequency": 500, "q": 1.3, "gain": 2.5}])
            args = dict(source, expected=inspection["fingerprint"], attenuation=3, copyName="Variante")
            self.assertFalse(self.call("system_preset_duplicate", **args, band=1)["ok"])
            self.assertFalse(self.call("system_preset_duplicate", **args, band=0, frequency=24001)["ok"])
            self.assertTrue(self.call("system_preset_duplicate", **args, band=0, frequency=550, quality=1.5)["ok"])
            saved = manager.read(path.with_name("Variante.json"))["output"]["equalizer#0"]
            self.assertEqual(saved["input-gain"], -5)
            for channel in ("left", "right"):
                self.assertEqual(saved[channel]["band0"], dict(bell, gain=-0.5, frequency=550, q=1.5))
            self.assertEqual(manager.read(path), original)

    def test_compressor_copy_keeps_other_parameters_and_rejects_stale_preview(self):
        data = self.root / "data"
        path = data / "easyeffects/output/Cinema.json"
        plugin = {"threshold": -20, "ratio": 2, "attack": 15, "makeup": 0}
        original = {"output": {"plugins_order": ["compressor#0"], "compressor#0": plugin}}
        manager.save(path, original)
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(data)}), \
             patch.object(manager, "preset_install_root", return_value=data / "easyeffects"):
            source = dict(direction="output", name="Cinema")
            inspection = self.call("system_preset_inspect", **source, effect="compressor")["compressorInspection"]
            self.assertEqual(inspection["values"], {"threshold": -20, "ratio": 2, "attack": 15, "release": 100})
            args = dict(source, copyName="Cinema suave", compression={"threshold": -15, "ratio": 1.6, "release": 130})
            self.assertFalse(self.call("system_preset_duplicate", **args, expected="stale")["ok"])
            invalid = dict(args, compression={"attack": 2001})
            self.assertFalse(self.call("system_preset_duplicate", **invalid, expected=inspection["fingerprint"])["ok"])
            self.assertTrue(self.call("system_preset_duplicate", **args, expected=inspection["fingerprint"])["ok"])
            output = manager.read(path.with_name("Cinema suave.json"))["output"]
            self.assertEqual(output["compressor#0"], dict(plugin, threshold=-15, ratio=1.6, release=130))
            self.assertEqual(manager.read(path), original)

    def test_rnnoise_vad_copy_validates_values_and_keeps_microphone_gain(self):
        data = self.root / "data"
        path = data / "easyeffects/input/Meeting.json"
        plugin = {"input-gain": -2, "output-gain": 0, "model-name": ""}
        original = {"input": {"plugins_order": ["rnnoise#0"], "rnnoise#0": plugin}}
        manager.save(path, original)
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(data)}), \
             patch.object(manager, "preset_install_root", return_value=data / "easyeffects"):
            source = dict(direction="input", name="Meeting")
            preview = self.call("system_preset_inspect", **source, effect="rnnoise")["rnnoiseInspection"]
            self.assertEqual(preview["values"], {"enable-vad": False, "vad-thres": 50})
            args = dict(source, copyName="Meeting VAD", expected=preview["fingerprint"])
            self.assertFalse(self.call("system_preset_duplicate", **args,
                                       voiceDetection={"enable-vad": 1, "vad-thres": 65})["ok"])
            values = {"enable-vad": True, "vad-thres": 65}
            self.assertTrue(self.call("system_preset_duplicate", **args, voiceDetection=values)["ok"])
            output = manager.read(path.with_name("Meeting VAD.json"))["input"]
            self.assertEqual(output["rnnoise#0"], dict(plugin, **values))
            self.assertEqual(manager.read(path), original)

    def test_usb_return_bypasses_pending_retry_without_forced_poll(self):
        first = self.call("poll")
        path = manager.RUNTIME / "cache.json"
        absent = dict(first, state="dongle", backoff=120, attempt=manager.time.time())
        manager.save(path, absent)
        with patch.object(manager.audio_diagnostics, "hid_access", return_value={"accessible": False}), \
             patch.object(manager.Backend, "run", side_effect=AssertionError("polled before retry")):
            self.assertEqual(self.call("poll")["state"], "dongle")
        with patch.object(manager.audio_diagnostics, "hid_access", return_value={"accessible": True}):
            self.assertEqual(self.call("poll")["state"], "connected")
            self.assertEqual(self.call("poll")["values"]["battery"], 100)

    def test_timeout(self):
        backend = manager.Backend(self.options)
        with patch.dict(os.environ, {"AKG_FAKE_CASE": "timeout"}):
            with self.assertRaises(manager.Failure) as error:
                backend.run(["battery"], timeout=0.1)
        self.assertEqual(error.exception.code, "timeout")

    def test_lock(self):
        self.call("poll")
        with (manager.RUNTIME / "physical.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            reply = self.call("poll", force=True)
        self.assertEqual(reply["state"], "busy")
        self.assertEqual(reply["cached"]["state"], "connected")

    def test_all_writable_fields(self):
        writes = dict(
            hires=0, source=0, mode="ambient", amb_level=5,
            anc_adapt=0, auto_comp=0, balance={"on": 1, "level": 84},
            audio3d={"on": 0, "type": 3}, eq_bass=1, safesound=0, limiter=0,
            audio_mode=9, sound_effect=7, mic_effect=2, chat_opt=0,
            smart_talk={"on": 1, "latency": 10}, voice_prompt=1,
            auto_off={"on": 0, "min": 15}
        )
        with patch.object(manager.time, "sleep"):
            for key, value in writes.items():
                with self.subTest(key=key):
                    result = self.call("set", changes={key: value}, confirmed=True, experimental=True, smart=True)
                    self.assertTrue(result["ok"], result)
                    self.assertEqual(result["values"][key], value)
            self.assertTrue(self.call("set", changes={"mode": "anc"})["ok"])
            self.assertEqual(self.call("set", changes={"anc_level": 3})["values"]["anc_level"], 3)

    def test_profile_order_and_partial(self):
        changes = dict(anc_level=5, amb_level=4, mode="off", anc_adapt=0, auto_comp=0)
        diff = self.call("preview", changes=changes)["diff"]
        with patch.dict(os.environ, {"AKG_FAKE_CASE": "partial"}):
            result = self.call("apply", changes=changes, expected=diff, confirmed=True)
        self.assertFalse(result["ok"])
        self.assertEqual(result["report"]["failed"], ["auto_comp"])
        self.assertIn("anc_level", result["report"]["pending"])
        result = self.call("apply", changes=changes, expected=self.call("preview", changes=changes)["diff"], confirmed=True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["values"]["mode"], "off")
        self.assertEqual(result["values"]["anc_level"], 5)
        self.assertEqual(result["values"]["amb_level"], 4)

    def test_backup_roundtrip_and_preview_guard(self):
        file = (self.root / "backup.json").as_uri()
        self.assertTrue(self.call("export", file=file)["ok"])
        self.assertTrue(self.call("set", changes={"voice_prompt": 1})["ok"])
        expected = self.call("backup_preview", file=file)
        self.assertEqual(expected["diff"], {"voice_prompt": 0})
        self.assertEqual(self.call("backup_apply", file=file, expected={}, confirmed=True)["state"], "changed")
        result = self.call("backup_apply", file=file, expected=expected["diff"], confirmed=True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["values"]["voice_prompt"], 0)

    def test_profiles_files(self):
        profiles = [dict(id="daily", name="Diário", icon="audio-headphones", favorite=True, changes={"mode": "anc"})]
        result = self.call("profiles_save", profiles=profiles)
        self.assertEqual(result["profiles"], profiles)
        file = (self.root / "prof.json").as_uri()
        self.call("profiles_export", file=file)
        self.call("profiles_save", profiles=[])
        self.assertEqual(self.call("profiles_import", file=file)["profiles"], profiles)

    def test_preferences_file_and_local_trust(self):
        file = (self.root / "preferences.json").as_uri()
        values = {"popupWidth": 420, "language": "pt", "notifications": False}
        self.assertTrue(self.call("preferences_export", file=file, settings=values)["ok"])
        self.assertEqual(self.call("preferences_import", file=file)["preferences"], values)
        for forbidden in ("executable", "experimental", "demo"):
            with self.subTest(forbidden=forbidden), self.assertRaises(ValueError):
                manager.preferences({forbidden: True})

    def test_disconnect_during_write_and_reconnect(self):
        with patch.dict(os.environ, {"AKG_FAKE_CASE": "offline_after_write"}):
            result = self.call("set", changes={"voice_prompt": 1})
        self.assertFalse(result["ok"])
        self.assertEqual(result["state"], "offline")
        self.assertEqual(result["quality"]["mode"], "stale")
        self.assertEqual(self.call("poll", force=True)["values"]["voice_prompt"], 1)


if __name__ == "__main__":
    unittest.main()
