import math
import sys
import wave
from array import array


def inspect_wav(path):
    with wave.open(str(path), "rb") as stream:
        if stream.getnchannels() != 1 or stream.getsampwidth() != 2:
            raise ValueError("Expected mono PCM16 WAV")
        rate = stream.getframerate()
        expected_bytes = stream.getnframes() * 2
        data = stream.readframes(stream.getnframes())
        if len(data) != expected_bytes or len(data) % 2:
            raise ValueError("Truncated WAV: frame data does not match header")
        samples = array("h", data)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples or rate <= 0:
        raise ValueError("Engine returned an empty WAV")
    peak = max(abs(s) for s in samples) / 32768
    rms = math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768
    clipping = sum(abs(s) >= 32760 for s in samples) / len(samples)
    findings = []
    if rms < 0.001:
        findings.append("near_silent_audio")
    if clipping > 0.001:
        findings.append("possible_clipping")
    return {
        "duration_seconds": len(samples) / rate,
        "sample_rate": rate,
        "peak": peak,
        "rms": rms,
        "clipped_fraction": clipping,
        "findings": findings,
        "review_status": "human_review_required",
        "checks_run": ["wav_structure", "peak", "rms", "clipped_fraction"],
        "content_verified": False,
        "asr_performed": False,
        "limits": "No word omissions, repetition, order, timbre, cut-off or loudness consistency check yet",
    }
