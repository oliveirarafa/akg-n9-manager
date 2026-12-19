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
