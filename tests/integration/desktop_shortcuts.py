#!/usr/bin/python3
"""Launch a packaged desktop action through GIO against the simulated N9Ctrl."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from gi.repository import GioUnix

ROOT = Path(__file__).resolve().parents[2]


def check_action(root):
    target = root / "data/akg-n9-manager"
    shutil.copytree(ROOT / "backend", target)
    for name in ("catalog", "demo", "preferences", "profiles"):
        shutil.copy2(ROOT / f"package/contents/data/{name}.json", target / f"{name}.json")
    for folder in ("data", "state", "run"):
        (root / folder).mkdir(exist_ok=True)
    os.environ.update(XDG_DATA_HOME=str(root / "data"), XDG_STATE_HOME=str(root / "state"),
                      XDG_RUNTIME_DIR=str(root / "run"), AKG_FAKE_STATE=str(root / "headset.json"))
    config = root / "state/akg-n9-manager/device/context-monitor.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"executable": str(ROOT / "tests/fake_n9ctrl.py")}))
    manager = target / "manager.py"
    subprocess.run([manager, "--install-shortcuts"], check=True)
    desktop, = (root / "data/applications").glob("*.desktop")
    if shutil.which("desktop-file-validate"):
        subprocess.run(["desktop-file-validate", desktop], check=True)
    info = GioUnix.DesktopAppInfo.new_from_filename(str(desktop))
    before = json.loads(subprocess.check_output([manager, "--shortcut", "battery"], text=True))
    assert before["shortcutMessage"].endswith("100%")
    assert not (root / "headset.json").exists()
    assert "cycle-noise" in info.list_actions()
    info.launch_action("cycle-noise", None)
    cache = root / "run/akg-n9-manager/cache.json"
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if cache.is_file() and json.loads(cache.read_text())["values"]["mode"] == "ambient":
            return
        time.sleep(0.05)
    raise RuntimeError("A ação não confirmou o modo ambiente")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="akg atalhos ") as directory:
        check_action(Path(directory))
    print("Ação desktop executada e modo ambiente confirmado no N9Ctrl simulado.")
