#!/usr/bin/python3
"""Verify A/B against EasyEffects on a private PipeWire session."""

from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import autoeq
import manager
import system_audio


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def wait_for(predicate):
    end = time.monotonic() + 10
    while time.monotonic() < end:
        if result := predicate():
            return result
        time.sleep(0.1)
    raise TimeoutError("O servidor isolado não respondeu")


def run(root):
    for name in ("runtime", "config", "data", "state", "cache"):
        (root / name).mkdir(mode=0o700)
    os.environ.update(XDG_RUNTIME_DIR=str(root / "runtime"), PIPEWIRE_RUNTIME_DIR=str(root / "runtime"),
                      XDG_CONFIG_HOME=str(root / "config"), XDG_DATA_HOME=str(root / "data"),
                      XDG_STATE_HOME=str(root / "state"), XDG_CACHE_HOME=str(root / "cache"),
                      QT_QPA_PLATFORM="offscreen")
    with ExitStack() as resources:
        log = resources.enter_context((root / "audio.log").open("w+"))

        def launch(*args):
            child = subprocess.Popen(args, stdout=log, stderr=log)
            resources.callback(stop, child)

        try:
            launch("pipewire")
            wait_for((root / "runtime/pipewire-0").is_socket)
            autoeq.install(ROOT / "audio/autoeq", root / "data")
            launch("easyeffects", "--service-mode")
            wait_for(system_audio.comparison_status)
            source = root / "Cinema importado.json"
            source.write_bytes((root / "data/easyeffects/output/AKG N9 Hybrid - AutoEq ANC - Cinema.json").read_bytes())
            assert manager.system_operation(dict(op="system_preset_import", direction="output", file=source.as_uri()))["ok"]
            export = root / "Cinema exportado.json"
            assert manager.system_operation(dict(op="system_preset_export", direction="output",
                                                 name=source.stem, file=export.as_uri()))["ok"]
            copy = source.stem + " - Cópia"
            preview = manager.system_operation(dict(op="system_preset_inspect", direction="output", name=source.stem))
            inspection = preview["presetInspection"]
            assert manager.system_operation(dict(op="system_preset_duplicate", direction="output", name=source.stem,
                                                 copyName=copy, attenuation=2, band=inspection["bands"][0]["index"], frequency=500, quality=1.5,
                                                 expected=inspection["fingerprint"]))["ok"]
            for pipeline, name in (("output", copy),
                                   ("input", "AKG N9 Hybrid - Meeting Direto")):
                system_audio.effects(f"load_preset:{pipeline}:{name}", reply=False)
                wait_for(lambda: system_audio.effects(f"get_last_loaded_preset:{pipeline}") == name)
            cinema = "AKG N9 Hybrid - AutoEq ANC - Cinema Noturno"
            previous = manager.system_operation(dict(op="system_preset_inspect", direction="output", name=cinema,
                                                     effect="compressor"))["compressorInspection"]
            variant = cinema + " - Compressor suave"
            assert manager.system_operation(dict(op="system_preset_duplicate", direction="output", name=cinema,
                                                 copyName=variant, expected=previous["fingerprint"],
                                                 compression={"threshold": -15, "ratio": 1.6}))["ok"]
            system_audio.effects(f"load_preset:output:{variant}", reply=False)
            wait_for(lambda: system_audio.effects("get_last_loaded_preset:output") == variant)
            meeting = "AKG N9 Hybrid - Meeting RNNoise"
            vad = manager.system_operation(dict(op="system_preset_inspect", direction="input", name=meeting,
                                                effect="rnnoise"))["rnnoiseInspection"]
            microphone = meeting + " - VAD"
            assert manager.system_operation(dict(op="system_preset_duplicate", direction="input", name=meeting,
                                                 copyName=microphone, expected=vad["fingerprint"],
                                                 voiceDetection={"enable-vad": True, "vad-thres": 60}))["ok"]
            system_audio.effects(f"load_preset:input:{microphone}", reply=False)
            wait_for(lambda: system_audio.effects("get_last_loaded_preset:input") == microphone)
            initial = system_audio.comparison_status()["bypass"]
            preset_before = system_audio.effects_status(include_presets=False)
            assert system_audio.compare(not initial, initial) == dict(ok=True, effects={"bypass": not initial})
            stale = system_audio.compare(initial, initial)
            assert stale["state"] == "changed" and stale["effects"]["bypass"] is not initial
            assert system_audio.compare(initial, not initial) == dict(ok=True, effects={"bypass": initial})
            assert system_audio.effects_status(include_presets=False) == preset_before
        except (AssertionError, OSError):
            log.seek(0)
            print(log.read()[-3000:], file=sys.stderr)
            raise


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="akg-comparison-") as directory:
        run(Path(directory))
    print("Preset importado, exportado, duplicado e carregado. Bypass alternado e restaurado no EasyEffects isolado.")
