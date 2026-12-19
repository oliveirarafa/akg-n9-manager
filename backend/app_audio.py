"""Manage playback and capture streams exposed by PipeWire-Pulse."""
import json
import os
from pathlib import Path
import re
import selectors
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


DIRECTIONS = {
    "playback": ("sink", "sink-input", "easyeffects_sink"),
    "capture": ("source", "source-output", "easyeffects_source"),
}


def allowed_device(device, direction):
    props = device.get("properties") or {}
    if direction == "capture" and (props.get("device.class") == "monitor"
                                    or props.get("media.class") == "Audio/Sink"
                                    or device["name"].endswith(".monitor")):
        return False
    return (props.get("device.class") == "sound" and bool(props.get("device.api"))) or (
        device["name"] == DIRECTIONS[direction][2] and props.get("node.virtual") in ("true", True)
    )


def destinations(devices, direction="playback"):
    result = []
    for device in devices:
        if allowed_device(device, direction):
            labels = (device.get("description"), (device.get("properties") or {}).get("node.nick"))
            label = next((name for name in labels if name and name != "(null)"), device["name"])
            result.append(dict(name=device["name"], label=label))
    return result


def identify_streams(streams, devices, generation, direction="playback"):
    endpoint = DIRECTIONS[direction][0]
    names = {device["index"]: device["name"] for device in devices}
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
        result.append(dict(token=f"{generation}:{direction}:{index}:{serial}", app=app, channels=values,
                           volume=round(max(values) * 100 / 65536),
                           muted=stream.get("mute") is True, paused=stream.get("corked") is True,
                           device=names.get(stream.get(endpoint), "")))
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


def snapshot(direction):
    generation = server_generation()
    endpoint, stream_type, _ = DIRECTIONS[direction]
    devices = objects(endpoint + "s")
    streams = objects(stream_type + "s")
    if generation != server_generation():
        raise ValueError("O servidor de áudio mudou. Atualize a lista.")
    return identify_streams(streams, devices, generation, direction), destinations(devices, direction)


def relevant_event(line, direction):
    endpoint, stream_type, _ = DIRECTIONS[direction]
    match = re.fullmatch(rb"Event '[a-z]+' on ([a-z-]+) #\d+", line.strip())
    return bool(match and match[1] in (endpoint.encode(), stream_type.encode()))


def wait_for_change(direction, timeout=18):
    if direction not in DIRECTIONS:
        raise ValueError("Direção de áudio inválida")
    server_generation()
    process = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C.UTF-8"})
    selector = selectors.DefaultSelector()
    try:
        selector.register(process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        pending = b""
        while (remaining := deadline - time.monotonic()) > 0 and selector.select(remaining):
            data = os.read(process.stdout.fileno(), 4096)
            if not data:
                return dict(ok=False, changed=False)
            lines = (pending + data).split(b"\n")
            pending = lines.pop()
            if any(relevant_event(line, direction) for line in lines):
                return dict(ok=True, changed=True)
        return dict(ok=True, changed=False)
    finally:
        selector.close()
        process.stdout.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def stream_by_token(streams, token):
    if not isinstance(token, str) or not re.fullmatch(r"[a-f0-9]+-[a-f0-9]+-[a-f0-9]+:(?:playback|capture):[0-9]{1,10}:[0-9]{1,20}", token):
        raise ValueError("Identificador do stream inválido")
    stream = next((stream for stream in streams if stream["token"] == token), None)
    if not stream:
        raise ValueError("O stream encerrou. Atualize a lista.")
    return stream


def operate(request, routes, persist):
    direction = request.get("direction", "playback")
    if direction not in DIRECTIONS:
        raise ValueError("Direção de áudio inválida")
    _, stream_type, _ = DIRECTIONS[direction]
    streams, devices = snapshot(direction)
    available = {device["name"] for device in devices}

    def report():
        current_devices = {device["name"] for device in devices}
        return dict(ok=True, appAudio=dict(direction=direction,
            streams=[dict(item, canRestore=(
                item["token"] in routes and routes[item["token"]]["target"] == item["device"]
                and routes[item["token"]]["original"] in current_devices
            )) for item in streams], devices=devices))

    action = request["op"]
    if action == "system_apps":
        return report()
    token = request.get("token")
    stream = stream_by_token(streams, token)
    generation, token_direction, index, _ = token.split(":")
    if token_direction != direction or generation != server_generation():
        raise ValueError("Atualize a lista de streams antes de alterar o áudio")
    value = request.get("value")
    if action == "system_app_volume" and type(value) is int and 0 <= value <= 100:
        maximum = max(stream["channels"])
        peak = round(value * 65536 / 100)
        volumes = [str(round(channel * peak / maximum) if maximum else peak)
                   for channel in stream["channels"]]
        pulse(f"set-{stream_type}-volume", index, *volumes)
        field = "volume"
    elif action == "system_app_mute" and type(value) is bool:
        pulse(f"set-{stream_type}-mute", index, str(int(value)))
        field = "muted"
    elif action in ("system_app_route", "system_app_restore"):
        field = "device"
        route = routes.get(token)
        if action == "system_app_restore":
            if not route or route["target"] != stream["device"]:
                raise ValueError("A rota original não está disponível para este stream")
            value = route["original"]
        if not isinstance(value, str) or value not in available or stream["device"] not in available:
            raise ValueError("O dispositivo atual e o destino precisam estar disponíveis para restauração")
        if stream["device"] == value:
            return report()
        if action == "system_app_route":
            current_tokens = {item["token"] for item in streams}
            current_tokens.update(key for key in routes if key.startswith(generation + ":")
                                  and not key.startswith(f"{generation}:{direction}:"))
            routes = {key: item for key, item in routes.items() if key in current_tokens}
            original = route["original"] if route and route["target"] == stream["device"] else stream["device"]
            # Record the original route before moving, in case confirmation is interrupted.
            routes[token] = dict(original=original, target=value)
            persist(routes)
        pulse(f"move-{stream_type}", index, value)
    else:
        raise ValueError("Operação de áudio do aplicativo inválida")

    for _ in range(4):
        streams, devices = snapshot(direction)
        confirmed = stream_by_token(streams, token)
        if confirmed[field] == value:
            if action == "system_app_restore":
                routes.pop(token, None)
                persist(routes)
            return report()
        time.sleep(0.15)
    raise ValueError("O servidor de áudio não confirmou a mudança")
