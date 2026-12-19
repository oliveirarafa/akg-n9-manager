#!/usr/bin/python3
import json
import os
from pathlib import Path
import sys
import time

fixture = Path(__file__).parent / "fixtures/status.json"
path = Path(os.environ["AKG_FAKE_STATE"])
state = json.loads((path if path.exists() else fixture).read_text())
case = os.environ.get("AKG_FAKE_CASE")
args = sys.argv[1:]
if case == "offline" or (case == "offline_after_write" and path.exists()):
    sys.exit("dongle connected, but headset did not respond (is it turned on?)")
if case == "timeout":
    time.sleep(5)
if args == ["status", "--json"]:
    if case == "invalid":
        print("{")
    else:
        if case == "absent":
            state["settings"].pop("anc_adapt", None)
        print(json.dumps(state))
elif args == ["source", "--help"]:
    print("source [bt|dongle|aux]")
elif args == ["battery"]:
    print(str(state["battery"]) + "%")
elif args == ["export"]:
    print(json.dumps(dict(device=state["device"], mode=state["mode"], settings=state["settings"])))
elif args[:2] == ["import", "--dry-run"]:
    print("[dry-run] fake device")
else:
    if case == "partial" and args[:2] == ["set", "auto_comp"]:
        sys.exit("headset did not confirm setting auto_comp")
    if args[0] == "mode":
        state["mode"] = args[1]
    elif args[0] == "source":
        state["settings"]["source"] = ("bt", "dongle", "aux").index(args[1])
    else:
        _, key, raw, *tail = args
        from_fields = {"audio3d": "type", "auto_off": "min", "balance": "level", "smart_talk": "latency"}
        if key in from_fields:
            value = {"on": int(raw == "on"), from_fields[key]: int(tail[0])}
        else:
            value = int(raw)
        required = {"anc_level": "anc", "amb_level": "ambient"}.get(key)
        if required and state["mode"] != required:
            sys.exit("wrong noise mode")
        state["settings"][key] = value
    path.write_text(json.dumps(state))
