import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import autoeq


class AutoEqTests(unittest.TestCase):
    def test_build_and_preserve(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory)
            sources = ROOT / "audio/autoeq"
            autoeq.install(sources, config)
            for condition, (name, gain) in autoeq.PRESETS.items():
                with self.subTest(condition=condition):
                    path = config / "easyeffects/output" / f"{name}.json"
                    equalizer = json.loads(path.read_text())["output"]["equalizer#0"]
                    self.assertEqual(equalizer["input-gain"], gain)
                    self.assertEqual(len(equalizer["left"]), 10)
                    self.assertEqual(equalizer["left"], equalizer["right"])
                    path.write_text("custom")
            output = config / "easyeffects/output"
            nightly = json.loads((output / "AKG N9 Hybrid - AutoEq ANC - Cinema Noturno.json").read_text())["output"]
            self.assertEqual(nightly["compressor#0"]["makeup"], 0)
            self.assertEqual(nightly["equalizer#0"]["num-bands"], 12)
            self.assertLess(nightly["equalizer#0"]["input-gain"], -2.6)
            for path in config.rglob("*.json"):
                path.write_text("custom")
            autoeq.install(sources, config)
            self.assertTrue(all(path.read_text() == "custom" for path in config.rglob("*.json")))
