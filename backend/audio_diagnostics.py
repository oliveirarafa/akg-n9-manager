"""Summarize the local audio graph without exporting its private metadata."""
from collections import defaultdict, deque
import json
import os
from pathlib import Path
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
        "n9ctrl", "wpctl", "pw-dump", "pactl", "easyeffects", "playerctl", "qpwgraph", "pavucontrol-qt")},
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
