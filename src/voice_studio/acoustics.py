"""Bounded acoustic diagnostics. These are not naturalness or pronunciation scores."""

import math
import statistics
import sys
import wave
from array import array

from .segment_qc import technical_qc


def percentile(values, fraction):
    if not values:
        return None
    values = sorted(values)
    position = (len(values) - 1) * fraction
    lo = int(position)
    return values[lo] + (values[min(lo + 1, len(values) - 1)] - values[lo]) * (position - lo)


def acoustic_profile(path, estimate_pitch=True):
    quality = technical_qc(path)
    silence = []
    quiet = 0
    reduced = array("h")
    offset = 0
    with wave.open(str(path), "rb") as stream:
        rate = stream.getframerate()
        if stream.getnchannels() != 1 or stream.getsampwidth() != 2 or stream.getnframes() / rate > 1800:
            raise ValueError("Acoustic study requires mono PCM16, bounded to 30 minutes")
        block = max(1, rate // 50)
        stride = max(1, round(rate / 4000))
        while data := stream.readframes(block):
            samples = array("h", data)
            if sys.byteorder != "little":
                samples.byteswap()
            if max((abs(s) for s in samples), default=0) <= 64:
                quiet += len(samples)
            elif quiet:
                silence.append(quiet / rate)
                quiet = 0
            if estimate_pitch:
                reduced.extend(samples[(-offset) % stride :: stride])
            offset += len(samples)
        if quiet:
            silence.append(quiet / rate)
    f0 = []
    sampled = 0
    if estimate_pitch:
        analysis_rate = rate / stride
        window = round(analysis_rate * 0.04)
        hop = round(analysis_rate * 0.1)
        minimum = max(1, int(analysis_rate / 400))
        maximum = min(window // 2, math.ceil(analysis_rate / 80))
        for start in range(0, max(0, len(reduced) - window), hop):
            sampled += 1
            values = reduced[start : start + window]
            mean = sum(values) / window
            values = [x - mean for x in values]
            if sum(x * x for x in values) / window < 256**2:
                continue
            correlations = []
            for lag in range(minimum, maximum + 1):
                left = values[:-lag]
                right = values[lag:]
                denom = math.sqrt(sum(x * x for x in left) * sum(y * y for y in right))
                corr = sum(x * y for x, y in zip(left, right)) / denom if denom else 0
                correlations.append((corr, lag))
            peaks = [
                (corr, lag)
                for i, (corr, lag) in enumerate(correlations)
                if 0 < i < len(correlations) - 1
                and corr >= correlations[i - 1][0]
                and corr >= correlations[i + 1][0]
            ]
            if not peaks:
                continue
            best = max(c for c, _ in peaks)
            eligible = [lag for corr, lag in peaks if corr >= max(0.65, best - 0.015)]
            if eligible:
                f0.append(analysis_rate / min(eligible))
    return dict(
        quality=quality,
        silence=dict(
            threshold_pcm16=64,
            window_ms=20,
            intervals=len(silence),
            total_seconds=sum(silence),
            p50_seconds=percentile(silence, 0.5),
            p90_seconds=percentile(silence, 0.9),
            longest_seconds=max(silence, default=0),
            seconds=silence,
        ),
        f0=dict(
            method="autocorrelation-4k-v1",
            range_hz=[80, 400],
            sampled_frames=sampled,
            voiced_estimates=len(f0),
            median_hz=statistics.median(f0) if f0 else None,
            p10_hz=percentile(f0, 0.1),
            p90_hz=percentile(f0, 0.9),
            std_hz=statistics.pstdev(f0) if len(f0) > 1 else None,
            limits="Unaligned heuristic; octave errors, unvoiced frames and sampling uncertainty. Not a listening score.",
        ),
        voice_quality_approval="PENDING_OWNER_REVIEW",
        content_verified=False,
    )
