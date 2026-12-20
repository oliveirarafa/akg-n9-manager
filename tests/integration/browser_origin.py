#!/usr/bin/python3
"""Exercise the real Brave Origin extension and native host with a local audio page."""

import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import browser_context
import context_detector


class LocalPage(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"""<!doctype html><script>
const context = new AudioContext();
const tone = context.createOscillator();
const gain = context.createGain();
gain.gain.value = 0.05;
tone.connect(gain).connect(context.destination);
tone.start();
setTimeout(() => context.close(), 5000);
</script>""")

    def log_message(self, *_):
        pass


def wait_for(condition, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := condition():
            return result
        time.sleep(0.1)
    raise TimeoutError("A condição esperada não ocorreu no navegador de teste")


def prepare(root):
    extension = root / "extension"
    shutil.copytree(ROOT / "browser", extension)
    manifest_path = extension / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["host_permissions"] = ["http://127.0.0.1/*"]
    manifest_path.write_text(json.dumps(manifest))
    (extension / "services.json").write_text('{"127.0.0.1":"netflix"}')
    worker = extension / "worker.js"
    worker.write_text(worker.read_text().replace('url.protocol === "https:"', 'url.protocol === "http:"'))

    digest = hashlib.sha256(os.fsencode(extension)).hexdigest()[:32]
    extension_id = "".join(chr(ord("a") + int(digit, 16)) for digit in digest)
    config = root / "config"
    runtime = root / "runtime"
    runtime.mkdir()
    profile = config / "BraveSoftware" / "Brave-Origin"
    host_dir = root / "backend"
    host_dir.mkdir()
    host = host_dir / "browser_context.py"
    shutil.copy2(ROOT / "backend" / host.name, host)
    shutil.copytree(ROOT / "browser", host_dir / "browser")
    host.chmod(0o700)
    config_path = profile / "NativeMessagingHosts" / "io.github.akgn9manager.streaming.json"
    config_path.parent.mkdir(parents=True)
    config_path.write_text(json.dumps(dict(
        name="io.github.akgn9manager.streaming", description="Local streaming test",
        path=str(host), type="stdio", allowed_origins=[f"chrome-extension://{extension_id}/"])))
    return extension, config, runtime, profile


def check_browser(executable, root):
    extension, config, runtime, profile = prepare(root)
    rules = context_detector.validate_rules([
        dict(name="Cinema", apps="netflix", signal="streaming", profile="cinema", priority=70),
    ])
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), LocalPage) as server, (root / "browser.log").open("w+") as log:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        environment = dict(os.environ, XDG_CONFIG_HOME=str(config), XDG_RUNTIME_DIR=str(runtime))
        with patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(runtime)}):
            child = subprocess.Popen([
                executable, "--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-gpu",
                "--disable-background-networking", "--remote-debugging-port=0", "--autoplay-policy=no-user-gesture-required",
                f"--user-data-dir={profile}", f"--load-extension={extension}", "about:blank",
            ], env=environment, stdout=log, stderr=log)
            try:
                devtools = profile / "DevToolsActivePort"
                wait_for(devtools.is_file, 15)
                port = devtools.read_text().splitlines()[0]
                endpoint = f"http://127.0.0.1:{port}/json"
                url = urllib.parse.quote(f"http://127.0.0.1:{server.server_port}/", safe="")
                for close_tab in (False, True):
                    request = urllib.request.Request(f"{endpoint}/new?{url}", method="PUT")
                    with urllib.request.urlopen(request, timeout=5) as response:
                        tab = json.load(response)["id"]
                    match = wait_for(lambda: context_detector.choose(rules, browser_context.signals_now()), 10)
                    if match["profile"] != "cinema":
                        raise RuntimeError(f"Perfil inesperado: {match}")
                    if close_tab:
                        with urllib.request.urlopen(f"{endpoint}/close/{tab}", timeout=5):
                            pass
                    wait_for(lambda: not browser_context.signals_now(), 10)
            except (OSError, RuntimeError):
                log.seek(0)
                print(log.read()[-3000:], file=sys.stderr)
                raise
            finally:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) == 2 else "/opt/brave.com/brave-origin/brave"
    with tempfile.TemporaryDirectory(prefix="akg-browser-test-") as directory:
        check_browser(executable, Path(directory))
    print("Brave Origin: regra Cinema detectada durante áudio local e removida ao parar ou fechar a aba.")
