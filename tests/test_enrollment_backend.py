"""No human voice, model downloads or real weights in default tests."""

import json
import uuid
from types import SimpleNamespace

import pytest
from test_custom_voices import fake_backend as fake_backend
from test_custom_voices import prepared, tone

from voice_studio.artifacts import write_json
from voice_studio.contracts import SynthesisRequest
from voice_studio.custom_voice_backend import asset_lock, enroll_reference


def test_install_allowlist_matches_existing_model_codec_and_rejects_new_scope(monkeypatch):
    from voice_studio import custom_voice_backend as backend

    original = backend.config()
    lock = asset_lock()
    assert len(lock["files"]) == 4 and sum(f["bytes"] for f in lock["files"]) == 116287748
    changed = json.loads(json.dumps(original))
    changed["files"][0]["source"] = "unreviewed/new-model"
    monkeypatch.setattr(backend, "config", lambda: changed)
    with pytest.raises(ValueError, match="Unreviewed"):
        asset_lock()


def test_actual_cache_contract_reuses_codes_without_second_encode_and_blocks_corruption(
    service, tmp_path, monkeypatch
):
    from voice_studio import custom_voice_backend as backend

    studio, key, audio, _ = prepared(service, tmp_path)
    ref = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3), True)
    _, row, path = studio.reference(key, ref["id"])
    calls = []
    monkeypatch.setattr(backend, "runtime_fingerprint", lambda *_: "fixture-runtime")
    cfg = backend.config()
    cfg["sdk_sources"] = {}
    monkeypatch.setattr(backend, "config", lambda: cfg)
    monkeypatch.setattr(backend, "runtime_packages", lambda *_: tmp_path)
    monkeypatch.setattr(backend, "verify_bundle", lambda *_: tmp_path)
    monkeypatch.setattr(backend, "status", lambda *_: dict(missing=[]))
    monkeypatch.setattr(backend.psutil, "virtual_memory", lambda: SimpleNamespace(available=8 * 1024**3))

    def run(*args, **kwargs):
        calls.append(1)
        return dict(speaker_emb=[0.1] * 192, codes=[[1] * 16] * 40, metrics={"fixture": "MOCK_ENCODER"})

    monkeypatch.setattr("voice_studio.engines.vieneu.VieneuTurboEngine.run_payload", run)
    monkeypatch.setattr(backend.psutil, "virtual_memory", lambda: SimpleNamespace(available=1024**3))
    with pytest.raises(MemoryError, match="actual 1073741824") as blocked:
        enroll_reference(service, path, row)
    assert blocked.value.snapshot["required_ram_bytes"] == 3 * 1024**3
    assert not calls and not path.with_name("enrollment.json").exists()
    monkeypatch.setattr(backend.psutil, "virtual_memory", lambda: SimpleNamespace(available=8 * 1024**3))
    first = enroll_reference(service, path, row)
    second = enroll_reference(service, path, row)
    assert len(calls) == 1 and not first["cache_reused"] and second["cache_reused"]
    corrupt = json.loads(path.with_name("enrollment.json").read_text())
    corrupt["codes"][0][0] = 2
    write_json(path.with_name("enrollment.json"), corrupt)
    with pytest.raises(ValueError, match="checksum"):
        enroll_reference(service, path, row)
    assert len(calls) == 1


def test_statistics_clip_review_language_and_default_version_do_not_grant_training(
    service, tmp_path, fake_backend
):
    studio, key, audio, _ = prepared(service, tmp_path)
    clip = studio.clip(
        key, dict(audio_id=audio["id"], start=0, end=3, language="ja", transcript="Manual text")
    )
    stats = studio.statistics(studio.get(key))
    assert stats["clips"] == stats["transcribed_clips"] == 1 and stats["approved_clips"] == 0
    assert stats["languages"] == ["ja"] and stats["dataset_readiness"] == "NEEDS_CLIP_REVIEW"
    reviewed = studio.update_clip(key, clip["id"], dict(version=1, quality_status="OWNER_APPROVED"))
    stats = studio.statistics(studio.get(key))
    assert stats["approved_clips"] == 1 and not stats["training_ready"]
    assert stats["dataset_readiness"] == "CORPUS_REVIEWED_TRAINING_PENDING"
    studio.update_clip(key, clip["id"], dict(version=reviewed["version"], transcript="Changed text"))
    assert studio.statistics(studio.get(key))["approved_clips"] == 0
    Engine, calls = fake_backend
    engine = Engine()
    engine.settings = service.settings
    service.engines[engine.id] = engine
    for i in (0, 1):
        ref = studio.clip(key, dict(audio_id=audio["id"], start=i, end=i + 3), True)
        preview = studio.preview(key, ref["id"], "Fixture")
        studio.approve(key, ref["id"], dict(listening_approved=True, job_id=preview["job_id"]))
    current = studio.get(key)
    assert current["active_reference"] == "r0001"
    changed = studio.set_default(key, "r0002", current["revision"])
    assert changed["active_reference"] == "r0002" and changed["rights"]["commercial_status"] == "PENDING"
    assert studio.statistics(changed)["enrolled_references"] == 2
    from voice_studio.library import VoiceLibrary

    rows = [r for r in VoiceLibrary(service).rows() if r.get("profile_id") == key]
    assert {r["reference_version"]: r["default_reference"] for r in rows} == {"r0001": False, "r0002": True}


@pytest.mark.parametrize("partial", [False, True])
def test_existing_worker_batch_loads_once_and_keeps_valid_partial_previews(
    service, tmp_path, fake_backend, monkeypatch, partial
):
    from voice_studio import custom_voice_backend as backend

    studio, key, audio, _ = prepared(service, tmp_path)
    Engine, calls = fake_backend
    engine = Engine()
    engine.settings = service.settings
    service.engines[engine.id] = engine
    ref = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3), True)
    monkeypatch.setattr(backend, "runtime_fingerprint", lambda *_: "fixture-runtime")
    monkeypatch.setattr(backend, "verify_bundle", lambda *_: tmp_path)
    invocations = []

    def run(_self, payload, _folder, **kwargs):
        invocations.append(payload)
        for n, item in enumerate(payload["items"]):
            if partial and n == 1:
                raise RuntimeError("Fixture later inference failed")
            target = __import__("pathlib").Path(item["target"])
            target.write_bytes(tone(0.2))
            from voice_studio.resources import sha256

            write_json(
                target.with_suffix(".receipt.json"),
                dict(
                    id=item["id"],
                    request_sha256=item["request_sha256"],
                    audio_sha256=sha256(target),
                    inference_seconds=0.1,
                    load_seconds=0.3 if n == 0 else 0,
                    audio_seconds=0.2,
                    rtf=0.5,
                    worker_os_peak_rss_bytes_so_far=1234,
                ),
            )
        return dict(peak_worker_rss_bytes=1234, complete=True)

    monkeypatch.setattr("voice_studio.engines.vieneu.VieneuTurboEngine.run_payload", run)
    result = studio.preview_many(key, ref["id"], ["First fixture", "Second fixture"])
    assert len(invocations) == 1 and len(calls) == 1
    assert len(result["items"]) == (1 if partial else 2) and result["model_loads"] == 1
    assert result["status"] == ("partial" if partial else "completed")
    for row in result["items"]:
        assert service._existing_result(service.registry.job(row["job_id"]))
    assert studio.get(key)["production_approved"] is False


def test_startup_preserves_never_dispatched_remote_slots(service):
    key = uuid.uuid4().hex
    service.registry.create_job(key, SynthesisRequest("Synthetic", "nano-minh-quan", provider="kaggle"))
    before = service.registry.job(key)
    service.recover_jobs()
    after = service.registry.job(key)
    assert before == after and after["status"] == "pending" and after["attempts"] == 0
