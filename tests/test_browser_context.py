import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import browser_context
import context_detector


def frame(value):
    data = json.dumps(value).encode()
    return browser_context.FRAME.pack(len(data)) + data


class BrowserContextTests(unittest.TestCase):
    def test_native_message_accepts_only_service_identifiers(self):
        allowed = browser_context.allowlist()
        self.assertEqual(browser_context.message(io.BytesIO(frame({"playing": ["netflix"]})), allowed), ["netflix"])
        for payload in ({"playing": ["https://www.netflix.com/watch/123"]},
                        {"playing": ["netflix"], "title": "Private"}, {"playing": [None]}):
            with self.assertRaises(ValueError):
                browser_context.message(io.BytesIO(frame(payload)), allowed)
        with self.assertRaises(ValueError):
            browser_context.message(io.BytesIO(browser_context.FRAME.pack(1025)), allowed)
        with self.assertRaises(ValueError):
            browser_context.message(io.BytesIO(frame({"playing": ["netflix"]})[:-1]), allowed)

    def test_native_process_publishes_leased_signal_and_removes_it_on_disconnect(self):
        with tempfile.TemporaryDirectory() as runtime, patch.dict(os.environ, {"XDG_RUNTIME_DIR": runtime}):
            child = subprocess.Popen([sys.executable, browser_context.__file__], stdin=subprocess.PIPE)
            try:
                with child.stdin:
                    child.stdin.write(frame({"playing": ["netflix"]}))
                    child.stdin.flush()
                    for _ in range(100):
                        if browser_context.signals_now():
                            break
                        time.sleep(0.01)
                    rules = context_detector.validate_rules([
                        dict(name="Cinema", apps="netflix", signal="streaming", profile="cinema", priority=70),
                    ])
                    self.assertEqual(context_detector.choose(rules, browser_context.signals_now())["profile"], "cinema")
                    entry, = browser_context.directory().glob("stream-*.json")
                    old = time.time() - browser_context.LEASE - 1
                    os.utime(entry, (old, old))
                    self.assertEqual(browser_context.signals_now(), set())
            finally:
                self.assertEqual(child.wait(timeout=5), 0)
            self.assertEqual(list(browser_context.directory().iterdir()), [])

    def test_manifest_permissions_match_services(self):
        manifest = json.loads((browser_context.BROWSER / "manifest.json").read_text())
        services = json.loads((browser_context.BROWSER / "services.json").read_text())
        self.assertEqual(set(manifest["host_permissions"]), {f"https://{host}/*" for host in services})
        self.assertNotIn("tabs", manifest["permissions"])
