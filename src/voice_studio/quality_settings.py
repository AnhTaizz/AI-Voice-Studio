"""Versioned, opt-in Turbo experiment settings. Pure stdlib; also loaded by the isolated worker."""

import math

TURBO_DEFAULTS = dict(
    max_chars=140, temperature=0.8, top_k=25, top_p=0.95, max_new_frames=300, repetition_penalty=1.2
)
EXPERIMENT_VERSION = "quality-sprint-01-v1"


def turbo_experiment(value):
    if not isinstance(value, dict) or value.get("version") != EXPERIMENT_VERSION:
        raise ValueError("Experimental Turbo settings require an explicit supported version")
    if set(value) - {"version", *TURBO_DEFAULTS}:
        raise ValueError("Unsupported Turbo experiment parameter")
    result = {"version": EXPERIMENT_VERSION, **TURBO_DEFAULTS, **value}
    limits = dict(
        max_chars=(80, 140),
        temperature=(0.65, 1.0),
        top_k=(10, 50),
        top_p=(0.8, 1.0),
        max_new_frames=(128, 300),
        repetition_penalty=(1.0, 1.3),
    )
    for key, (low, high) in limits.items():
        number = result[key]
        if type(number) not in (int, float) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f"Experimental {key} must be within {low}..{high}")
        if key in ("max_chars", "top_k", "max_new_frames") and type(number) is not int:
            raise ValueError(f"Experimental {key} must be an integer")
    return result
