import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import system_audio


class AudioTests(unittest.TestCase):
    def test_resolves_device_at_write_time(self):
        with patch.object(system_audio, "devices", return_value=[{"name": "akg", "id": "42"}]),              patch.object(system_audio, "command") as command,              patch.object(system_audio, "status", return_value={"ok": True}):
            system_audio.operate(dict(op="system_default", direction="output", value="akg"))
            command.assert_called_once_with("wpctl", "set-default", "42")

    def test_comparison_requires_current_state_and_confirms_after_write(self):
        on_write = Mock()
        with patch.object(system_audio, "effects", return_value="1") as socket:
            result = system_audio.compare(True, False, on_write)
            self.assertEqual(result, dict(ok=False, state="changed", effects={"bypass": True}))
            socket.assert_called_once_with("get_global_bypass")
            on_write.assert_not_called()
        with patch.object(system_audio, "effects", side_effect=["2", None, "2", "1"]) as socket, \
             patch.object(system_audio.time, "sleep"):
            self.assertEqual(system_audio.compare(True, False, on_write), dict(ok=True, effects={"bypass": True}))
            self.assertEqual(socket.call_args_list, [
                call("get_global_bypass"), call("global_bypass:1", reply=False),
                call("get_global_bypass"), call("get_global_bypass"),
            ])
            on_write.assert_called_once()
        with patch.object(system_audio, "effects", side_effect=["2", None, "2", "2", "2", "2", "2"]), \
             patch.object(system_audio.time, "sleep"):
            self.assertEqual(system_audio.compare(True, False),
                             dict(ok=False, state="unconfirmed", effects={"bypass": False}))

    def test_rejects_unsafe_value(self):
        with patch.object(system_audio, "command") as command:
            with self.assertRaises(ValueError):
                system_audio.operate(dict(op="system_volume", direction="input", value=101))
            command.assert_not_called()
