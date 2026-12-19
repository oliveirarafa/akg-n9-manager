from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import context_detector as detector


class ContextTests(unittest.TestCase):
    def test_requires_running_stream_and_known_capture_app(self):
        def node(app, state):
            return {"type": "PipeWire:Interface:Node", "info": {"state": state, "props": {
                "media.class": "Stream/Input/Audio", "application.process.binary": app,
                "media.name": "private title",
            }}}

        signals = detector.pipewire_signals([node("Zoom", "idle"), node("Brave", "running")])
        self.assertEqual(signals, {("capture", "brave")})
        self.assertIsNone(detector.choose(detector.DEFAULT_RULES, signals))

    def test_priority_and_return_to_music(self):
        playing = {("mpris", "spotify"), ("playback", "steam"), ("capture", "zoom")}
        self.assertEqual(detector.choose(detector.DEFAULT_RULES, playing)["profile"], "meeting-direct")
        playing.remove(("capture", "zoom"))
        self.assertEqual(detector.choose(detector.DEFAULT_RULES, playing)["profile"], "music-measured")

    def test_invalid_priority_and_stable_ties(self):
        rule = dict(detector.DEFAULT_RULES[0], priority=True)
        with self.assertRaises(ValueError):
            detector.validate_rules([rule])
        first, second = detector.DEFAULT_RULES[:2]
        rules = detector.validate_rules([first, dict(second, priority=first["priority"])])
        match = detector.choose(rules, {("capture", "zoom"), ("playback", "rpcs3")})
        self.assertEqual(match["rule"], first["name"])
