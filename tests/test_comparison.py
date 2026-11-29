import csv
import json
from dataclasses import replace
from pathlib import Path

import pytest

from voice_studio.comparison import compare_voices, run_configured_benchmark
from voice_studio.compute import ResourceLimitError
from voice_studio.discovery import discover_voices
from voice_studio.engines.vieneu import VieneuTurboEngine
from voice_studio.library import VoiceLibrary
from voice_studio.model_manager import read_lock, register_model


def mock_voices(service):
    model = replace(service.registry.model("mock-v1"), id="mock-comparison")
    service.registry.add_model(model)
    for suffix in ("a", "b"):
        service.registry.add_voice(
            replace(service.registry.voice("mock-tone"), id="compare-" + suffix, model_id=model.id)
        )
    return ["compare-a", "compare-b"]


def test_same_text_comparison_exports_unrated_and_reuses_valid_audio(service):
    voices = mock_voices(service)
    result = compare_voices(service, voices, "Cùng một văn bản.")
    assert result["status"] == "PASS"
    assert all(r["owner_rating"] is None for r in result["results"])
    assert all(r["applied_parameters"] == {"seed": 0} for r in result["results"])
    assert all(j["request"]["text"] == result["text"] for j in service.registry.jobs())
    with open(result["csv"], encoding="utf-8-sig", newline="") as stream:
        exported = list(csv.DictReader(stream))
    assert len(exported) == 2 and all(r["owner_rating"] == "" for r in exported)
    assert json.loads(Path(result["json"]).read_text(encoding="utf-8"))["voice_ids"] == voices
    count = len(service.registry.jobs())
    repeated = compare_voices(service, voices, result["text"])
    assert all(r["preview_reused"] for r in repeated["results"]) and len(service.registry.jobs()) == count
    assert all(service.registry.reviews(v) == [] for v in voices)


@pytest.mark.parametrize("voices", [[], ["mock-tone"] * 2, ["mock-tone"] * 6])
def test_comparison_bounds_fail_before_jobs(service, voices):
    with pytest.raises(ValueError):
        compare_voices(service, voices, "Xin chào")
    assert service.registry.jobs() == []


def test_comparison_block_is_explicit_and_does_not_substitute_or_create_job(service, monkeypatch):
    register_model(service.registry, read_lock("vieneu-turbo-fp32"))
    import voice_studio.comparison as module

    monkeypatch.setattr(module.psutil, "virtual_memory", lambda: type("Memory", (), {"available": 1})())
    result = compare_voices(service, ["turbo-truc-ly"], "Xin chào")
    assert result["status"] == "PARTIAL" and result["results"][0]["audio"] is None
    assert result["results"][0]["voice_id"] == "turbo-truc-ly"
    assert result["results"][0]["resource_snapshot"]["required_ram_bytes"] == 2048 * 1024**2
    assert service.registry.jobs() == []


def test_full_corpus_selection_cannot_exceed_five(service, tmp_path):
    config = tmp_path / "benchmark.json"
    config.write_text(json.dumps({"voice_ids": ["mock-tone"] * 6, "maximum_voices": 6}), encoding="utf-8")
    with pytest.raises(ValueError, match="five"):
        run_configured_benchmark(service, config)
    assert service.registry.jobs() == []


def test_actual_preset_discovery_validates_hash_identity_and_names(service, monkeypatch):
    lock = read_lock("vieneu-turbo-fp32")
    register_model(service.registry, lock)

    def worker(self, payload, directory):
        assert payload["presets_file"] == lock["presets_file"]
        return {"presets": [{"name": v["name"], "gender": "unknown"} for v in lock["voices"]]}

    monkeypatch.setattr(VieneuTurboEngine, "run_payload", worker)
    result = discover_voices(service.settings, service.registry, lock["id"])
    assert len(result["presets"]) == 25
    monkeypatch.setattr(VieneuTurboEngine, "run_payload", lambda *a: {"presets": [{"name": "wrong voice"}]})
    with pytest.raises(ValueError, match="differs"):
        discover_voices(service.settings, service.registry, lock["id"])
    ids = [v.id for v in service.registry.voices()]
    assert len(ids) == len(set(ids))


def test_three_manifests_have_unique_voice_ids_and_native_contracts(service):
    for model_id in ("vieneu-nano", "vieneu-turbo-fp32", "piper-vais1000-medium"):
        register_model(service.registry, read_lock(model_id))
    voices = [v for v in service.registry.voices() if v.model_id != "mock-v1"]
    assert len(voices) == 37 and len({v.id for v in voices}) == 37
    assert VoiceLibrary(service)._preview_request("turbo-truc-ly", "Xin chào")[0].parameters == {}
    assert VoiceLibrary(service)._preview_request("piper-vais1000-0", "Xin chào")[0].parameters == {
        "speed": 1.0
    }


def test_resource_error_keeps_exact_snapshot():
    error = ResourceLimitError(500, 1000)
    assert error.snapshot["available_ram_bytes"] == 500 and error.snapshot["required_ram_bytes"] == 1000
