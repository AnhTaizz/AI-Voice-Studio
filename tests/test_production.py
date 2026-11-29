import json
from pathlib import Path

import pytest

from voice_studio.contracts import SynthesisRequest
from voice_studio.engines.mock import MockEngine
from voice_studio.production import ProductionService


def test_mock_end_to_end_persists_provenance_and_cache(service, settings):
    request = SynthesisRequest("Xin chào Việt Nam!", "mock-tone")
    first = service.generate(request)
    second = ProductionService(settings).generate(request)
    assert first["quality"]["duration_seconds"] == 0.5
    assert first["metrics"]["cache_hit"] is False
    assert second["metrics"]["cache_hit"] is True
    manifest = json.loads(Path(first["manifest"]).read_text(encoding="utf-8"))
    assert manifest["model"]["revision"] == "1"
    assert manifest["metrics"]["synthetic_test_tone"] is True
    assert manifest["review_status"] == "human_review_required"
    output = Path(first["audio"]).parent
    assert (output / "script.original.txt").read_text(encoding="utf-8") == request.text
    assert (output / "script.spoken.txt").read_text(encoding="utf-8") == request.text
    assert json.loads((output / "timestamps.json").read_text())["alignment_performed"] is False
    with service.registry.connect() as db:
        assert db.execute("SELECT status FROM jobs").fetchall() == [("succeeded",), ("succeeded",)]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"text": ""},
        {"text": "x" * 601},
        {"provider": "modal"},
        {"language": "en"},
        {"parameters": {"emotion": "happy"}},
        {"parameters": {"speed": 1.2}},
        {"parameters": {"seed": -1}},
        {"audio_format": "mp3"},
    ],
)
def test_invalid_request_never_dispatches_or_creates_job(service, kwargs):
    args = {"text": "Xin chào", "voice_id": "mock-tone", **kwargs}
    with pytest.raises(ValueError):
        service.generate(SynthesisRequest(**args))
    with service.registry.connect() as db:
        assert db.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


def test_corrupt_cache_is_regenerated(service):
    request = SynthesisRequest("Thử bộ nhớ đệm", "mock-tone")
    service.generate(request)
    cached = next((service.settings.assets / "cache/audio").rglob("narration.wav"))
    cached.write_bytes(b"corrupted")
    result = service.generate(request)
    assert result["metrics"]["cache_hit"] is False
    assert result["quality"]["duration_seconds"] == 0.5


def test_failure_is_durable_and_never_retried(settings):
    class BrokenEngine:
        calls = 0

        def synthesize(self, *args):
            self.calls += 1
            raise RuntimeError("intentional worker error")

    engine = BrokenEngine()
    service = ProductionService(settings, engines={"mock": engine})
    with pytest.raises(RuntimeError, match="intentional worker error"):
        service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    assert engine.calls == 1
    with service.registry.connect() as db:
        assert db.execute("SELECT status,error FROM jobs").fetchone() == (
            "failed",
            "intentional worker error",
        )
    assert len(list(settings.assets.glob("outputs/*/failure.json"))) == 1


def test_different_seed_changes_cache_identity(service):
    service.generate(SynthesisRequest("Xin chào", "mock-tone", parameters={"seed": 0}))
    result = service.generate(SynthesisRequest("Xin chào", "mock-tone", parameters={"seed": 1}))
    assert result["metrics"]["cache_hit"] is False


def test_favorite_change_does_not_invalidate_audio_cache(service):
    request = SynthesisRequest("Xin chào", "mock-tone")
    service.generate(request)
    service.registry.set_favorite("mock-tone", True)
    assert service.generate(request)["metrics"]["cache_hit"] is True


def test_invalid_wav_fails_job(settings):
    class EmptyEngine(MockEngine):
        def synthesize(self, request, model, voice, target):
            target.write_bytes(b"not a wav")
            return {"inference_seconds": 0}

    service = ProductionService(settings, engines={"mock": EmptyEngine()})
    with pytest.raises(Exception):
        service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    with service.registry.connect() as db:
        assert db.execute("SELECT status FROM jobs").fetchone()[0] == "failed"


@pytest.mark.parametrize("broken", [[], {}, {"sha256": "placeholder"}])
def test_malformed_cache_metadata_is_regenerated(service, broken):
    request = SynthesisRequest("Thử metadata", "mock-tone")
    service.generate(request)
    metadata = next((service.settings.assets / "cache/audio").rglob("entry.json"))
    metadata.write_text(json.dumps(broken), encoding="utf-8")
    result = service.generate(request)
    assert result["metrics"]["cache_hit"] is False
