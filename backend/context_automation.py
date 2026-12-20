"""Reversible automatic changes to an explicitly approved AKG profile."""
import time

SAFE_KEYS = {"mode", "anc_level", "amb_level", "anc_adapt", "auto_comp", "audio_mode",
             "limiter", "sound_effect", "mic_effect", "voice_prompt", "auto_off", "safesound"}


def approved(values):
    if not isinstance(values, dict):
        raise ValueError("Configuração automática inválida")
    if set(values) - SAFE_KEYS or ("safesound" in values and values["safesound"] != 1):
        raise ValueError("O perfil contém ajustes que exigem controle manual")
    return dict(values)


def plan(current, journal, requested, component="fone"):
    """Preserve the initial value of each field across overlapping activities."""
    previous = journal.get("previous", {})
    expected = journal.get("expected", {})
    if externally_changed(current, journal):
        raise ValueError(f"O estado de {component} mudou fora da automação. Revise e retome manualmente.")
    if any(key not in current for key in previous.keys() | requested.keys()):
        raise ValueError(f"Não foi possível confirmar todos os ajustes de {component}")
    if any(key == "safesound" and value != 1 for key, value in previous.items()):
        raise ValueError("A automação não pode desativar a proteção auditiva")

    baseline = {key: previous[key] if key in previous else current[key] for key in requested}
    if baseline.get("safesound") == 0:
        # Protection can be enabled automatically, but its restoration must preserve it.
        baseline["safesound"] = 1
    wanted = dict(previous)
    wanted.update(requested)
    change = {key: value for key, value in wanted.items() if current.get(key) != value}
    tracked = previous.keys() | change.keys()
    pending = {"pending": True, "previous": {key: previous[key] if key in previous else baseline[key] for key in tracked},
               "expected": {key: wanted[key] for key in tracked},
               "observed": {key: current[key] for key in tracked}}
    if pending["previous"].get("safesound") == 0:
        pending["previous"]["safesound"] = 1
    final = {"previous": {key: baseline[key] for key in requested if key in tracked},
             "expected": {key: requested[key] for key in requested if key in tracked}}
    return change, pending, final


def externally_changed(current, journal):
    return any(key in current and current[key] != value and
               (not journal.get("pending") or current[key] != journal.get("observed", {}).get(key))
               for key, value in journal.get("expected", {}).items())


def plan_effects(current, journal, requested, mode):
    target = requested.get("output", "")
    if target.startswith("AKG N9 Hybrid - AutoEq ANC"):
        condition = "studio" if target.endswith(" Studio") else "anc"
        if mode != "anc" or requested.get("eq_condition") != condition:
            raise ValueError("O AutoEq automático exige ANC e a condição interna aprovada na regra.")
    changes, pending, final = plan(
        current, journal, {key: value for key, value in requested.items() if key != "eq_condition"}, "EasyEffects")
    for direction in ("input", "output"):
        if direction not in changes:
            continue
        available = current.get("presets", {}).get(direction, [])
        baseline = pending["previous"][direction]
        if not isinstance(baseline, str) or baseline not in available:
            raise ValueError(f"Carregue um preset de {direction} que possa ser restaurado antes de automatizar.")
        if direction == "output" and baseline.startswith("AKG N9 Hybrid - AutoEq ANC"):
            raise ValueError("Escolha um preset inicial cuja condição acústica possa ser restaurada automaticamente.")
        wanted = changes[direction]
        if wanted not in available:
            raise ValueError(f"Preset EasyEffects indisponível: {wanted}")
    return changes, pending, final


def paused(state):
    return (state.get("session") is True or state.get("manual") is True
            or bool(state.get("app")) or state.get("until", 0) > time.time())
