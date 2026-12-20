"""Portable, additive backups of the user's audio configuration."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

MAX_BYTES = 4 * 1024 * 1024
PRESET_LIMIT = 128
STATE = {"profiles": "profiles.json", "rules": "context-rules.json", "observation": "context-monitor.json",
         "presetFavorites": "preset-favorites.json"}
PORTABLE_PLUGINS = {"equalizer", "compressor", "rnnoise"}
PIPELINES = ("output", "input")


def preset_root(native):
    flatpak = Path.home() / ".var/app/com.github.wwmm.easyeffects/data"
    return (native if native else flatpak) / "easyeffects"


def load(path, maximum=MAX_BYTES):
    if not path.is_file():
        raise ValueError("Selecione um arquivo JSON regular")
    with path.open("rb") as source:
        payload = source.read(maximum + 1)
    if len(payload) > maximum:
        raise ValueError("O arquivo excede o limite de tamanho")
    return json.loads(payload)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, value, maximum=MAX_BYTES):
    payload = encode(value)
    if len(payload) > maximum:
        raise ValueError("O backup excede o limite de tamanho")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(payload)
            output.close()
            os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def validate_preset_name(pipeline, name):
    if pipeline not in PIPELINES or not isinstance(name, str) or not re.fullmatch(r"[^/:\\\r\n\x00-\x1f]{1,140}", name):
        raise ValueError("Nome ou direção de preset inválidos")
    if name in (".", ".."):
        raise ValueError("Nome de preset inválido")


def validate_preset(pipeline, name, data):
    validate_preset_name(pipeline, name)
    if not isinstance(data, dict) or set(data) != {pipeline}:
        raise ValueError("Estrutura de preset inválida")
    section = data[pipeline]
    if not isinstance(section, dict):
        raise ValueError("Pipeline inválido")
    plugins = section.get("plugins_order")
    if not isinstance(plugins, list) or len(plugins) > 12 or any(
        not isinstance(plugin, str) or not re.fullmatch(r"[a-z]+#[0-9]{1,2}", plugin)
        or plugin.split("#")[0] not in PORTABLE_PLUGINS for plugin in plugins
    ):
        raise ValueError("Preset usa efeitos fora do conjunto portátil")
    if len(set(plugins)) != len(plugins) or set(section) - (set(plugins) | {"plugins_order", "blocklist"}):
        raise ValueError("Pipeline contém efeitos inesperados")
    blocklist = section.get("blocklist", [])
    if not isinstance(blocklist, list) or any(not isinstance(item, str) for item in blocklist):
        raise ValueError("Blocklist inválida")
    for plugin in plugins:
        parameters = section.get(plugin)
        if not isinstance(parameters, dict) or (plugin.startswith("rnnoise#") and parameters.get("model-name")):
            raise ValueError("Preset requer um recurso externo ou está incompleto")
    encode(data)
    return dict(pipeline=pipeline, name=name, data=data)


def validate_favorites(favorites):
    if not isinstance(favorites, dict) or set(favorites) - set(PIPELINES):
        raise ValueError("Favoritos inválidos")
    result = {}
    for pipeline in PIPELINES:
        names = favorites.get(pipeline, [])
        if not isinstance(names, list) or len(names) > PRESET_LIMIT:
            raise ValueError("Número de favoritos inválido")
        for name in names:
            validate_preset_name(pipeline, name)
        result[pipeline] = list(dict.fromkeys(names))
    return result


def installed_preset(pipeline, name, folders):
    validate_preset_name(pipeline, name)
    for folder in folders:
        path = folder / f"{name}.json"
        if path.is_file():
            return validate_preset(pipeline, name, load(path, 128 * 1024))["data"]
    raise ValueError("Preset indisponível. Atualize a lista.")


def equalizer_gain(data, pipeline):
    section = data[pipeline]
    equalizers = [key for key in section["plugins_order"] if key.startswith("equalizer#")]
    if len(equalizers) != 1:
        raise ValueError("Selecione um preset com um único equalizador.")
    plugin = section[equalizers[0]]
    gain = plugin.get("input-gain")
    if type(gain) not in (int, float) or not math.isfinite(gain) or not -36 <= gain <= 36:
        raise ValueError("Ganho de entrada do equalizador indisponível.")
    return plugin, gain


def editable_bands(plugin):
    if plugin.get("split-channels") is not False:
        return []
    left, right = plugin.get("left"), plugin.get("right")
    total = plugin.get("num-bands")
    if not isinstance(left, dict) or not isinstance(right, dict) or type(total) is not int:
        return []
    bands = []
    for index in range(min(total, 32)):
        key = f"band{index}"
        band = left.get(key)
        if not isinstance(band, dict) or band != right.get(key) or band.get("type") != "Bell":
            continue
        gain, frequency, quality = (band.get(field) for field in ("gain", "frequency", "q"))
        if (type(gain) in (int, float) and -36 <= gain <= 36
                and type(frequency) in (int, float) and 10 <= frequency <= 24000
                and type(quality) in (int, float) and 0 <= quality <= 100):
            bands.append(dict(index=index, frequency=frequency, q=quality, gain=gain))
    return bands


COMPRESSOR_LIMITS = {"threshold": (-60, 0), "ratio": (1, 100),
                     "attack": (0, 2000), "release": (0, 5000)}


def compressor_values(values):
    if not isinstance(values, dict) or not values or values.keys() - COMPRESSOR_LIMITS.keys():
        raise ValueError("Selecione um parâmetro válido do compressor.")
    for key, value in values.items():
        minimum, maximum = COMPRESSOR_LIMITS[key]
        if type(value) not in (int, float) or not minimum <= value <= maximum:
            raise ValueError(f"Valor fora da faixa para {key}.")
    return values


def compressor(data, pipeline):
    section = data[pipeline]
    plugins = [key for key in section["plugins_order"] if key.startswith("compressor#")]
    if len(plugins) != 1:
        raise ValueError("Selecione um preset com um único compressor.")
    params = section[plugins[0]]
    defaults = {"threshold": -12, "ratio": 4, "attack": 20, "release": 100}
    current = compressor_values({key: params.get(key, default) for key, default in defaults.items()})
    return params, current


def rnnoise_settings(values):
    if not isinstance(values, dict) or values.keys() != {"enable-vad", "vad-thres"}:
        raise ValueError("Informe o estado e o limiar da detecção de voz.")
    enabled, threshold = values["enable-vad"], values["vad-thres"]
    if type(enabled) is not bool or type(threshold) not in (int, float) or not 0 <= threshold <= 100:
        raise ValueError("Limiar de detecção de voz inválido.")
    return values


def rnnoise(data, pipeline):
    if pipeline != "input":
        raise ValueError("Selecione um preset de entrada.")
    section = data[pipeline]
    plugins = [key for key in section["plugins_order"] if key.startswith("rnnoise#")]
    if len(plugins) != 1:
        raise ValueError("Selecione um preset com um único RNNoise.")
    params = section[plugins[0]]
    values = {"enable-vad": params.get("enable-vad", False), "vad-thres": params.get("vad-thres", 50)}
    return params, rnnoise_settings(values)


def preset_digest(data):
    return hashlib.sha256(encode(data)).hexdigest()


def exchange_preset(operation, pipeline, path, folders, destination, name=None, copy_name=None, attenuation=None, expected=None, band=None, frequency=None, quality=None, compression=None, voice_detection=None):
    if operation != "duplicate" and path.suffix.lower() != ".json":
        raise ValueError("Selecione um arquivo .json")
    if operation == "import":
        name = path.stem
        original = load(path, 128 * 1024)
        preset = validate_preset(pipeline, name, original)
        if any((folder / f"{name}.json").exists() for folder in folders):
            raise ValueError("Já existe um preset com este nome. Renomeie o arquivo antes de importar.")
        output = destination / pipeline / f"{name}.json"
    elif operation in ("export", "duplicate"):
        data = installed_preset(pipeline, name, folders)
        preset = {"name": name, "data": data}
        output = path
        if operation == "duplicate":
            validate_preset_name(pipeline, copy_name)
            prefix = "AKG N9 Hybrid - AutoEq ANC"
            if (name.startswith(prefix) != copy_name.startswith(prefix)
                    or (name.startswith(prefix) and name.endswith(" Studio") != copy_name.endswith(" Studio"))):
                raise ValueError("Use um nome que preserve a condição AutoEq do preset original.")
            if any((folder / f"{copy_name}.json").exists() for folder in folders):
                raise ValueError("Já existe um preset com este nome.")
            output = destination / pipeline / f"{copy_name}.json"
            preset["name"] = copy_name
            if voice_detection is not None:
                if any(value is not None for value in (compression, attenuation, band, frequency, quality)):
                    raise ValueError("Edite um efeito por vez.")
                if expected != preset_digest(data):
                    raise ValueError("O preset mudou. Abra a edição novamente.")
                params, _ = rnnoise(data, pipeline)
                params.update(rnnoise_settings(voice_detection))
            if compression is not None:
                if any(value is not None for value in (attenuation, band, frequency, quality)):
                    raise ValueError("Edite um efeito por vez.")
                if expected != preset_digest(data):
                    raise ValueError("O preset mudou. Abra a edição novamente.")
                params, _ = compressor(data, pipeline)
                params.update(compressor_values(compression))
            if attenuation is not None or frequency is not None or quality is not None:
                attenuation = 0 if attenuation is None else attenuation
                if type(attenuation) is not int or not 0 <= attenuation <= 12:
                    raise ValueError("Escolha de 0 a 12 dB de atenuação adicional.")
                if (frequency is not None or quality is not None) and band is None:
                    raise ValueError("Selecione uma banda para ajustar frequência ou Q.")
                updates = {}
                for key, value, minimum, maximum in (("frequency", frequency, 10, 24000), ("q", quality, 0, 100)):
                    if value is not None:
                        if type(value) not in (int, float) or not minimum <= value <= maximum:
                            raise ValueError(f"Valor fora da faixa para {key}.")
                        updates[key] = value
                if not attenuation and not updates:
                    raise ValueError("Selecione um ajuste para salvar na cópia.")
                if expected != preset_digest(data):
                    raise ValueError("O preset mudou. Abra a edição novamente.")
                plugin, gain = equalizer_gain(data, pipeline)
                target = None
                if band is not None:
                    target = next((item for item in editable_bands(plugin)
                                   if type(band) is int and item["index"] == band), None)
                    if target is None:
                        raise ValueError("Esta banda não pode ser editada como um par estéreo.")
                    gain = target["gain"]
                if gain - attenuation < -36:
                    raise ValueError("A atenuação ultrapassa o limite de −36 dB do equalizador.")
                adjusted = round(gain - attenuation, 6)
                if target is None:
                    plugin["input-gain"] = adjusted
                else:
                    for channel in ("left", "right"):
                        plugin[channel][f"band{band}"].update(updates, gain=adjusted)
    else:
        raise ValueError("Operação de preset inválida")
    try:
        write_new(output, preset["data"], 128 * 1024)
    except FileExistsError as error:
        raise ValueError("O arquivo de destino já existe. Escolha outro nome.") from error
    return preset["name"]


def export(saved, effects, validation, preferences):
    result = {"type": "akg-audio-environment", "version": 1, "state": {}, "presets": [],
              "preferences": preferences}
    omitted = []
    for key, filename in STATE.items():
        path = saved / filename
        if path.is_file():
            result["state"][key] = validation[key](load(path))
            if key == "observation":
                result["state"][key].pop("executable", None)
    for pipeline in PIPELINES:
        for path in sorted((effects / pipeline).glob("*.json")):
            try:
                if len(result["presets"]) >= PRESET_LIMIT:
                    raise ValueError("Limite de presets")
                preset = validate_preset(pipeline, path.stem, load(path, 128 * 1024))
            except (OSError, ValueError):
                omitted.append(f"{pipeline}/{path.name}")
                continue
            result["presets"].append(preset)
    return result, omitted


def validated(value, validation, validate_preferences):
    if not isinstance(value, dict) or value.get("type") != "akg-audio-environment" or type(value.get("version")) is not int or value["version"] != 1:
        raise ValueError("Formato de backup do ambiente incompatível")
    state, presets = value.get("state"), value.get("presets")
    if (not isinstance(state, dict) or set(state) - STATE.keys()
            or not isinstance(presets, list) or len(presets) > PRESET_LIMIT):
        raise ValueError("Conteúdo do backup inválido")
    clean_state = {key: validation[key](data) for key, data in state.items()}
    if "observation" in clean_state:
        clean_state["observation"] = dict(clean_state["observation"], enabled=False, apply=False, history=False, notify_applied=False,
                                          notify_restored=False, notify_failed=False, executable="")
    clean_presets = []
    seen = set()
    for item in presets:
        if not isinstance(item, dict):
            raise ValueError("Preset inválido no backup")
        preset = validate_preset(item.get("pipeline"), item.get("name"), item.get("data"))
        identity = (preset["pipeline"], preset["name"])
        if identity in seen:
            raise ValueError("Preset duplicado no backup")
        clean_presets.append(preset)
        seen.add(identity)
    return clean_state, clean_presets, validate_preferences(value.get("preferences", {}))


def restoration(saved, effects, value, validation, validate_preferences):
    state, presets, preferences = validated(value, validation, validate_preferences)
    entries = {f"Estado/{key}": (saved / STATE[key], data) for key, data in state.items()}
    for item in presets:
        name = item["name"] + ".json"
        entries[f"EasyEffects/{item['pipeline']}/{name}"] = (effects / item["pipeline"] / name, item["data"])
    existing = [label for label, (path, _) in entries.items() if os.path.lexists(path)]
    available = [label for label in entries if label not in existing]
    fingerprint = hashlib.sha256(encode(dict(state=state, presets=presets, preferences=preferences,
                                              existing=sorted(existing)))).hexdigest()
    return entries, dict(available=available, existing=existing, preferences=bool(preferences),
                         fingerprint=fingerprint), preferences


def restore(entries, preview):
    restored, failed, preserved = [], {}, list(preview["existing"])
    for label in preview["available"]:
        path, data = entries[label]
        try:
            write_new(path, data, MAX_BYTES)
        except FileExistsError:
            preserved.append(label)
        except OSError as error:
            failed[label] = error.strerror
        else:
            restored.append(label)
    return dict(restored=restored, preserved=preserved, failed=failed)
