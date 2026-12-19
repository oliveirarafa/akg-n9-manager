import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from context_monitor import DEFAULT_SETTINGS, PipeWireEvents, Stability, validate_settings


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
