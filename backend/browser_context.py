#!/usr/bin/python3
"""Receive only allowlisted Native Messaging activity snapshots."""

import json
from functools import lru_cache
import os
from pathlib import Path
import struct
import sys
import tempfile
import time

FRAME = struct.Struct("=I")
LEASE = 75
BROWSER = Path(__file__).resolve().parent / "browser"
if not BROWSER.is_dir():
    BROWSER = BROWSER.parent.parent / "browser"


def directory():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        raise ValueError("XDG_RUNTIME_DIR indisponível")
    return Path(runtime) / "akg-n9-browser"


@lru_cache(maxsize=1)
def allowlist():
    return set(json.loads((BROWSER / "services.json").read_text()).values())


def message(stream, allowed):
    header = stream.read(FRAME.size)
    if not header:
        return None
    if len(header) != FRAME.size:
        raise ValueError("Cabeçalho incompleto")
    size, = FRAME.unpack(header)
    if not 0 < size <= 1024:
        raise ValueError("Mensagem inválida")
    payload = stream.read(size)
    if len(payload) != size:
        raise ValueError("Mensagem incompleta")
    data = json.loads(payload)
    if (not isinstance(data, dict) or set(data) != {"playing"}
            or not isinstance(data["playing"], list) or len(data["playing"]) > len(allowed)
            or any(not isinstance(item, str) or item not in allowed for item in data["playing"])):
        raise ValueError("Serviço inválido")
    return sorted(set(data["playing"]))


def signals_now():
    try:
        root, allowed = directory(), allowlist()
    except (OSError, ValueError):
        return set()
    signals = set()
    now = time.time()
    for entry in root.glob("stream-*.json"):
        try:
            if 0 <= now - entry.stat().st_mtime <= LEASE:
                playing = json.loads(entry.read_text())
                signals.update(("streaming", service) for service in allowed if service in playing)
        except (OSError, ValueError, TypeError):
            continue
    return signals


def run(stream):
    root, allowed = directory(), allowlist()
    root.mkdir(mode=0o700, exist_ok=True)
    target = root / f"stream-{os.getpid()}.json"
    try:
        while (playing := message(stream, allowed)) is not None:
            with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as snapshot:
                temporary = Path(snapshot.name)
                try:
                    json.dump(playing, snapshot)
                    snapshot.flush()
                    temporary.replace(target)
                finally:
                    temporary.unlink(missing_ok=True)
    finally:
        target.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        run(sys.stdin.buffer)
    except (OSError, ValueError):
        sys.exit(1)
