"""Convert the pinned AutoEq exports into EasyEffects output presets."""
from copy import deepcopy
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


# Optional tonal changes on top of the ANC correction. These are listening
# preferences, with gains in dB and frequencies in Hz.
VOICINGS = {
    "Gaming Competitive": [("LSC", 170, -2.0, 0.70), ("PK", 2400, 1.0, 0.90)],
    "Gaming Immersive": [("LSC", 95, 2.0, 0.70), ("PK", 2200, 0.8, 0.90)],
    "Cinema": [("LSC", 90, 2.0, 0.70), ("PK", 2100, 1.0, 0.90)],
    "Cinema Noturno": [("LSC", 120, -1.5, 0.70), ("PK", 2100, 1.0, 0.90)],
    "Music Bass": [("LSC", 95, 2.0, 0.70)],
    "Music Vocal": [("PK", 1800, 1.4, 0.90), ("LSC", 180, -1.0, 0.70)],
    "Music Rock": [("PK", 2800, 1.2, 1.00), ("LSC", 110, 1.0, 0.70)],
    "Music Electronic": [("LSC", 75, 2.0, 0.70), ("HSC", 6500, 0.8, 0.70)],
    "Meeting": [("LSC", 170, -2.5, 0.70), ("PK", 1800, 1.4, 0.90)],
}


def activity_presets(base):
    for name, filters in VOICINGS.items():
        preset = deepcopy(base)
        output = preset["output"]
        equalizer = output["equalizer#0"]
        for kind, frequency, gain, quality in filters:
            index = equalizer["num-bands"]
            band = dict(type=FILTER_TYPES[kind], frequency=frequency, gain=gain, q=quality,
                        mode="RLC (BT)", slope="x1", width=4.0, mute=False, solo=False)
            for channel in ("left", "right"):
                equalizer[channel][f"band{index}"] = band
            equalizer["num-bands"] += 1
            equalizer["input-gain"] -= max(0, gain)
        if name == "Cinema Noturno":
            output["plugins_order"].append("compressor#0")
            output["compressor#0"] = {
                "bypass": False, "threshold": -20.0, "ratio": 2.0, "attack": 15.0,
                "release": 180.0, "makeup": 0.0, "input-gain": 0.0,
                "output-gain": 0.0, "sidechain": {"lookahead": 0.0},
            }
        yield "output", f"AKG N9 Hybrid - AutoEq ANC - {name}", preset

    yield "input", "AKG N9 Hybrid - Meeting RNNoise", {
        "input": {"blocklist": [], "plugins_order": ["rnnoise#0"], "rnnoise#0": {
            "bypass": False, "input-gain": 0.0, "output-gain": 0.0, "model-name": "",
        }},
    }
    yield "input", "AKG N9 Hybrid - Meeting Direto", {
        "input": {"blocklist": [], "plugins_order": []},
    }


def install(sources, config):
    bases = {condition: build((sources / f"{condition}.txt").read_text(), headroom)
             for condition, (_, headroom) in PRESETS.items()}
    presets = [("output", name, bases[condition]) for condition, (name, _) in PRESETS.items()]
    presets.extend(activity_presets(bases["anc"]))
    for pipeline, name, preset in presets:
        folder = config / "easyeffects" / pipeline
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}.json"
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
