import copy
import json

import pytest
from fastapi.testclient import TestClient
from test_credentials_gemini import FakeGemini, config

from voice_studio.assembly import DIRECTED
from voice_studio.direction_service import DirectionStudio
from voice_studio.gemini_provider import GeminiTextProvider, ProviderError
from voice_studio.intelligence_schema import SMOKE_TEXT
from voice_studio.quality_service import QualityStudio
from voice_studio.quality_store import QualityStore
from voice_studio.voice_direction import (
    contextual_segments,
    controls,
    local_directions,
    normalize_punctuation,
    realize,
    source_segments,
    validate_directions,
)
from voice_studio.web_api import create_app
from voice_studio.web_tasks import Conflict
from voice_studio.workspace import Workspace


def setup(service):
    w = Workspace(service)
    store = QualityStore(w)
    transport = FakeGemini()
    gemini = GeminiTextProvider(store, config(), transport)
    return w, store, DirectionStudio(w, store, gemini), transport


def test_contextual_slices_preserve_scenes_names_and_both_contexts():
    text = "Lan tự nhủ: mình nên chờ.\n\n“Masachika sẽ đến chứ?” Mai hỏi. Một lát sau, cậu xuất hiện."
    chunks = contextual_segments(text)
    assert "".join(chunks) == text and chunks[0].endswith("\n\n")
    sources = source_segments(chunks)
    assert sources[0]["context_after"] == chunks[1] and sources[1]["context_before"] == chunks[0]
    assert local_directions(sources)["segments"][0]["narration_type"] == "Internal monologue"
    assert local_directions(sources)["segments"][1]["narration_type"] == "Dialogue"
    prefixed = " \n\n" + text
    assert "".join(contextual_segments(prefixed)) == prefixed


@pytest.mark.parametrize(
    "change",
    [
        {"original_text_hash": "0" * 64},
        {"emotional_intensity": 4},
        {"confidence": True},
        {"emphasis_spans": ["invented source"]},
        {"command": "run shell"},
        {"narration_type": "Villain"},
    ],
)
def test_direction_json_rejects_stale_hallucinated_and_unbounded_controls(change):
    sources = source_segments(["Mai nhìn dòng sông và khẽ mỉm cười."])
    output = local_directions(sources)
    output["segments"][0].update(change)
    with pytest.raises(ValueError):
        validate_directions(output, sources)


def test_intended_emotion_cannot_become_turbo_rate_emphasis_or_spoken_instruction():
    sources = source_segments(["Mai nhìn dòng sông... Rồi khẽ mỉm cười."])
    direction = local_directions(sources)["segments"][0]
    direction.update(
        emotional_intent="sad", emotional_intensity=3, intended_pace="slow", emphasis_spans=["dòng sông"]
    )
    result = realize(direction, sources[0], "vieneu-turbo", {})
    assert "speed" not in result["effective"]["parameters"]
    assert result["effective"]["parameters"]["experiment"]["temperature"] == 0.75
    assert not result["effective"]["emotion_applied"] and "emotion" in result["unsupported_controls"]
    assert normalize_punctuation(sources[0]["original"]) == "Mai nhìn dòng sông… Rồi khẽ mỉm cười."
    assert sources[0]["original"] not in json.dumps(result["effective"], ensure_ascii=False)
    nano = realize(direction, sources[0], "vieneu-nano", {"seed": 7, "speed": 1.0})
    assert nano["effective"]["parameters"] == {"seed": 7, "speed": 0.92}
    assert not controls("vieneu-nano")["emotion_control_verified"]


def test_plan_reuse_cas_source_dictionary_invalidation_and_corrupt_cache(service):
    w, store, director, transport = setup(service)
    p = w.create("Direction fixture", "Mai ngắm mưa ngoài cửa. Cô khẽ mỉm cười.", "mock-tone")
    binding = director.binding(project_id=p["id"])
    plan = director.create(binding)
    assert director.create(binding)["cache_hit"] and not transport.calls
    service.registry.set_favorite("mock-tone", True)
    director.fresh(plan)
    assert director.binding(project_id=p["id"])["fingerprint"] == binding["fingerprint"]
    edited = copy.deepcopy(plan["directions"])
    edited["segments"][0]["emotional_intent"] = "gentle"
    assert director.edit(plan["id"], 1, edited)["revision"] == 2
    with pytest.raises(Conflict):
        director.edit(plan["id"], 1, edited)
    w.dictionary("Mai", "May")
    with pytest.raises(Conflict, match="từ điển"):
        director.fresh(plan)
    broken = store.get("direction", plan["id"])
    broken["directions"]["segments"][0]["confidence"] = 99
    store.put("direction", plan["id"], broken)
    with pytest.raises(ValueError, match="hỏng"):
        director.get(plan["id"])


def test_direction_fallback_keeps_shared_budget_and_does_not_send_unapproved_text(service):
    _, store, director, transport = setup(service)
    binding = director.binding("Một câu chuyện riêng tư.", "mock-tone")
    plan = director.create(binding, "gemini")
    assert plan["provider"] == "local" and plan["warning"] and transport.calls == []
    assert director.create(binding, "gemini")["cache_hit"]
    director.gemini.reserve(100, config())
    allowed = director.binding(SMOKE_TEXT, "mock-tone")
    capped = director.create(allowed, "gemini")
    assert capped["provider"] == "local" and transport.calls == []
    assert len(store.get("provider_budget", "gemini")) == 1


def test_fake_gemini_direction_context_structured_validation_and_cache(service):
    _, _, director, transport = setup(service)
    binding = director.binding(SMOKE_TEXT, "mock-tone")
    transport.output = local_directions(binding["sources"])
    result = director.create(binding, "gemini")
    assert result["provider"] == "gemini" and result["usage"]["schema_valid"]
    sent = json.dumps(transport.calls[-1][2], ensure_ascii=False)
    assert "context_before" in sent and "context_after" in sent and "original_text_hash" in sent
    assert "effective" not in sent and config().key not in sent
    assert director.create(binding, "gemini")["cache_hit"] and len(transport.calls) == 2


def test_gemini_corrupt_cached_builder_is_not_reused_or_automatically_refetched(service):
    _, store, director, transport = setup(service)
    client = director.gemini
    result = client.analyze(SMOKE_TEXT)
    corrupt = copy.deepcopy(result)
    corrupt.pop("builder_json")
    store.put("intelligence", result["cache_key"], corrupt)
    with pytest.raises(ProviderError, match="Cache"):
        client.analyze(SMOKE_TEXT)
    assert len(transport.calls) == 2


def test_applied_direction_recovery_export_and_feedback_bind_actual_audio(service):
    w, store, director, _ = setup(service)
    p = w.create("Listening fixture", "Mai nhìn dòng sông. " * 5, "mock-tone", limit=60)
    old = list(w.run(p["id"]))[-1]
    old_jobs = [s["current"]["job_id"] for s in old["segments"]]
    plan = director.create(director.binding(project_id=p["id"]))
    applied = director.apply_to_project(plan["id"], p["id"])
    assert all(s["status"] == "pending" and s["current"] for s in applied["segments"])
    rendered = list(w.run(p["id"]))[-1]
    assert all(w.valid(s) for s in rendered["segments"])
    assert all(len(s["versions"]) == 2 for s in rendered["segments"])
    assert all(service._output(job).joinpath("narration.wav").is_file() for job in old_jobs)
    exported = w.export(p["id"], assembly_policy=DIRECTED)
    assert exported["manifest"]["segments"][0]["direction"]["plan_id"] == plan["id"]
    assert exported["manifest"]["assembly_boundaries"][0]["target_seconds"] == 0.50
    segment = rendered["segments"][0]
    body = dict(
        project_id=p["id"],
        segment_id=segment["id"],
        audio_sha256=segment["current"]["sha256"],
        issues=["stress"],
        at_seconds=0.1,
        comment="Nhấn chưa phù hợp",
    )
    feedback = director.feedback(plan["id"], body)
    assert (
        feedback["job_id"] == segment["current"]["job_id"] and feedback["source"] == "explicit_owner_feedback"
    )
    body["audio_sha256"] = "0" * 64
    with pytest.raises(Conflict, match="Audio đã đổi"):
        director.feedback(plan["id"], body)
    assert len(store.list("direction_feedback")) == 1
    tampered = w.get(p["id"])
    tampered["segments"][0]["direction"]["realization_fingerprint"] = "changed"
    assert not w.valid(tampered["segments"][0])


def test_storytelling_ae_preserves_content_and_reuses_a_raw(service):
    w, store, director, _ = setup(service)
    studio = QualityStudio(w, store)
    studio.director = director
    corpus = studio.storytelling_corpus()
    assert len(corpus["cases"]) == 9
    text = "Mai ngắm mưa ngoài cửa.\n\nCô khẽ nói: “Ngày mai trời sẽ sáng.”"
    run = studio.prepare(dict(text=text, voice_id="mock-tone"), "storytelling-offline", "storytelling")
    studio.execute(dict(payload=dict(run_id=run["id"])), lambda: False)
    result = store.get("run", run["id"])
    assert result["status"] == "succeeded" and len(result["variants"]) == 5
    projects = [w.get(v["project_id"]) for v in result["variants"]]
    assert all("".join(s["original"] for s in p["segments"]) == text for p in projects)
    assert [s["current"]["sha256"] for s in projects[0]["segments"]] == [
        s["current"]["sha256"] for s in projects[1]["segments"]
    ]
    assert result["variants"][3]["direction_plan_id"]
    before = len(service.registry.jobs())
    studio.execute(dict(payload=dict(run_id=run["id"])), lambda: False)
    assert len(service.registry.jobs()) == before


def test_direction_api_no_auto_network_and_stale_edit_409(service):
    app = create_app(service, legacy=False)
    with TestClient(app) as client:
        headers = {"X-Studio-Client": "web"}
        response = client.post(
            "/api/v1/quality/direction",
            headers=headers,
            json=dict(text="Mai ngắm mưa.", voice_id="mock-tone"),
        )
        assert response.status_code == 200
        p = response.json()
        endpoint = "/api/v1/quality/direction/" + p["id"]
        assert (
            client.put(
                endpoint, headers=headers, json=dict(revision=1, directions=p["directions"])
            ).status_code
            == 200
        )
        assert (
            client.put(
                endpoint, headers=headers, json=dict(revision=1, directions=p["directions"])
            ).status_code
            == 409
        )


def test_saved_external_study_manual_resume_deduplicates_active_task(service):
    import threading

    app = create_app(service, legacy=False)
    release = threading.Event()
    app.state.tasks.handlers["quality_benchmark"] = lambda task, stop: (
        release.wait(5) and {"run_id": task["payload"]["run_id"]}
    )
    run = app.state.quality.prepare(
        dict(text="Mai ngắm mưa.", voice_id="mock-tone"), "external-study", "storytelling"
    )
    try:
        with TestClient(app) as client:
            headers = {"X-Studio-Client": "web"}
            endpoint = "/api/v1/quality/runs/" + run["id"] + "/resume"
            first = client.post(endpoint, headers=headers, json=dict(request_key="resume-one"))
            second = client.post(endpoint, headers=headers, json=dict(request_key="resume-two"))
            assert first.status_code == second.status_code == 202
            assert first.json()["task_id"] == second.json()["task_id"]
            release.set()
    finally:
        release.set()
