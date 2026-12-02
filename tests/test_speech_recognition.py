"""Real corpus WAV/SQLite with mocked ASR; real engine evidence is opt-in and reported separately."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_custom_voices import consent, prepared

from voice_studio.artifacts import write_json
from voice_studio.custom_voices import digest
from voice_studio.stt import SpeechToText, config, validate


def engine(monkeypatch, tmp_path, hook=None, partial=False):
    from voice_studio import stt

    original = config()
    original["sdk_sources"] = {}
    original.pop("shared_dependency", None)
    monkeypatch.setattr(stt, "config", lambda: original)
    monkeypatch.setattr(stt, "verify_bundle", lambda *_: tmp_path)
    monkeypatch.setattr(stt, "runtime_packages", lambda *_: tmp_path)
    monkeypatch.setattr(stt.psutil, "virtual_memory", lambda: SimpleNamespace(available=8 * 1024**3))
    calls = []

    def worker(_self, payload, run, stop, progress):
        calls.append(payload)
        for n, item in enumerate(payload["items"]):
            if partial and n > 0:
                break
            if hook:
                hook()
            value = dict(
                cache_key=item["cache_key"],
                audio_sha256=item["audio_sha256"],
                model_revision=config()["revision"],
                language="vi",
                language_probability=0.95,
                text="Synthetic transcript",
                audio_seconds=3,
                segments=[dict(start=0, end=2.5, text="Synthetic transcript", words=[])],
                metrics=dict(inference_seconds=0.1, load_seconds=0.2, rtf=0.1 / 3),
                origin="automatic",
                owner_approved=False,
            )
            value["worker_result_sha256"] = digest(value)
            write_json(Path(item["receipt"]), value)
            progress(n + 1)
        return dict(peak_worker_rss_bytes=1234, model_loads=1)

    monkeypatch.setattr(stt.SpeechToText, "run_worker", worker)
    return calls


def test_asr_cache_adoption_manual_review_and_approved_rerun_preserved(service, tmp_path, monkeypatch):
    studio, key, audio, _ = prepared(service, tmp_path)
    clip = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3))
    calls = engine(monkeypatch, tmp_path)
    speech = SpeechToText(studio)
    body = dict(voice_id=key, clip_ids=[clip["id"]], language="vi")
    result = speech.execute(body)
    row = studio.get(key)["clips"][0]
    assert (
        row["transcript_origin"]["kind"] == "automatic" and row["quality_status"] == "OWNER_REVIEW_REQUIRED"
    )
    assert result["automatic_approval"] is False and not result["training_ready"]
    revision = studio.get(key)["revision"]
    again = speech.execute(body)
    assert (
        len(calls) == 1 and again["completed"][0]["cache_reused"] and studio.get(key)["revision"] == revision
    )
    edited = studio.update_clip(key, clip["id"], dict(version=row["version"], transcript="Owner correction"))
    assert (
        edited["transcript_origin"]["kind"] == "manual"
        and "MANUAL_TEXT_CHANGED" in edited["alignment_status"]
    )
    approved = studio.update_clip(
        key, clip["id"], dict(version=edited["version"], quality_status="OWNER_APPROVED")
    )
    frozen = json.dumps(approved, sort_keys=True)
    speech.execute(body)
    assert len(calls) == 1 and json.dumps(studio.get(key)["clips"][0], sort_keys=True) == frozen
    snap = studio.freeze(key, reviewed_only=True)
    from voice_studio.training_readiness import inspect

    readiness = inspect(studio, key, snap["dataset_version"])
    assert not readiness["training_ready"] and any(
        v["code"] == "TRAINING_RIGHTS_PENDING" for v in readiness["issues"]
    )
    # Reload can find this speaker's durable task without exposing the private payload/owner.
    from fastapi.testclient import TestClient

    from voice_studio.web_api import create_app

    with TestClient(create_app(service, legacy=False)) as client:
        response = client.post(
            f"/api/v1/custom-voices/{key}/stt",
            headers={"X-Studio-Client": "web"},
            json=dict(clip_ids=[clip["id"]], language="vi", request_key="stt-approved-resume-test"),
        )
        assert response.status_code == 202
        dto = next(t for t in client.get("/api/v1/tasks").json() if t["id"] == response.json()["id"])
        assert dto["payload"]["voice_id"] == key and dto["payload"]["action"] == "corpus_stt"
        assert "owner" not in dto and "clip_ids" not in dto["payload"]


def test_partial_receipts_resume_and_invalid_timing_or_cache_rejected(service, tmp_path, monkeypatch):
    studio, key, audio, _ = prepared(service, tmp_path)
    a = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3))
    b = studio.clip(key, dict(audio_id=audio["id"], start=1, end=4))
    calls = engine(monkeypatch, tmp_path, partial=True)
    speech = SpeechToText(studio)
    body = dict(voice_id=key, clip_ids=[a["id"], b["id"]], language="auto")
    cancelled = speech.execute(body, should_stop=lambda: True)
    assert cancelled["status"] == "partial" and len(cancelled["failed"]) == 2 and not calls
    result = speech.execute(body)
    assert len(result["completed"]) == 1 and len(result["failed"]) == 1
    speech.execute(body)
    assert len(calls) == 2 and len(calls[1]["items"]) == 1
    row = studio.get(key)["clips"][0]
    cache = speech.folder(row["asr"]["cache_key"]) / "result.json"
    value = json.loads(cache.read_text())
    value["text"] = "Tampered"
    write_json(cache, value)
    with pytest.raises(ValueError, match="checksum"):
        speech.execute(body)
    bad = dict(
        audio_sha256=a["audio_sha256"],
        model_revision=config()["revision"],
        audio_seconds=3,
        text="x",
        language_probability=0.8,
        segments=[dict(start=0, end=5, words=[])],
    )
    with pytest.raises(ValueError, match="outside"):
        validate(bad, a["audio_sha256"], config()["revision"], 3)


def test_concurrent_owner_edit_wins_and_corpus_only_cannot_clone(service, tmp_path, monkeypatch):
    studio, key, audio, _ = prepared(service, tmp_path)
    clip = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3))

    def edit():
        studio.update_clip(key, clip["id"], dict(version=1, transcript="Concurrent manual edit"))

    engine(monkeypatch, tmp_path, hook=edit)
    result = SpeechToText(studio).execute(dict(voice_id=key, clip_ids=[clip["id"]], language="vi"))
    assert (
        "PRESERVED" in result["completed"][0]["status"]
        and studio.get(key)["clips"][0]["transcript"] == "Concurrent manual edit"
    )
    body = consent()
    body.update(corpus_only=True)
    body["rights"]["clone"] = False
    profile = studio.create(body)
    assert profile["rights"]["store"] and not profile["rights"]["clone"]
    with pytest.raises(ValueError, match="consent"):
        studio.require_rights(profile, cloning=True)
    studio.require_rights(profile)
