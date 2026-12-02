from pathlib import Path

from voice_studio.contracts import SynthesisRequest
from voice_studio.resources import sha256


def test_explicit_regeneration_retains_valid_cache_and_old_audio_version(service, monkeypatch):
    request = SynthesisRequest("A new technical cache preservation fixture", "mock-tone")
    first = service.generate(request)
    key = service.registry.job(first["job_id"])["cache_key"]
    cache = service.settings.assets / "cache/audio" / key / "narration.wav"
    before = (sha256(cache), cache.stat().st_mtime_ns)
    engine = service.engines["mock"]
    original = engine.synthesize

    def changed(request, model, voice, target):
        metrics = original(request, model, voice, target)
        data = bytearray(target.read_bytes())
        data[48:50] = b"\x10\x00"
        target.write_bytes(data)
        return metrics

    monkeypatch.setattr(engine, "synthesize", changed)
    second = service.generate(request, use_cache=False)
    assert sha256(Path(first["audio"])) != sha256(Path(second["audio"]))
    assert (sha256(cache), cache.stat().st_mtime_ns) == before
    cached = service.generate(request)
    assert cached["metrics"]["cache_hit"] and sha256(Path(cached["audio"])) == before[0]
