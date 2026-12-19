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
            autoeq.install(sources, config)
            self.assertTrue(all(path.read_text() == "custom" for path in config.rglob("*.json")))
