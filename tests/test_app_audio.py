from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import app_audio


class AppAudioTests(unittest.TestCase):
    def test_hidden_processing_streams_and_unsafe_destinations(self):
        def item(app):
            return {"index": 17, "sink": 8, "volume": {"left": {"value": 65536}},
                    "properties": {"application.name": app, "object.serial": 34}}

        sinks = [{"index": 8, "name": "usb", "properties": {"device.api": "alsa", "device.class": "sound"}},
                 {"index": 9, "name": "loopback", "properties": {"node.virtual": "true"}}]
        streams = app_audio.identify_streams([item("Easy Effects"), item("Player")], sinks, "1-2-3")
        self.assertEqual([stream["token"] for stream in streams], ["1-2-3:playback:17:34"])
        self.assertEqual(app_audio.destinations(sinks), [{"name": "usb", "label": "usb"}])

    def test_route_keeps_original_output_and_external_route(self):
        token = "1-2-3:playback:17:34"
        sinks = [{"name": name} for name in ("usb", "speakers", "hdmi")]
        state = {"token": token, "device": "usb", "volume": 60}
        routes = {}

        def move(*args):
            state["device"] = args[-1]

        def persist(update):
            routes.clear()
            routes.update(update)

        def run(op, **kwargs):
            return app_audio.operate(dict(op=op, token=token, **kwargs), dict(routes), persist)

        with patch.object(app_audio, "snapshot", side_effect=lambda _: ([dict(state)], sinks)), \
             patch.object(app_audio, "server_generation", return_value="1-2-3"), \
             patch.object(app_audio, "pulse", side_effect=move) as command:
            run("system_app_route", value="speakers")
            run("system_app_route", value="hdmi")
            self.assertEqual(routes[token]["original"], "usb")
            state["device"] = "speakers"
            with self.assertRaises(ValueError):
                run("system_app_restore")
            self.assertEqual(command.call_count, 2)
            state["device"] = "hdmi"
            run("system_app_restore")
            self.assertEqual(state["device"], "usb")
            self.assertEqual(routes, {})

    def test_stale_server_token_never_writes(self):
        stream = {"token": "1-2-3:playback:17:34"}
        with patch.object(app_audio, "snapshot", return_value=([stream], [])), \
             patch.object(app_audio, "server_generation", return_value="1-2-4"), \
             patch.object(app_audio, "pulse") as command:
            with self.assertRaises(ValueError):
                app_audio.operate(dict(op="system_app_mute", token=stream["token"], value=True), {}, lambda _: None)
            command.assert_not_called()

    def test_capture_excludes_monitors_and_processing_streams(self):
        devices = [
            {"index": 1, "name": "usb_mic", "properties": {"device.api": "alsa", "device.class": "sound"}},
            {"index": 2, "name": "usb.monitor", "properties": {"device.api": "alsa", "device.class": "sound"}},
            {"index": 3, "name": "easyeffects_source", "properties": {"node.virtual": True}},
        ]
        stream = {"index": 24, "source": 1, "mute": True, "volume": {"mono": {"value": 32768}},
                  "properties": {"application.name": "Call", "object.serial": 200}}
        names = [item["name"] for item in app_audio.destinations(devices, "capture")]
        self.assertEqual(names, ["usb_mic", "easyeffects_source"])
        result, = app_audio.identify_streams([stream], devices, "1-2-3", "capture")
        self.assertEqual(result["device"], "usb_mic")
        self.assertEqual(result["token"], "1-2-3:capture:24:200")
        self.assertTrue(result["muted"])

    def test_event_filter_ignores_clients_and_other_direction(self):
        self.assertTrue(app_audio.relevant_event(b"Event 'change' on source-output #24", "capture"))
        self.assertTrue(app_audio.relevant_event(b"Event 'remove' on sink-input #24", "playback"))
        self.assertFalse(app_audio.relevant_event(b"Event 'change' on source #4", "playback"))
        self.assertFalse(app_audio.relevant_event(b"Event 'new' on client #3", "capture"))
