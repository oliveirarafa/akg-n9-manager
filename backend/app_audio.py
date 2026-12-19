"""Manage playback streams exposed by PipeWire's PulseAudio server."""
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time


def pulse(*args):
    return subprocess.run(["pactl", *args], check=True, capture_output=True,
                          text=True, timeout=3, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout


def objects(kind):
    result = json.loads(pulse("--format=json", "list", kind))
    if not isinstance(result, list):
        raise ValueError("Resposta de áudio inválida")
    return result


def allowed_sink(sink):
    props = sink.get("properties") or {}
    return (props.get("device.class") == "sound" and bool(props.get("device.api"))) or (
        sink.get("name") == "easyeffects_sink" and props.get("node.virtual") in ("true", True)
    )


def destinations(sinks):
    result = []
    for sink in sinks:
        if allowed_sink(sink):
            labels = (sink.get("description"), (sink.get("properties") or {}).get("node.nick"))
            label = next((name for name in labels if name and name != "(null)"), sink["name"])
            result.append(dict(name=sink["name"], label=label))
    return result


def playback(streams, sinks, generation):
    names = {sink["index"]: sink["name"] for sink in sinks}
    result = []
    for stream in streams:
        props = stream.get("properties") or {}
        app = props.get("application.name") or props.get("application.id")
        process = props.get("application.process.binary", "")
        identifiers = [app or "", process, props.get("application.id", ""), props.get("node.name", "")]
        if not app or any("easyeffects" in name.casefold().replace(" ", "") for name in identifiers):
            continue
        serial = str(props.get("object.serial", ""))
        index = stream.get("index")
        if type(index) is not int or not serial.isdecimal():
            continue
        volumes = [value.get("value") for value in (stream.get("volume") or {}).values()]
        values = [value for value in volumes if type(value) is int]
        if not values:
            continue
        result.append(dict(token=f"{generation}:{index}:{serial}", app=app, channels=values,
                           volume=round(max(values) * 100 / 65536),
                           muted=stream.get("mute") is True, paused=stream.get("corked") is True,
                           sink=names.get(stream.get("sink"), "")))
    return result


def server_generation():
    server = os.environ.get("PULSE_SERVER")
    if server and not server.startswith("unix:/"):
        raise ValueError("Selecione o servidor de áudio local")
    socket_path = Path(server[5:]) if server else Path(os.environ["XDG_RUNTIME_DIR"]) / "pulse/native"
    info = socket_path.stat()
    if not stat.S_ISSOCK(info.st_mode):
        raise ValueError("Socket de áudio local indisponível")
    return f"{info.st_dev:x}-{info.st_ino:x}-{info.st_ctime_ns:x}"


def snapshot():
    generation = server_generation()
    sinks = objects("sinks")
    streams = objects("sink-inputs")
    if generation != server_generation():
        raise ValueError("O servidor de áudio mudou. Atualize a lista.")
    return playback(streams, sinks, generation), destinations(sinks)


def stream_by_token(streams, token):
    if not isinstance(token, str) or not re.fullmatch(r"[a-f0-9]+-[a-f0-9]+-[a-f0-9]+:[0-9]{1,10}:[0-9]{1,20}", token):
        raise ValueError("Identificador do stream inválido")
    stream = next((stream for stream in streams if stream["token"] == token), None)
    if not stream:
        raise ValueError("O stream encerrou. Atualize a lista.")
    return stream


def operate(request, routes, persist):
    streams, sinks = snapshot()
    available = {sink["name"] for sink in sinks}

    def report():
        current_outputs = {sink["name"] for sink in sinks}
        return dict(ok=True, appAudio=dict(
            streams=[dict(item, canRestore=(
                item["token"] in routes and routes[item["token"]]["target"] == item["sink"]
                and routes[item["token"]]["original"] in current_outputs
            )) for item in streams], sinks=sinks))

    action = request["op"]
    if action == "system_apps":
        return report()
    token = request.get("token")
    stream = stream_by_token(streams, token)
    generation, index, _ = token.split(":")
    if generation != server_generation():
        raise ValueError("O servidor de áudio mudou. Atualize a lista.")
    value = request.get("value")
    if action == "system_app_volume" and type(value) is int and 0 <= value <= 100:
        maximum = max(stream["channels"])
        peak = round(value * 65536 / 100)
        volumes = [str(round(channel * peak / maximum) if maximum else peak)
                   for channel in stream["channels"]]
        pulse("set-sink-input-volume", index, *volumes)
        field = "volume"
    elif action == "system_app_mute" and type(value) is bool:
        pulse("set-sink-input-mute", index, str(int(value)))
        field = "muted"
    elif action in ("system_app_route", "system_app_restore"):
        field = "sink"
        route = routes.get(token)
        if action == "system_app_restore":
            if not route or route["target"] != stream["sink"]:
                raise ValueError("A rota original não está disponível para este stream")
            value = route["original"]
        if not isinstance(value, str) or value not in available or stream["sink"] not in available:
            raise ValueError("A saída atual e o destino precisam estar disponíveis para restauração")
        if stream["sink"] == value:
            return report()
        if action == "system_app_route":
            current_tokens = {item["token"] for item in streams}
            routes = {key: item for key, item in routes.items() if key in current_tokens}
            original = route["original"] if route and route["target"] == stream["sink"] else stream["sink"]
            # Record the original route before moving, in case confirmation is interrupted.
            routes[token] = dict(original=original, target=value)
            persist(routes)
        pulse("move-sink-input", index, value)
    else:
        raise ValueError("Operação de áudio do aplicativo inválida")

    for _ in range(4):
        streams, sinks = snapshot()
        confirmed = stream_by_token(streams, token)
        if confirmed[field] == value:
            if action == "system_app_restore":
                routes.pop(token, None)
                persist(routes)
            return report()
        time.sleep(0.15)
    raise ValueError("O servidor de áudio não confirmou a mudança")
