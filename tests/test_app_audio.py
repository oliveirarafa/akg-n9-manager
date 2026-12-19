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
        streams = app_audio.playback([item("Easy Effects"), item("Player")], sinks, "1-2-3")
        self.assertEqual([stream["token"] for stream in streams], ["1-2-3:17:34"])
        self.assertEqual(app_audio.destinations(sinks), [{"name": "usb", "label": "usb"}])

    def test_route_keeps_original_output_and_external_route(self):
        token = "1-2-3:17:34"
        sinks = [{"name": name} for name in ("usb", "speakers", "hdmi")]
        state = {"token": token, "sink": "usb", "volume": 60}
        routes = {}

        def move(*args):
            state["sink"] = args[-1]

        def persist(update):
            routes.clear()
            routes.update(update)

        def run(op, **kwargs):
            return app_audio.operate(dict(op=op, token=token, **kwargs), dict(routes), persist)

        with patch.object(app_audio, "snapshot", side_effect=lambda: ([dict(state)], sinks)), \
             patch.object(app_audio, "server_generation", return_value="1-2-3"), \
             patch.object(app_audio, "pulse", side_effect=move) as command:
            run("system_app_route", value="speakers")
            run("system_app_route", value="hdmi")
            self.assertEqual(routes[token]["original"], "usb")
            state["sink"] = "speakers"
            with self.assertRaises(ValueError):
                run("system_app_restore")
            self.assertEqual(command.call_count, 2)
            state["sink"] = "hdmi"
            run("system_app_restore")
            self.assertEqual(state["sink"], "usb")
            self.assertEqual(routes, {})

    def test_stale_server_token_never_writes(self):
        stream = {"token": "1-2-3:17:34"}
        with patch.object(app_audio, "snapshot", return_value=([stream], [])), \
             patch.object(app_audio, "server_generation", return_value="1-2-4"), \
             patch.object(app_audio, "pulse") as command:
            with self.assertRaises(ValueError):
                app_audio.operate(dict(op="system_app_mute", token=stream["token"], value=True), {}, lambda _: None)
            command.assert_not_called()
