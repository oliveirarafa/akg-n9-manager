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


def plan(current, journal, requested):
    """Preserve the initial value of each field across overlapping activities."""
    previous = journal.get("previous", {})
    expected = journal.get("expected", {})
    if any(key in current and current[key] != value and
           (not journal.get("pending") or current[key] != journal.get("observed", {}).get(key))
           for key, value in expected.items()):
        raise ValueError("O fone mudou fora da automação. Revise o estado e retome manualmente.")
    if any(key not in current for key in previous.keys() | requested.keys()):
        raise ValueError("O fone não confirmou todos os ajustes necessários")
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


def paused(state):
    return state.get("session") is True or state.get("manual") is True or state.get("until", 0) > time.time()
