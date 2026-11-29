"""Technical PCM validation; no semantic or listening approval."""

import sys
import wave
from array import array

from .audio import inspect_wav


def technical_qc(path):
    quality = inspect_wav(path)
    longest = run = 0
    with wave.open(str(path), "rb") as stream:
        rate = stream.getframerate()
        block = max(1, rate // 50)
        while data := stream.readframes(block):
            samples = array("h", data)
            if sys.byteorder != "little":
                samples.byteswap()
            if not any(abs(sample) > 32 for sample in samples):
                run += len(samples)
                longest = max(longest, run)
            else:
                run = 0
    quality["longest_quiet_seconds"] = longest / rate
    if longest / rate >= 1.5:
        quality["findings"].append("extended_quiet_interval")
    quality["checks_run"] += ["pcm16_finite_encoding", "quiet_intervals_20ms"]
    quality["finite_samples"] = "PCM16 integers; NaN/Inf cannot be encoded in accepted format"
    quality["technical_status"] = "WARNING" if quality["findings"] else "PASS"
    quality["limits"] += "; quiet intervals use amplitude threshold 32/32768, not semantic cutoff detection"
    return quality
