from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import context_automation as automation


class AutomationTests(unittest.TestCase):
    def test_layered_profiles_restore_original_values(self):
        _, _, music = automation.plan({"mode": "off", "audio_mode": 8}, {}, {"mode": "anc"})
        change, _, meeting = automation.plan({"mode": "anc", "audio_mode": 8}, music,
                                              {"mode": "anc", "audio_mode": 9})
        self.assertEqual(change, {"audio_mode": 9})
        change, _, music = automation.plan({"mode": "anc", "audio_mode": 9}, meeting, {"mode": "anc"})
        self.assertEqual(change, {"audio_mode": 8})
        change, _, restored = automation.plan({"mode": "anc", "audio_mode": 8}, music, {})
        self.assertEqual(change, {"mode": "off"})
        self.assertFalse(restored["expected"])

    def test_manual_state_and_hazardous_keys(self):
        for key, value in (("hires", 0), ("source", 1), ("safesound", 0), ("volume", 80)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                automation.approved({key: value})
        _, _, journal = automation.plan({"mode": "off"}, {}, {"mode": "anc"})
        with self.assertRaises(ValueError):
            automation.plan({"mode": "ambient"}, journal, {})

    def test_unconfirmed_write_journal_and_protection(self):
        _, pending, _ = automation.plan({"mode": "off", "safesound": 0}, {},
                                         {"mode": "anc", "safesound": 1})
        change, _, _ = automation.plan({"mode": "off", "safesound": 1}, pending, {})
        self.assertEqual(change, {})

    def test_effects_restore_across_rules(self):
        original = dict(output="Daily", input="Direct", bypass=False,
                        presets={"input": ["Direct", "Meeting"], "output": ["Daily", "Cinema"]})
        changes, _, saved = automation.plan_effects(original, {}, {"output": "Cinema"}, "anc")
        self.assertEqual(changes, {"output": "Cinema"})
        changes, _, saved = automation.plan_effects(dict(original, output="Cinema"), saved,
                                                      {"input": "Meeting"}, "anc")
        self.assertEqual(changes, {"output": "Daily", "input": "Meeting"})
        self.assertEqual(automation.plan_effects(dict(original, input="Meeting"), saved, {}, "off")[0],
                         {"input": "Direct"})
        with self.assertRaises(ValueError):
            automation.plan_effects(dict(original, output=""), {}, {"output": "Cinema"}, "anc")
        with self.assertRaises(ValueError):
            automation.plan_effects(original, {}, {"output": "AKG N9 Hybrid - AutoEq ANC",
                                                    "eq_condition": "anc"}, "off")
