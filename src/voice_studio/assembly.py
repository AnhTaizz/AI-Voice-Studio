"""Versioned boundary timing. Never remove or fade a single raw PCM frame."""

import math
import sys
import wave
from array import array

LEGACY = "legacy-fixed-v1"
ADAPTIVE = "adaptive-silence-v1"
DIRECTED = "director-pause-v1"
SEMANTIC = "adaptive-semantic-v2"
SEMANTIC_TARGETS = {"scene": 0.9, "paragraph": 0.65, "sentence": 0.42, "clause": 0.22, "continuation": 0.08}
TARGETS = {"paragraph": 0.70, "sentence": 0.50, "clause": 0.30, "continuation": 0.12}


def policy_config(policy):
    if policy not in (LEGACY, ADAPTIVE, DIRECTED, SEMANTIC):
        raise ValueError("Unsupported versioned assembly policy")
    return {
        "id": policy,
        "targets_seconds": SEMANTIC_TARGETS
        if policy == SEMANTIC
        else TARGETS
        if policy in (ADAPTIVE, DIRECTED)
        else None,
        "edge_window_ms": 10,
        "edge_peak_threshold_pcm16": 64,
        "trim": False,
        "fade": False,
    }


def boundary_kind(text):
    if text.endswith(("\n\n", "\r\n\r\n")):
        return "paragraph"
    tail = text.rstrip().rstrip("”\"'’)]」』")
    if tail.endswith((".", "?", "!", "…")):
        return "sentence"
    if tail.endswith((",", ";", ":", "—", "–")):
        return "clause"
    return "continuation"


def semantic_boundary(text):
    """Explicit scene markers only; never trim speech to reach a pause target."""
    import re

    if re.search(r"\n[ \t]*(?:\*\s*\*\s*\*|#{3,}|-{3,})[ \t]*\n[ \t]*$", text):
        return "scene"
    if re.search(r"\n[ \t]*\r?\n[ \t]*$", text):
        return "paragraph"
    return boundary_kind(text)


def quiet_edges(path, threshold=64):
    with wave.open(str(path), "rb") as stream:
        if stream.getnchannels() != 1 or stream.getsampwidth() != 2:
            raise ValueError("Boundary analysis requires native mono PCM16")
        rate, frames = stream.getframerate(), stream.getnframes()
        block = max(1, round(rate * 0.01))
        # A 5 s cap bounds scanning while preserving every source frame.
        count = min(frames, rate * 5)
        first = stream.readframes(count)
        stream.setpos(max(0, frames - count))
        last = stream.readframes(count)

    def samples(data):
        values = array("h", data)
        if sys.byteorder != "little":
            values.byteswap()
        return values

    def edge(values):
        total = 0
        for i in range(0, len(values), block):
            window = values[i : i + block]
            if max((abs(v) for v in window), default=0) > threshold:
                break
            total += len(window)
        return total

    lead = edge(samples(first))
    tail = edge(samples(last)[::-1])
    if lead == frames:
        tail = 0
    return dict(
        leading_frames=lead,
        trailing_frames=tail,
        sample_rate=rate,
        window_ms=10,
        threshold_pcm16=threshold,
        scan_cap_seconds=5,
    )


def boundary_plan(previous, following, original, pause, policy=LEGACY, intended_target=None):
    policy_config(policy)
    if type(pause) not in (float, int) or not math.isfinite(pause) or not 0 <= pause <= 5:
        raise ValueError("Pause must be finite and within 0..5 seconds")
    left, right = quiet_edges(previous), quiet_edges(following)
    if left["sample_rate"] != right["sample_rate"]:
        raise ValueError("Mixed sample rates are unsupported")
    rate = left["sample_rate"]
    kind = semantic_boundary(original) if policy == SEMANTIC else boundary_kind(original)
    target = pause if policy == LEGACY else (SEMANTIC_TARGETS if policy == SEMANTIC else TARGETS)[kind]
    if policy == DIRECTED:
        if type(intended_target) not in (int, float) or intended_target not in (0.12, 0.30, 0.50, 0.70):
            raise ValueError("Directed pause needs a validated source-bound target")
        target = intended_target
    measured = left["trailing_frames"] + right["leading_frames"]
    added = round(pause * rate) if policy == LEGACY else max(0, round(target * rate) - measured)
    return dict(
        kind=kind,
        target_seconds=target,
        **({"intended_target_seconds": intended_target} if policy == DIRECTED else {}),
        trailing_frames=left["trailing_frames"],
        leading_frames=right["leading_frames"],
        added_frames=added,
        resulting_quiet_seconds=(measured + added) / rate,
        sample_rate=rate,
    )
