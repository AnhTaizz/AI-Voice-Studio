"""Signal limits and unchanged PCM/history are acceptance boundaries, not voice quality scores."""

import copy
import wave
from array import array

import pytest
from fastapi.testclient import TestClient

from voice_studio.assembly import SEMANTIC, boundary_plan, semantic_boundary
from voice_studio.quality_service import QualityStudio
from voice_studio.resources import sha256
from voice_studio.segmentation import narration_segments
from voice_studio.speech_repair import SpeechRepair, assemble_excerpt, compare_speech
from voice_studio.web_api import create_app
from voice_studio.workspace import Workspace


def wav(path, values):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        stream.writeframes(array("h", values).tobytes())


def test_semantic_pause_preserves_quiet_tail_pcm_and_exact_phrase_slices(service, tmp_path):
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    wav(a, [1000] * 4800 + [0] * 19200)
    wav(b, [0] * 9600 + [1000] * 4800)
    before = [sha256(a), sha256(b)]
    plan = boundary_plan(a, b, "Sentence. ", 0.35, SEMANTIC)
    assert plan["added_frames"] == 0 and plan["resulting_quiet_seconds"] == 0.6
    assert semantic_boundary("Sentence.\n\n  ") == "paragraph"
    assert semantic_boundary("Sentence, ") == "clause"
    assert semantic_boundary("Scene.\n***\n") == "scene"
    sources = [
        dict(
            path=str(p),
            original="Sentence.\n\n",
            duration=0.5 if p == a else 0.3,
            segment_id=str(i),
            sha256=sha256(p),
        )
        for i, p in enumerate((a, b))
    ]
    result = assemble_excerpt(
        service.settings, sources, service.settings.assets / "evidence/short.wav", SEMANTIC
    )
    with wave.open(result["path"], "rb") as stream:
        assert stream.readframes(24000) == array("h", [1000] * 4800 + [0] * 19200).tobytes()
    assert before == [sha256(a), sha256(b)]
    text = "First related phrase stays together.\n\nA different paragraph follows. " * 3
    parts = narration_segments(text, 80, ("related phrase",))
    assert "".join(parts) == text and all(len(s) <= 80 for s in parts)
    assert all("related " not in s[-8:] for s in parts)
    with pytest.raises(ValueError):
        narration_segments("x" * 81, 80)


def test_checker_marks_uncertain_spoken_mismatch_without_rejecting_audio(tmp_path):
    path = tmp_path / "speech.wav"
    wav(path, [1500] * 4800 + [0] * 48000 + [1800] * 4800)
    asr = dict(
        text="same same extra",
        model_revision="pinned-asr",
        segments=[dict(words=[dict(word="same", start=0, end=1.1), dict(word="same", start=1.1, end=1.2)])],
    )
    result = compare_speech("same expected", asr, path)
    assert not result["automatically_rejected"] and not result["content_verified"]
    assert result["spoken_text"] == "same expected" and "recognition_or_pronunciation_mismatch" in [
        s["kind"] for s in result["suspects"]
    ]
    assert {
        "possible_repetition",
        "possible_prolonged_word",
        "unusual_quiet_interval",
        "possible_abrupt_end",
    } <= {s["kind"] for s in result["suspects"]}


def test_feedback_binds_export_checksum_segment_and_retains_owner_review(service):
    w = Workspace(service)
    p = w.create("Fixture", "First sentence. Second sentence.", "mock-tone")
    list(w.run(p["id"]))
    export = w.export(p["id"])
    q = QualityStudio(w)
    run = q.prepare({}, "feedback-fixture", "assembly_ab", p["id"])
    run["variants"] = [
        dict(label="A", status="succeeded", project_id=p["id"], export=w.get(p["id"])["exports"][-1])
    ]
    run["status"] = "succeeded"
    q.save(run)
    q.review(run["id"], "A", "Keep existing review")
    body = dict(
        variant="A",
        audio_sha256=export["manifest"]["audio_sha256"],
        at_seconds=0.05,
        issue="stumble",
        comment="Technical fixture mark",
    )
    with TestClient(create_app(service, legacy=False), headers={"X-Studio-Client": "web"}) as client:
        response = client.post(f"/api/v1/quality/runs/{run['id']}/listening-marks", json=body)
        assert response.status_code == 201
        record = response.json()
        assert record["segment_id"] == p["segments"][0]["id"]
        assert (
            client.get(f"/api/v1/quality/runs/{run['id']}/listening-marks").json()[0]["audio_sha256"]
            == body["audio_sha256"]
        )
    assert q.store.get("run", run["id"])["owner_review"]["comment"] == "Keep existing review"
    assert w.get(p["id"])["segments"][0]["review"] == "UNREVIEWED"
    repair = SpeechRepair(q)
    with pytest.raises(ValueError, match="Timestamp"):
        repair.mark(run["id"], {**body, "at_seconds": float("nan")})
    with pytest.raises(ValueError, match="changed"):
        repair.mark(run["id"], {**body, "audio_sha256": "0" * 64})
    repair_run = copy.deepcopy(run)
    repair_run["id"] = "a" * 32
    repair_run["repair_study"] = True
    repair_run["variants"][0]["repair_audio"] = dict(
        artifact="../../outside.wav", sha256="0" * 64, duration=1, timeline=[]
    )
    q.save(repair_run)
    with pytest.raises(ValueError):
        repair.artifact(repair_run["id"], "A")
