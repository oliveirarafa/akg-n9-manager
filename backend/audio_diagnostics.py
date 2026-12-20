"""Summarize the local audio graph without exporting its private metadata."""
from collections import defaultdict, deque
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

import system_audio

AKG_USB = ("0x0ecb", "0x20d9")


def reachable(start, edges):
    visited = set()
    pending = deque(start)
    while pending:
        node = pending.popleft()
        if node not in visited:
            visited.add(node)
            pending.extend(edges.get(node, ()))
    return visited


def graph_report(objects):
    nodes, devices = {}, set()
    edges, active = defaultdict(set), defaultdict(set)
    version = ""
    for entry in objects:
        interface = entry.get("type")
        info = entry.get("info") or {}
        props = info.get("props") or {}
        if interface == "PipeWire:Interface:Core":
            candidate = str(info.get("version", ""))
            version = candidate if candidate.replace(".", "").isdigit() else ""
        elif interface == "PipeWire:Interface:Device":
            if (props.get("device.vendor.id"), props.get("device.product.id")) == AKG_USB:
                devices.add(entry["id"])
        elif interface == "PipeWire:Interface:Node":
            nodes[entry["id"]] = props
        elif interface == "PipeWire:Interface:Link" and info.get("state") in ("active", "paused"):
            output, target = info.get("output-node-id"), info.get("input-node-id")
            if type(output) is int and type(target) is int:
                edges[output].add(target)
                if info["state"] == "active":
                    active[output].add(target)

    def matching(key, *values):
        return {node for node, props in nodes.items() if props.get(key) in values}

    def physical_akg(media_class):
        matches = matching("media.class", media_class)
        return {node for node in matches if nodes[node].get("device.id") in devices}

    akg_sinks = physical_akg("Audio/Sink")
    akg_sources = physical_akg("Audio/Source")
    effects_sinks = matching("node.name", "easyeffects_sink")
    effects_sources = matching("node.name", "easyeffects_source")
    effects_clients = {nodes[node].get("client.id") for node in effects_sinks | effects_sources} - {None}

    def application_streams(media_class):
        return {node for node in matching("media.class", media_class)
                if nodes[node].get("client.id") not in effects_clients}

    playback = application_streams("Stream/Output/Audio")
    capture = application_streams("Stream/Input/Audio")

    def playback_counts(graph):
        effects_reach_akg = bool(reachable(effects_sinks, graph) & akg_sinks)
        return dict(
            effects_reach_akg=effects_reach_akg,
            via_effects=sum(bool(reachable({node}, graph) & effects_sinks) for node in playback)
            if effects_reach_akg else 0,
            direct=sum(bool(graph[node] & akg_sinks) for node in playback),
        )

    def capture_counts(graph):
        akg_feeds_effects = bool(reachable(akg_sources, graph) & effects_sources)
        return dict(
            akg_feeds_effects=akg_feeds_effects,
            via_effects=len(reachable(effects_sources, graph) & capture) if akg_feeds_effects else 0,
            direct=len({node for source in akg_sources for node in (graph[source] & capture)}),
        )

    other_sources = matching("media.class", "Audio/Source") - akg_sources
    return dict(
        pipewire=version,
        akg_output=bool(akg_sinks),
        akg_input=bool(akg_sources),
        effects_sink=bool(effects_sinks),
        effects_source=bool(effects_sources),
        playback=dict(streams=len(playback), connected=playback_counts(edges), active=playback_counts(active)),
        capture=dict(streams=len(capture), connected=capture_counts(edges), active=capture_counts(active),
                     other_source_feeds_effects=bool(reachable(other_sources, edges) & effects_sources)),
    )


def measurement_nodes(objects):
    """Keep identities internally so a reconnect cannot mix two samples."""
    nodes, devices = {}, set()
    core = None
    for item in objects:
        info = item.get("info") or {}
        props = info.get("props") or {}
        if item["type"] == "PipeWire:Interface:Core":
            core = info.get("cookie")
        elif item["type"] == "PipeWire:Interface:Device":
            if (props.get("device.vendor.id"), props.get("device.product.id")) == AKG_USB:
                devices.add(item["id"])
        elif item["type"] == "PipeWire:Interface:Node":
            nodes[item["id"]] = props
    effects_clients = {props.get("client.id") for props in nodes.values()
                       if props.get("node.name") in ("easyeffects_sink", "easyeffects_source")} - {None}
    selected = {}
    for identifier, props in nodes.items():
        serial = props.get("object.serial")
        name = props.get("node.name")
        if serial is None or name is None:
            continue
        if name == "easyeffects_sink":
            label = "effects_output"
        elif name == "easyeffects_source":
            label = "effects_input"
        elif props.get("client.id") in effects_clients and name.startswith("ee_soe_"):
            label = "effects_output_stage"
        elif props.get("client.id") in effects_clients and name.startswith("ee_sie_"):
            label = "effects_input_stage"
        elif props.get("device.id") in devices and props.get("media.class") == "Audio/Sink":
            label = "akg_output"
        elif props.get("device.id") in devices and props.get("media.class") == "Audio/Source":
            label = "akg_input"
        else:
            continue
        selected[identifier] = (label, serial, name)
    return core, selected


def duration_us(text):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)(ns|us|µs|ms|s)", text)
    if not match:
        return None
    return float(match[1]) * {"ns": .001, "us": 1, "µs": 1, "ms": 1000, "s": 1000000}[match[2]]


def measurement_frames(output, targets):
    frames = defaultdict(list)
    name_column = None
    for line in output.splitlines():
        if re.match(r"^\s*S\s+ID\s+QUANT\s+RATE\s+WAIT\s+BUSY\s+W/Q\s+B/Q\s+ERR", line):
            name_column = line.find("NAME")
            continue
        if name_column is None or name_column < 0:
            continue
        columns = line.split(maxsplit=9)
        if len(columns) < 9 or columns[0] != "R" or not columns[1].isdecimal():
            continue
        identifier = int(columns[1])
        if identifier not in targets or not all(columns[index].isdecimal() for index in (2, 3, 8)):
            continue
        _, _, expected_name = targets[identifier]
        name = line[name_column:].strip()
        follower = name.startswith(("+ ", "= "))
        if (name[2:].strip() if follower else name) != expected_name:
            continue
        quantum, rate, errors = map(int, (columns[2], columns[3], columns[8]))
        period = 1000 * quantum / rate if not follower and quantum and rate else None
        frames[identifier].append((period, duration_us(columns[5]), errors))
    return frames


def measure():
    before, targets = measurement_nodes(json.loads(system_audio.command("pw-dump", "-N")))
    result = subprocess.run(["pw-top", "-b", "-n", "5"], check=True, capture_output=True,
                            text=True, timeout=10, env={**os.environ, "LC_ALL": "C"})
    after, current = measurement_nodes(json.loads(system_audio.command("pw-dump", "-N")))
    if before is None or before != after:
        raise ValueError("O servidor PipeWire mudou durante a amostragem")
    valid = {identifier: props for identifier, props in targets.items() if current.get(identifier) == props}
    rows = []
    for identifier, frames in measurement_frames(result.stdout, valid).items():
        periods = [period for period, _, _ in frames if period is not None]
        busy = [duration for _, duration, _ in frames if duration is not None]
        errors = [count for _, _, count in frames]
        continuous = len(errors) > 1 and all(a <= b for a, b in zip(errors, errors[1:]))
        rows.append(dict(node=valid[identifier][0], samples=len(frames),
                         period_ms_min=round(min(periods), 2) if periods else None,
                         period_ms_max=round(max(periods), 2) if periods else None,
                         processing_us_max=round(max(busy), 2) if busy else None,
                         errors_observed=errors[-1] - errors[0] if continuous else None))
    stages = {}
    for row in rows:
        if row["node"].endswith("_stage"):
            group = stages.setdefault(row["node"], [])
            group.append(row)
    observations = [row for row in rows if not row["node"].endswith("_stage")]
    for kind, group in stages.items():
        durations = [row["processing_us_max"] for row in group if row["processing_us_max"] is not None]
        errors = [row["errors_observed"] for row in group if row["errors_observed"] is not None]
        observations.append(dict(node=kind, stages=len(group), samples=max(row["samples"] for row in group),
                                 period_ms_min=None, period_ms_max=None,
                                 processing_us_max=max(durations) if durations else None,
                                 errors_observed=max(errors) if errors else None))
    return dict(frames_requested=5, nodes=observations, stable_devices=valid == targets)


def hid_access(sysfs=Path("/sys/class/hidraw"), dev=Path("/dev")):
    detected = writable = False
    for entry in sysfs.glob("hidraw*"):
        try:
            info = (entry / "device/uevent").read_text()
        except OSError:
            continue
        if ":00000ECB:000020D9" in info.upper():
            detected = True
            writable |= os.access(dev / entry.name, os.R_OK | os.W_OK)
    return dict(detected=detected, accessible=writable)


def collect(snapshot, monitor):
    monitor_fresh = time.time() - monitor.get("updated", 0) < 10
    report = dict(schema=1, tools={name: bool(shutil.which(name)) for name in (
        "n9ctrl", "wpctl", "pw-dump", "pw-top", "pactl", "easyeffects", "playerctl", "qpwgraph", "pavucontrol-qt")},
        hid=hid_access(), headset=snapshot.get("state", "unknown"),
        automation=bool(monitor_fresh and monitor.get("running") and not monitor.get("paused")),
        pipewire_available=False, wireplumber=False)
    try:
        graph = json.loads(system_audio.command("pw-dump", "-N"))
        report["graph"] = graph_report(graph)
        report["pipewire_available"] = True
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        system_audio.command("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
        report["wireplumber"] = True
    except (OSError, subprocess.SubprocessError):
        pass
    effects = system_audio.effects_status()
    report["effects"] = dict(available=bool(effects), bypass=effects.get("bypass"),
                             output_preset=bool(effects.get("output")), input_preset=bool(effects.get("input")))
    return report
