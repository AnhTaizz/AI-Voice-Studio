import json
import wave
from pathlib import Path

import pytest

from voice_studio.contracts import SynthesisRequest
from voice_studio.engine_catalog import EngineCatalog
from voice_studio.model_manager import read_lock, register_model, validate_lock
from voice_studio.production import cache_identity
from voice_studio.resources import preflight


@pytest.mark.parametrize(
    "model_id,voice_id,rate",
    [("vieneu-turbo-fp32", "turbo-truc-ly", 48000), ("piper-vais1000-medium", "piper-vais1000-0", 22050)],
)
def test_routes_model_native_rate_and_rejects_unsupported_capabilities(
    service, monkeypatch, model_id, voice_id, rate
):
    lock = read_lock(model_id)
    register_model(service.registry, lock)
    model = service.registry.model(model_id)
    voice = service.registry.voice(voice_id)
    with pytest.raises(ValueError, match="Unsupported parameters"):
        SynthesisRequest("Xin chào", voice_id, parameters={"seed": 0}).validate(model, voice)
    if not model.capabilities.speed_control:
        with pytest.raises(ValueError):
            SynthesisRequest("Xin chào", voice_id, parameters={"speed": 1.1}).validate(model, voice)
    called = []

    class Stub:
        def synthesize(self, request, actual_model, actual_voice, target):
            called.append((actual_model.id, actual_voice.id))
            with wave.open(str(target), "wb") as out:
                out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                out.writeframes(b"\x00\x10" * rate)
            return {"engine": "fixture-only", "inference_seconds": 0.1}

    service.engines[model.engine] = Stub()
    import voice_studio.compute as compute

    class RAM:
        available = 16 * 1024**3

    monkeypatch.setattr(compute.psutil, "virtual_memory", lambda: RAM())
    result = service.generate(SynthesisRequest("Xin chào", voice_id))
    assert called == [(model_id, voice_id)]
    assert result["quality"]["sample_rate"] == rate
    data = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    assert "seed" not in data["parameters"] and data["model"]["engine"] == model.engine


def test_nano_cache_contract_is_backward_compatible(service):
    old = json.loads(
        (Path(__file__).parents[1] / "docs/evidence/sample-manifest.json").read_text(encoding="utf-8")
    )
    text = (Path(__file__).parents[1] / "examples/vietnamese.txt").read_text(encoding="utf-8").strip()
    voice = service.registry.voice("nano-minh-quan")
    assert (
        cache_identity(SynthesisRequest(text, voice.id), service.registry.model(voice.model_id), voice)
        == old["cache_key"]
    )


def test_phase2_budget_is_enforced(settings):
    settings.prepare()
    path = settings.assets / "state/phase2-budget.json"
    path.write_text(json.dumps({"baseline_assets_bytes": 0, "additional_limit_bytes": 1}), encoding="utf-8")
    with pytest.raises(OSError, match="Phase 2"):
        preflight(settings, 2)


@pytest.mark.parametrize("name", ["../model.onnx", "/tmp/model.onnx", "a/../../x", "C:/x", "a\\x"])
def test_artifact_relative_path_cannot_escape_bundle(name):
    lock = read_lock("vieneu-turbo-fp32")
    lock["files"][0]["name"] = name
    with pytest.raises(ValueError):
        validate_lock(lock)


def test_ready_needs_actual_smoke_and_current_fingerprint(service, monkeypatch):
    lock = read_lock()
    model = service.registry.model(lock["id"])
    import voice_studio.engine_catalog as module

    monkeypatch.setattr(module, "model_status", lambda *a, **k: {"status": "READY"})
    monkeypatch.setattr(EngineCatalog, "fingerprint", lambda *a: "current")
    assert EngineCatalog(service).status(model)["engine_status"] == "VERIFIED_NEEDS_SMOKE"
    service.registry.record_engine_validation(model.id, {"fingerprint": "stale", "job_id": "missing"})
    assert EngineCatalog(service).status(model)["engine_status"] != "READY"
