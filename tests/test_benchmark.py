from pathlib import Path

import pytest

from voice_studio.audio import inspect_wav
from voice_studio.benchmark import concatenate, split_text
from voice_studio.contracts import SynthesisRequest


def test_benchmark_segmentation_preserves_word_order_and_limit():
    text = ("Một chuyến đi có nhiều câu chuyện để nhớ. " * 30).strip()
    parts = split_text(text)
    assert " ".join(parts).split() == text.split()
    assert all(len(part) <= 140 for part in parts)
    with pytest.raises(ValueError):
        split_text("")


def test_benchmark_concat_has_measured_segment_timing(service, tmp_path):
    one = service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    target = tmp_path / "joined.wav"
    times = concatenate([Path(one["audio"]), Path(one["audio"])], target)
    assert inspect_wav(target)["duration_seconds"] == 1.2
    assert times == [{"segment": 0, "start": 0, "end": 0.5}, {"segment": 1, "start": 0.7, "end": 1.2}]
