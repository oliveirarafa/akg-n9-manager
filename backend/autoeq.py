"""Convert the pinned AutoEq exports into EasyEffects output presets."""
import json
import os
from pathlib import Path
import re

PRESETS = {
    "anc": ("AKG N9 Hybrid - AutoEq ANC", -2.6),
    "studio": ("AKG N9 Hybrid - AutoEq ANC Studio", -2.0),
}
FILTER_TYPES = {"LSC": "Lo-shelf", "HSC": "Hi-shelf", "PK": "Bell"}
FILTER = re.compile(r"Filter \d+: ON (LSC|HSC|PK) Fc (\d+) Hz Gain (-?[\d.]+) dB Q ([\d.]+)")


def build(source, headroom):
    preamp, *lines = source.splitlines()
    match = re.fullmatch(r"Preamp: (-[\d.]+) dB", preamp)
    if not match or len(lines) != 10:
        raise ValueError("Unexpected AutoEq export")
    bands = {}
    for index, line in enumerate(lines):
        match_filter = FILTER.fullmatch(line)
        if not match_filter:
            raise ValueError("Unsupported AutoEq filter")
        kind, frequency, gain, quality = match_filter.groups()
        bands[f"band{index}"] = dict(
            type=FILTER_TYPES[kind], frequency=float(frequency), gain=float(gain),
            q=float(quality), mode="RLC (BT)", slope="x1", width=4.0, mute=False, solo=False,
        )
    equalizer = {
        "input-gain": min(float(match[1]), headroom), "output-gain": 0.0,
        "balance": 0.0, "bypass": False, "decramp": "Off", "mode": "IIR",
        "num-bands": len(bands), "split-channels": False, "left": bands, "right": bands,
        "pitch-left": 0.0, "pitch-right": 0.0,
    }
    return {"output": {"blocklist": [], "plugins_order": ["equalizer#0"], "equalizer#0": equalizer}}


def install(sources, config):
    output = config / "easyeffects/output"
    output.mkdir(parents=True, exist_ok=True)
    for condition, (name, headroom) in PRESETS.items():
        preset = build((sources / f"{condition}.txt").read_text(), headroom)
        path = output / f"{name}.json"
        try:
            with path.open("x", encoding="utf-8") as destination:
                json.dump(preset, destination, indent=2)
                destination.write("\n")
            print(f"Preset instalado: {path.name}")
        except FileExistsError:
            print(f"Preset existente preservado: {path.name}")


if __name__ == "__main__":
    import sys

    import shutil
    import subprocess

    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    flatpak = Path.home() / ".var/app/com.github.wwmm.easyeffects/data"
    if not shutil.which("easyeffects") and shutil.which("flatpak"):
        available = subprocess.run(["flatpak", "info", "com.github.wwmm.easyeffects"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if available.returncode == 0:
            data = flatpak
    install(Path(sys.argv[1]), data)
