import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import system_audio


class AudioTests(unittest.TestCase):
    def test_resolves_device_at_write_time(self):
        with patch.object(system_audio, "devices", return_value=[{"name": "akg", "id": "42"}]),              patch.object(system_audio, "command") as command,              patch.object(system_audio, "status", return_value={"ok": True}):
            system_audio.operate(dict(op="system_default", direction="output", value="akg"))
            command.assert_called_once_with("wpctl", "set-default", "42")

    def test_rejects_unsafe_value(self):
        with patch.object(system_audio, "command") as command:
            with self.assertRaises(ValueError):
                system_audio.operate(dict(op="system_volume", direction="input", value=101))
            command.assert_not_called()
