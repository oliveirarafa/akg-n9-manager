import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from context_monitor import AutomationNotices, DEFAULT_SETTINGS, PipeWireEvents, Stability, history, validate_settings


class MonitorTests(unittest.TestCase):
    def test_stability_grace_and_hold(self):
        stability = Stability()
        music = dict(profile="music", rule="music", priority=60)
        meeting = dict(profile="meeting", rule="meeting", priority=100)
        stability.update(music, 0, DEFAULT_SETTINGS)
        stability.update(music, 4, DEFAULT_SETTINGS)
        self.assertIsNone(stability.active)
        stability.update(music, 5, DEFAULT_SETTINGS)
        self.assertEqual(stability.active, music)
        stability.update(meeting, 8, DEFAULT_SETTINGS)
        stability.update(meeting, 34, DEFAULT_SETTINGS)
        self.assertEqual(stability.active, music)
        stability.update(meeting, 35, DEFAULT_SETTINGS)
        self.assertEqual(stability.active, meeting)
        stability.update(music, 65, DEFAULT_SETTINGS)
        stability.update(music, 84, DEFAULT_SETTINGS)
        self.assertEqual(stability.active, meeting)
        stability.update(music, 85, DEFAULT_SETTINGS)
        self.assertEqual(stability.active, music)

    def test_pipewire_client_events_do_not_trigger_snapshots(self):
        monitor = PipeWireEvents()

        def packet(node):
            return json.dumps([node], indent=2).encode() + b"\n"

        self.assertFalse(monitor.changed(packet({"id": 2, "type": "PipeWire:Interface:Client"})))
        stream = packet({"id": 3, "type": "PipeWire:Interface:Node", "info": {
            "props": {"media.class": "Stream/Output/Audio"}}})
        self.assertFalse(monitor.changed(stream[:20]))
        self.assertTrue(monitor.changed(stream[20:]))
        self.assertTrue(monitor.changed(packet({"id": 3, "info": None})))
        self.assertFalse(monitor.changed(packet({"id": 2, "info": None})))

    def test_validate_limits(self):
        with self.assertRaises(ValueError):
            validate_settings(dict(DEFAULT_SETTINGS, activation=-1))

    @patch("context_monitor.desktop_notice")
    def test_automation_notices_are_opt_in_and_collapse_retry_failures(self, notify):
        notices = AutomationNotices()
        match = dict(rule="<Cinema>", ruleIndex=0, profile="cinema")
        applied = dict(ok=True, automatic="cinema", changed=["mode"])
        failed = dict(ok=False, state="offline")
        notices.transition(applied, match, None, DEFAULT_SETTINGS)
        notices.transition(failed, match, None, DEFAULT_SETTINGS)
        notify.assert_not_called()

        settings = dict(DEFAULT_SETTINGS, notify_applied=True, notify_restored=True, notify_failed=True)
        notices.transition(dict(ok=False, state="busy"), match, None, settings)
        notify.assert_not_called()
        notices.transition(failed, match, None, settings)
        notices.transition(dict(ok=False, state="dongle"), match, None, settings)
        self.assertEqual(notify.call_count, 1)
        notices.transition(dict(ok=False, state="command", report={"applied": ["mode"]}), match, None, settings)
        self.assertEqual(notify.call_args.args[0], "Perfil aplicado parcialmente")
        notices.transition(applied, match, None, settings)
        notify.assert_called_with("Perfil automático aplicado", "&lt;Cinema&gt;")
        notices.transition(dict(ok=True, automatic="cinema", changed=[]), match, "cinema", settings)
        self.assertEqual(notify.call_count, 3)
        notices.transition(dict(ok=True, automatic=None, changed=["mode"]), None, "cinema", settings)
        self.assertEqual(notify.call_args.args[0], "Áudio restaurado")

    def test_history_is_opt_in_and_honors_retention(self):
        from manager import read, save

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = base / "context-monitor.json"
            event = {"kind": "failed", "code": "offline"}
            self.assertEqual(history(base, base, read, save, event=event), [])
            self.assertFalse((base / "context-history.json").exists())
            save(config, dict(DEFAULT_SETTINGS, history=True, retention=1))
            with patch("context_monitor.time.time", return_value=100000):
                first = history(base, base, read, save, event=event)
                self.assertEqual(first, [dict(event, at=100000)])
            with patch("context_monitor.time.time", return_value=100005):
                self.assertEqual(history(base, base, read, save, event=event), first)
            with patch("context_monitor.time.time", return_value=186401):
                self.assertEqual(history(base, base, read, save), [])
                history(base, base, read, save, event={"kind": "manual"})
            self.assertEqual(history(base, base, read, save, clear=True), [])
            self.assertFalse((base / "context-history.json").exists())
