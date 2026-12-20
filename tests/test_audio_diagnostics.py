import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import audio_diagnostics as diagnostics


def node(identifier, media, **props):
    return {"id": identifier, "type": "PipeWire:Interface:Node",
            "info": {"props": {"media.class": media, **props}}}


def link(source, sink, state="active"):
    return {"type": "PipeWire:Interface:Link",
            "info": {"output-node-id": source, "input-node-id": sink, "state": state}}


class AudioDiagnosticsTests(unittest.TestCase):
    def test_distinguishes_direct_processed_and_inactive_routes(self):
        device = {"id": 50, "type": "PipeWire:Interface:Device", "info": {
            "props": {"device.vendor.id": "0x0ecb", "device.product.id": "0x20d9"}}}
        objects = [
            device, node(1, "Audio/Sink", **{"device.id": 50}),
            node(2, "Audio/Source", **{"device.id": 50}),
            node(3, "Audio/Sink", **{"node.name": "easyeffects_sink", "client.id": 30}),
            node(4, "Audio/Source/Virtual", **{"node.name": "easyeffects_source", "client.id": 30}),
            node(5, "Stream/Output/Audio", **{"media.name": "Private podcast title"}),
            node(6, "Stream/Output/Audio"), node(7, "Stream/Input/Audio"),
            node(8, "Stream/Output/Audio", **{"client.id": 30}),
            node(9, "Audio/Source"),
            link(5, 3), link(3, 8), link(8, 1), link(6, 1, "paused"),
            link(9, 4), link(4, 7),
        ]
        report = diagnostics.graph_report(objects)
        self.assertEqual(report["playback"]["streams"], 2)
        self.assertEqual(report["playback"]["active"]["via_effects"], 1)
        self.assertEqual(report["playback"]["active"]["direct"], 0)
        self.assertEqual(report["playback"]["connected"]["direct"], 1)
        self.assertTrue(report["capture"]["other_source_feeds_effects"])
        self.assertEqual(report["capture"]["active"]["via_effects"], 0)
        self.assertNotIn("Private podcast title", json.dumps(report))

    def test_paused_connector_is_not_active_playback(self):
        graph = diagnostics.graph_report([
            {"id": 50, "type": "PipeWire:Interface:Device", "info": {"props": {
                "device.vendor.id": "0x0ecb", "device.product.id": "0x20d9"}}},
            node(1, "Audio/Sink", **{"device.id": 50}),
            node(3, "Audio/Sink", **{"node.name": "easyeffects_sink"}),
            node(5, "Stream/Output/Audio"),
            link(5, 3), link(3, 1, "paused"),
        ])
        self.assertEqual(graph["playback"]["connected"]["via_effects"], 1)
        self.assertEqual(graph["playback"]["active"]["via_effects"], 0)

    def test_measurement_uses_only_active_driver_quantum(self):
        header = "S   ID  QUANT   RATE    WAIT    BUSY   W/Q   B/Q  ERR FORMAT           NAME"
        body = [
            "R  138   2048  48000   8.0us  10.0us  0.00  0.00    0    S24LE 2 48000 akg",
            "R  127      0      0 102.9us   9.7us  0.00  0.00    0     F32P 2 48000  + effects",
            "R  143   8192  44100  24.4us  64.9us  0.00  0.00    0    S16LE 2 44100  + app",
            "R  138   2048  48000   8.0us  12.0us  0.00  0.00    1    S24LE 2 48000 stale",
        ]
        targets = {138: ("akg_output", 1000, "akg"), 127: ("effects_output", 1001, "effects")}
        frames = diagnostics.measurement_frames("\n".join([header, *body]), targets)
        self.assertEqual(len(frames[138]), 1)
        self.assertAlmostEqual(frames[138][0][0], 42.6667, places=3)
        self.assertEqual(frames[127], [(None, 9.7, 0)])
        self.assertNotIn(143, frames)

    def test_measurement_discards_replaced_node_identity(self):
        from unittest.mock import patch

        core = {"type": "PipeWire:Interface:Core", "info": {"cookie": 9}}
        before = [core, node(3, "Audio/Sink", **{"node.name": "easyeffects_sink", "object.serial": 10})]
        after = [core, node(3, "Audio/Sink", **{"node.name": "easyeffects_sink", "object.serial": 11})]
        counter = "S   ID  QUANT   RATE    WAIT    BUSY   W/Q   B/Q  ERR FORMAT           NAME\n"
        counter += "R    3   2048  48000   8.0us  10.0us  0.00  0.00    0    S24LE 2 48000 easyeffects_sink\n"
        with patch.object(diagnostics.system_audio, "command", side_effect=[json.dumps(before), json.dumps(after)]), \
             patch.object(diagnostics.subprocess, "run") as measure:
            measure.return_value.stdout = counter
            self.assertEqual(diagnostics.measure(), {"frames_requested": 5, "nodes": [], "stable_devices": False})
