from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import context_detector as detector
from kwin_context import window_signals


class ContextTests(unittest.TestCase):
    def test_fullscreen_requires_focused_app_and_can_be_combined_with_playback(self):
        rule = dict(name="Jogo ativo", signal="fullscreen", apps="org.example.game",
                    second=dict(signal="playback", apps="game"), operator="all",
                    profile="gaming-immersive", priority=80)
        rules = detector.validate_rules([rule])
        fullscreen = window_signals("org.example.Game.desktop", True)
        self.assertEqual(fullscreen, {("focus", "org.example.game"), ("fullscreen", "org.example.game")})
        self.assertIsNone(detector.choose(rules, fullscreen))
        playback = {("playback", "game")}
        self.assertEqual(detector.choose(rules, fullscreen | playback)["profile"], "gaming-immersive")
        self.assertIsNone(detector.choose(rules, window_signals("org.example.Game", False) | playback))
        self.assertEqual(window_signals("", True), set())
        self.assertEqual(window_signals("private/title", True), set())

    def test_open_windows_are_independent_of_focus(self):
        rule = dict(name="Aplicativo aberto", apps="org.kde.konsole", signal="open",
                    profile="focus", priority=40)
        rules = detector.validate_rules([rule])
        opened = ["org.kde.konsole.desktop", "org.kde.konsole", "invalid/path"]
        signals = window_signals("org.kde.dolphin", False, opened)
        self.assertEqual(signals, {("focus", "org.kde.dolphin"), ("open", "org.kde.konsole")})
        self.assertEqual(detector.choose(rules, signals)["profile"], "focus")
        self.assertIsNone(detector.choose(rules, window_signals("org.kde.dolphin", False)))

    def test_rule_timing_is_optional_and_validated(self):
        rule = dict(name="Filme", apps="netflix", signal="streaming", profile="cinema", priority=70)
        timing = dict(activation=0, release=120, hold=300)
        signals = {("streaming", "netflix")}
        old = detector.validate_rules([rule])
        self.assertNotIn("timing", old[0])
        custom = detector.validate_rules([dict(rule, timing=timing)])
        self.assertEqual(detector.choose(custom, signals)["timing"], timing)
        for invalid in (dict(timing, activation=True), dict(timing, release=121),
                        dict(timing, hold=-1), {"activation": 0}, [0, 0, 0]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                detector.validate_rules([dict(rule, timing=invalid)])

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

    def test_and_or_battery_and_midnight_window(self):
        original = detector.DEFAULT_RULES[0]
        rule = dict(original, second={"apps": "elisa", "signal": "mpris"}, operator="all",
                    batteryBelow=30, hours=["22:00", "06:00"])
        rules = detector.validate_rules([rule])
        signals = {("capture", "zoom"), ("mpris", "elisa")}
        result = detector.choose(rules, signals, battery=29, clock="02:00")
        self.assertEqual({item["app"] for item in result["evidence"]}, {"zoom", "elisa"})
        self.assertIsNone(detector.choose(rules, signals, battery=None, clock="02:00"))
        self.assertIsNone(detector.choose(rules, signals, battery=30, clock="02:00"))
        self.assertIsNone(detector.choose(rules, signals, battery=29, clock="13:00"))
        self.assertIsNone(detector.choose(rules, {("mpris", "elisa")}, battery=29, clock="02:00"))
        any_rules = detector.validate_rules([dict(rule, operator="any")])
        result = detector.choose(any_rules, {("mpris", "elisa")}, battery=29, clock="02:00")
        self.assertEqual(result["signal"], "mpris")

    def test_limit_only_and_stale_battery(self):
        original = detector.DEFAULT_RULES[0]
        rule = detector.validate_rules([dict(original, signal="limits", apps="", batteryBelow=15)])
        self.assertIsNone(detector.choose(rule, set(), clock="02:00"))
        result = detector.choose(rule, set(), battery=14, clock="02:00")
        self.assertEqual(result["evidence"], [{"signal": "limite", "app": "Bateria"}])
        reading = dict(state="connected", values={"battery": 11}, attempt=500.0)
        self.assertEqual(detector.fresh_battery(reading, now=590), 11)
        self.assertIsNone(detector.fresh_battery(reading, now=621))
