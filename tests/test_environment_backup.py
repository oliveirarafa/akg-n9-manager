import json
from pathlib import Path
import tempfile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from autoeq import build
import context_monitor
import environment_backup as backup


class EnvironmentBackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source"
        self.target = self.root / "target"
        self.validators = {"observation": context_monitor.validate_settings,
                           "rules": lambda value: value, "profiles": lambda value: value}

    def test_portable_restore_preserves_changes_and_disables_automation(self):
        preset = build((ROOT / "audio/autoeq/anc.txt").read_text(), -2.6)
        backup.write_new(self.source / "EasyEffects/output/Daily.json", preset)
        backup.write_new(self.source / "state/context-monitor.json",
                         dict(context_monitor.DEFAULT_SETTINGS, enabled=True, apply=True, history=True, notify_applied=True,
                              notify_restored=True, notify_failed=True, executable="/example/bin/n9ctrl"))
        backup.write_new(self.source / "state/profiles.json", {"version": 1, "profiles": []})
        archive, omitted = backup.export(self.source / "state", self.source / "EasyEffects", self.validators, {})
        self.assertEqual(omitted, [])
        self.assertNotIn("executable", archive["state"]["observation"])
        archive["state"]["observation"]["executable"] = "/another/system/n9ctrl"
        backup.write_new(self.target / "state/profiles.json", {"existing": True})
        entries, preview, _ = backup.restoration(self.target / "state", self.target / "EasyEffects",
                                                 archive, self.validators, dict)
        result = backup.restore(entries, preview)
        self.assertEqual(set(result["restored"]), {"Estado/observation", "EasyEffects/output/Daily.json"})
        self.assertEqual(result["preserved"], ["Estado/profiles"])
        restored = json.loads((self.target / "state/context-monitor.json").read_text())
        self.assertFalse(restored["enabled"])
        self.assertFalse(restored["apply"])
        self.assertFalse(restored["history"])
        self.assertEqual(restored["executable"], "")
        self.assertFalse(any(restored[key] for key in ("notify_applied", "notify_restored", "notify_failed")))
        self.assertEqual(json.loads((self.target / "state/profiles.json").read_text()), {"existing": True})
        _, repeat, _ = backup.restoration(self.target / "state", self.target / "EasyEffects",
                                          archive, self.validators, dict)
        self.assertEqual(repeat["available"], [])

    def test_rejects_traversal_and_resource_dependencies(self):
        preset = {"input": {"plugins_order": ["rnnoise#0"], "rnnoise#0": {"model-name": "external"}}}
        with self.assertRaises(ValueError):
            backup.validate_preset("input", "Custom", preset)
        with self.assertRaises(ValueError):
            backup.validate_preset("input", "../Outside", {"input": {"plugins_order": []}})
        with self.assertRaises(ValueError):
            backup.validate_preset("sidechain", "Invalid", {"sidechain": {"plugins_order": []}})

    def test_preview_never_overwrites_file_created_afterwards(self):
        path = self.target / "Daily.json"
        entries = {"Daily": (path, {"archive": True})}
        backup.write_new(path, {"created_later": True})
        result = backup.restore(entries, {"available": ["Daily"], "existing": []})
        self.assertEqual(result["preserved"], ["Daily"])
        self.assertEqual(json.loads(path.read_text()), {"created_later": True})
