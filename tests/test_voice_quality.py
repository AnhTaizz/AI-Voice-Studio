import copy
import math
import wave
from array import array
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from voice_studio.acoustics import acoustic_profile
from voice_studio.assembly import ADAPTIVE, LEGACY, boundary_plan
from voice_studio.contracts import SynthesisRequest
from voice_studio.model_manager import read_lock, register_model
from voice_studio.production import cache_identity
from voice_studio.pronunciation import PronunciationLab
from voice_studio.quality_service import QualityStudio
from voice_studio.quality_settings import EXPERIMENT_VERSION, TURBO_DEFAULTS, turbo_experiment
from voice_studio.quality_store import QualityStore
from voice_studio.resources import sha256
from voice_studio.segmentation import semantic_segments
from voice_studio.text_intelligence import STARTER_NAMES, TextIntelligenceRouter, validate_result
from voice_studio.web_api import create_app
from voice_studio.workspace import Workspace


def wav(path, values, rate=1000):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(array("h", values).tobytes())


def entry(lab, **extra):
    return lab.save(
        dict(
            original_term="Touya",
            language="und",
            candidates=["Touya", "Tô ya"],
            compatibility={"voice_id": "mock-tone"},
            scope="global",
            **extra,
        )
    )


def test_adaptive_adds_only_missing_silence_and_never_trims(tmp_path):
    left, right = tmp_path / "left.wav", tmp_path / "right.wav"
    wav(left, [1000] * 100 + [0] * 300)
    wav(right, [0] * 100 + [1000] * 100)
    original = [sha256(left), sha256(right)]
    a = boundary_plan(left, right, "Sentence. ", 0.35, LEGACY)
    b = boundary_plan(left, right, "Sentence. ", 0.35, ADAPTIVE)
    assert a["added_frames"] == 350
    assert b["added_frames"] == 100 and b["resulting_quiet_seconds"] == 0.5
    wav(right, [0] * 500 + [1000] * 100)
    assert boundary_plan(left, right, "Sentence. ", 0.35, ADAPTIVE)["added_frames"] == 0
    assert sha256(left) == original[0]
    with pytest.raises(ValueError):
        boundary_plan(left, right, "x", float("nan"))


def test_sentence_segmentation_preserves_names_characters_and_limits():
    text = "  Touya gọi Elena-senpai.\n\n" + "Masachika và Kuze chờ ở đây, rồi cùng trở về. " * 9
    chunks = semantic_segments(text, 120, tuple(STARTER_NAMES))
    assert "".join(chunks) == text and max(map(len, chunks)) <= 120
    assert sum(c.count("Elena-senpai") for c in chunks) == 1
    assert sum(c.count("Masachika") for c in chunks) == 9
    with pytest.raises(ValueError):
        semantic_segments("A" * 200, 120, ("A" * 200,))


@pytest.mark.parametrize(
    "bad",
    [
        dict(temperature=True),
        dict(temperature=float("nan")),
        dict(max_chars=141),
        dict(top_k=1),
        dict(max_new_frames=301),
        dict(seed=1),
    ],
)
def test_turbo_experiment_rejects_unsupported_or_unsafe_options(bad):
    with pytest.raises(ValueError):
        turbo_experiment(dict(version=EXPERIMENT_VERSION, **bad))


def test_turbo_default_identity_and_each_sampling_factor(service):
    register_model(service.registry, read_lock("vieneu-turbo-fp32"))
    voice = service.registry.voice("turbo-ngoc-huyen")
    model = service.registry.model(voice.model_id)
    default = SynthesisRequest("Xin chào", voice.id)
    assert default.resolved_parameters(model.engine) == {}
    base = cache_identity(default, model, voice)
    normalized = dict(version=EXPERIMENT_VERSION, **TURBO_DEFAULTS)
    implicit = SynthesisRequest(
        default.text, voice.id, parameters={"experiment": {"version": EXPERIMENT_VERSION}}
    )
    explicit = SynthesisRequest(default.text, voice.id, parameters={"experiment": normalized})
    implicit.validate(model, voice)
    assert cache_identity(implicit, model, voice) == cache_identity(explicit, model, voice) != base
    for key, value in dict(
        max_chars=120, temperature=0.7, top_k=20, top_p=0.9, max_new_frames=250, repetition_penalty=1.1
    ).items():
        request = SynthesisRequest(
            default.text, voice.id, parameters={"experiment": {**normalized, key: value}}
        )
        request.validate(model, voice)
        assert cache_identity(request, model, voice) != cache_identity(explicit, model, voice)


def test_pronunciation_requires_approval_scope_and_version(service):
    w = Workspace(service)
    legacy = w.dictionary("GPU", "gi pi u")
    lab = PronunciationLab(w, QualityStore(w))
    item = entry(lab)
    assert w.spoken("Touya GPU", voice_id="mock-tone")[0] == "Touya gi pi u"
    with pytest.raises(ValueError):
        entry(lab)
    approved = lab.approve(item["id"], "Tô ya", item["version"])
    assert w.spoken("Touya GPU", voice_id="mock-tone")[0] == "Tô ya gi pi u"
    assert w.spoken("Touya GPU", voice_id="nano-minh-quan")[0] == "Touya gi pi u"
    with pytest.raises(ValueError):
        lab.approve(item["id"], "Touya", item["version"])
    saved = lab.save(
        {
            k: v
            for k, v in approved.items()
            if k
            in {
                "id",
                "version",
                "original_term",
                "language",
                "native_reading",
                "candidates",
                "compatibility",
                "scope",
                "scope_id",
                "provenance",
            }
        }
    )
    assert saved["review_status"] == "APPROVED"
    assert w.entries() == [legacy]


def test_reapply_invalidates_only_affected_audio_and_rejects_stale_diff(service):
    w = Workspace(service)
    p = w.create(
        "Keep audio", "Touya bước vào thư viện. " + "Một đoạn khác không có tên. " * 4, "mock-tone", limit=60
    )
    list(w.run(p["id"]))
    p = w.get(p["id"])
    old = copy.deepcopy(p)
    lab = PronunciationLab(w, QualityStore(w))
    item = entry(lab)
    lab.approve(item["id"], "Tô ya", item["version"])
    diff = lab.preview_reapply(p["id"])
    assert len(diff["changes"]) == 1 and not diff["persisted"]
    result = lab.reapply(p["id"], diff["token"])
    changed = w.get(p["id"])
    assert len(result["affected"]) == 1
    assert changed["segments"][1:] == old["segments"][1:]
    assert changed["segments"][0]["current"] == old["segments"][0]["current"]
    assert changed["segments"][0]["versions"] == old["segments"][0]["versions"]
    assert changed["segments"][0]["pronunciation_provenance"]
    assert changed["original_script"] == old["original_script"]
    with pytest.raises(ValueError):
        lab.reapply(p["id"], diff["token"])
    for s in old["segments"]:
        assert sha256(service._output(s["current"]["job_id"]) / "narration.wav") == s["current"]["sha256"]


def test_local_manual_cache_diff_and_provider_boundaries(service):
    w = Workspace(service)
    router = TextIntelligenceRouter(QualityStore(w))
    text = "Touya...  Touya gọi Masachika."
    first = router.analyze(text)
    assert not first["cache_hit"] and router.analyze(text)["cache_hit"]
    assert len([n for n in first["names"] if n["original_term"] == "Touya"]) == 1
    assert router.analyze(text, "disabled")["names"] == []
    selected = [i for i, s in enumerate(first["suggestions"]) if s["before"] == "..."]
    diff = router.apply(text, first["cache_key"], selected)
    assert "Touya…" in diff["updated"] and not diff["persisted"]
    with pytest.raises(ValueError):
        router.apply(text + "!", first["cache_key"], selected)
    with pytest.raises(ValueError):
        router.analyze(text, "gemini")
    manual = {k: first[k] for k in ("schema_version", "offset_unit", "names", "suggestions")}
    assert router.analyze(text, "manual", manual)["provider"] == "manual"
    manual["names"][0]["candidates"][0]["review_status"] = "APPROVED"
    with pytest.raises(ValueError):
        router.analyze(text, "manual", manual)
    with pytest.raises(ValueError):
        validate_result(
            dict(
                schema_version=1,
                names=[],
                suggestions=[dict(kind="punctuation", start=0, end=5, before="Touya", after="other")],
            ),
            text,
        )


def test_original_subtitles_frame_exact_pcm_and_old_export_preserved(service):
    w = Workspace(service)
    w.dictionary("Touya", "Tô ya")
    p = w.create("Subtitles", "Touya ở đây. " + "Mọi người cùng chờ. " * 5, "mock-tone", limit=45, pause=0.35)
    list(w.run(p["id"]))
    a = w.export(p["id"])
    old_hash = sha256(Path(a["audio"]))
    b = w.export(p["id"], assembly_policy=ADAPTIVE)
    assert "Touya" in (Path(b["directory"]) / "subtitles.srt").read_text(encoding="utf-8")
    assert "Tô ya" not in (Path(b["directory"]) / "subtitles.srt").read_text(encoding="utf-8")
    with wave.open(b["audio"], "rb") as combined:
        data = combined.readframes(combined.getnframes())
    for s in b["manifest"]["segments"]:
        with wave.open(str(Path(b["directory"]) / s["artifact"]), "rb") as segment:
            raw = segment.readframes(segment.getnframes())
        assert data[2 * s["start_frame"] : 2 * s["end_frame"]] == raw
    assert sha256(Path(a["audio"])) == old_hash
    app = create_app(service, legacy=False)
    with TestClient(app) as client:
        spoken = client.get(
            f"/api/v1/projects/{p['id']}/exports/{b['manifest']['export_version']}/subtitles.spoken.srt"
        )
        assert spoken.status_code == 200 and "Tô ya" in spoken.text


def test_quality_ab_reuses_raw_and_resumes_without_duplicates(service, monkeypatch):
    w = Workspace(service)
    p = w.create("Source", "Một câu chuyện. " * 7, "mock-tone", limit=50)
    list(w.run(p["id"]))
    w.export(p["id"], 0.35)
    original = w.get(p["id"])
    q = QualityStudio(w)
    run = q.prepare({}, "test-ab", "assembly_ab", p["id"])
    assert run["pause"] == 0.35

    def forbidden(*a, **kw):
        raise AssertionError("A/B must never synthesize")

    monkeypatch.setattr(service, "generate", forbidden)
    task = dict(payload=dict(run_id=run["id"]))
    q.execute(task, lambda: False)
    finished = q.store.get("run", run["id"])
    q.execute(task, lambda: False)
    assert finished["status"] == "succeeded"
    assert q.prepare({}, "test-ab", "assembly_ab", p["id"])["id"] == run["id"]
    assert w.get(p["id"]) == original
    for v in finished["variants"]:
        clone = w.get(v["project_id"])
        assert len(clone["exports"]) == 1
        assert [s["current"] for s in clone["segments"]] == [s["current"] for s in original["segments"]]
        assert v["metrics"]["raw_audio_reused"] and v["metrics"]["rtf"] is None
    assert finished["voice_quality_approval"] == "PENDING_OWNER_REVIEW" and finished["owner_review"] is None
    q.review(run["id"], "B", "Owner fixture preference")
    q.save(finished)  # A late worker save must not erase a listening choice.
    assert q.store.get("run", run["id"])["owner_review"]["preferred_variant"] == "B"


def test_acoustics_known_sine_is_diagnostic_only(tmp_path):
    path = tmp_path / "sine.wav"
    rate = 16000
    wav(path, [0] * 3200 + [round(8000 * math.sin(2 * math.pi * 200 * i / rate)) for i in range(rate)], rate)
    result = acoustic_profile(path)
    assert 190 < result["f0"]["median_hz"] < 210
    assert result["silence"]["total_seconds"] >= 0.18
    assert not result["content_verified"] and result["voice_quality_approval"] == "PENDING_OWNER_REVIEW"


def test_study_cancel_resume_and_corrupt_completed_artifact(service):
    w = Workspace(service)
    q = QualityStudio(w)
    run = q.prepare(dict(text="Touya chờ ở thư viện. Một câu khác.", voice_id="mock-tone"), "controlled")
    task = dict(payload=dict(run_id=run["id"]))
    q.execute(task, lambda: True)
    assert q.store.get("run", run["id"])["status"] == "cancelled"
    q.execute(task, lambda: False)
    finished = q.store.get("run", run["id"])
    assert finished["status"] == "succeeded"
    a, b, c, d, e = finished["variants"]
    assert [s["current"]["sha256"] for s in w.get(a["project_id"])["segments"]] == [
        s["current"]["sha256"] for s in w.get(b["project_id"])["segments"]
    ]
    assert "Tô-ya" in "".join(s["spoken"] for s in w.get(c["project_id"])["segments"])
    assert (
        w.get(d["project_id"])["original_script"] == w.get(e["project_id"])["original_script"] == run["text"]
    )
    count = len(service.registry.jobs())
    q.execute(task, lambda: False)
    assert len(service.registry.jobs()) == count
    artifact = service.settings.assets / a["export"]["artifact"] / "narration.wav"
    artifact.write_bytes(b"broken")
    with pytest.raises(ValueError, match="Artifact study"):
        q.execute(task, lambda: False)
    assert len(service.registry.jobs()) == count


def test_quality_api_preview_idempotency_schema_and_approval(service):
    import time

    app = create_app(service, legacy=False)
    with TestClient(app, headers={"X-Studio-Client": "web"}) as client:
        item = client.post(
            "/api/v1/pronunciation/entries",
            json=dict(
                original_term="Touya",
                candidates=["Touya", "Tô ya"],
                scope="global",
                compatibility={"voice_id": "mock-tone"},
            ),
        ).json()
        body = dict(
            candidate="Tô ya",
            context="Touya bước vào thư viện.",
            voice_id="mock-tone",
            request_key="preview-once",
        )
        url = f"/api/v1/pronunciation/entries/{item['id']}/preview"
        task = client.post(url, json=body).json()
        assert client.post(url, json=body).json()["task_id"] == task["task_id"]
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            done = client.get("/api/v1/tasks/" + task["task_id"]).json()
            if done["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.03)
        assert done["status"] == "succeeded", done
        assert done["result"]["spoken_context"] == "Tô ya bước vào thư viện."
        assert client.get(done["result"]["audio_url"]).status_code == 200
        assert app.state.workspace.spoken("Touya", voice_id="mock-tone")[0] == "Touya"
        assert (
            client.post(
                f"/api/v1/pronunciation/entries/{item['id']}/approve",
                json=dict(reading="Tô ya", version=item["version"]),
            ).status_code
            == 200
        )
        assert app.state.workspace.spoken("Touya", voice_id="mock-tone")[0] == "Tô ya"
        bad = client.post("/api/v1/intelligence/analyze", json=dict(text="Touya", mode="gemini"))
        assert bad.status_code == 400
