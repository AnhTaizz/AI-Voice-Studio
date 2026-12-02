"""Local React-facing routes for controlled studies and pronunciation. No external provider calls."""

import json
import re

from fastapi.responses import FileResponse, Response

from .assembly import ADAPTIVE, LEGACY, policy_config
from .contracts import SynthesisRequest
from .intelligence_schema import SMOKE_TEXT
from .library import default_parameters
from .pronunciation import PronunciationLab
from .quality_service import QualityStudio, substitute
from .quality_store import QualityStore
from .resources import exclusive_lock, sha256
from .text_intelligence import TextIntelligenceRouter, bounded_text, text_hash


def register_quality_routes(app, w, tasks, idle, safe_id, public_error):
    store = QualityStore(w)
    lab = PronunciationLab(w, store)
    intelligence = TextIntelligenceRouter(store)
    quality = QualityStudio(w, store)
    from .direction_service import DirectionStudio

    director = DirectionStudio(w, store, intelligence.gemini)
    quality.director = director
    app.state.director = director
    tasks.handlers.update(
        quality_benchmark=quality.execute, quality_ab=quality.execute, quality_sampling=quality.execute
    )
    app.state.quality = quality
    app.state.pronunciation = lab
    app.state.intelligence = intelligence

    from .speech_repair import SpeechRepair

    repair = SpeechRepair(quality)
    app.state.speech_repair = repair

    @app.get("/api/v1/quality/runs/{key}/repair-audio/{label}")
    def repair_audio(key, label):
        _, _, path = repair.artifact(safe_id(key), label)
        return FileResponse(path, media_type="audio/wav")

    @app.get("/api/v1/quality/runs/{key}/listening-marks")
    def listening_marks(key):
        return repair.marks(safe_id(key))

    @app.post("/api/v1/quality/runs/{key}/listening-marks", status_code=201)
    def listening_mark(key, body: dict):
        return repair.mark(safe_id(key), body)

    tasks.handlers["speech_repair_generate"] = repair.generate

    @app.post("/api/v1/quality/runs/{key}/repair-candidate", status_code=202)
    def repair_candidate(key, body: dict):
        run = store.get("run", safe_id(key))
        if not run.get("repair_segment_id"):
            raise ValueError("A source-bound segment listening group is required")
        return tasks.submit(
            dict(action="speech_repair_generate", run_id=key, option=body["option"]),
            body["request_key"],
            run["source_project_id"],
        )

    @app.post("/api/v1/quality/runs/{key}/apply-repair")
    def apply_repair(key, body: dict):
        idle(repair.store.get("run", safe_id(key))["source_project_id"])
        return repair.apply(safe_id(key), body)

    @app.post("/api/v1/projects/{key}/segments/{segment_id}/select-version")
    def select_version(key, segment_id, body: dict):
        idle(safe_id(key))
        if body.get("confirmed") is not True:
            raise ValueError("Explicit version selection required")
        w.select_audio_version(key, segment_id, safe_id(body["job_id"]), body["expected_audio_sha256"])
        return dict(project_id=key, segment_id=segment_id, status="SELECTED_EXPORT_STALE")

    @app.get("/api/v1/provider-status")
    def provider_health():
        from .provider_config import provider_status

        value = provider_status(intelligence.gemini)
        if hasattr(app.state, "kaggle"):
            status = app.state.kaggle.status()
            for provider in value["providers"]:
                if provider["id"] == "kaggle":
                    provider.update(
                        configured=status["configured"],
                        authenticated=status["authenticated"],
                        ready=status["ready"],
                        reason="real_cuda_audio_imported"
                        if status["ready"]
                        else "authorized_smoke_pending_live_evidence",
                    )
        return value

    @app.post("/api/v1/providers/gemini/verify")
    def verify_gemini():
        return intelligence.gemini.verify_model()

    @app.post("/api/v1/providers/gemini/smoke")
    def smoke_gemini():
        from .intelligence_schema import SMOKE_TEXT

        return intelligence.analyze(SMOKE_TEXT, "gemini")

    def dto(run):
        result = quality.dto(run)
        if result.get("error"):
            result["error"] = public_error(result["error"])
        return result

    @app.get("/api/v1/quality/config")
    def config():
        return dict(
            corpus=quality.corpus(),
            baseline=quality.baseline(),
            policies=[policy_config(LEGACY), policy_config(ADAPTIVE)],
            providers=intelligence.status(),
            smoke_text=SMOKE_TEXT,
            storytelling=quality.storytelling_corpus(),
        )

    @app.get("/api/v1/quality/baseline/audio")
    def baseline_audio():
        baseline = quality.baseline()
        if not baseline:
            raise KeyError("Baseline missing")
        path = w.settings.assets / "evidence/quality-sprint-01/baseline/export/narration.wav"
        if sha256(path) != baseline["audio_sha256"]:
            raise ValueError("Baseline copy checksum mismatch")
        return FileResponse(path, media_type="audio/wav", filename="baseline-7510c13d.wav")

    @app.get("/api/v1/quality/runs")
    def runs():
        return [dto(run) for run in store.list("run")[:50]]

    @app.get("/api/v1/quality/runs/{key}")
    def run(key):
        return dto(store.get("run", safe_id(key)))

    @app.post("/api/v1/quality/runs/{key}/resume", status_code=202)
    def resume_run(key, body: dict):
        key = safe_id(key)
        run = store.get("run", key)
        with exclusive_lock(w.settings.assets / "locks/quality-submit" / (key + ".lock")):
            active = next(
                (
                    t
                    for t in tasks.list()
                    if t["payload"].get("run_id") == key
                    and t["status"] in ("queued", "running", "stop_requested")
                ),
                None,
            )
            task = active or tasks.submit(
                dict(
                    action="quality_sampling"
                    if run["kind"] == "sampling"
                    else "quality_ab"
                    if run["kind"] == "assembly_ab"
                    else "quality_benchmark",
                    run_id=key,
                ),
                body["request_key"],
            )
            return dict(run_id=key, task_id=task["id"], status=task["status"])

    @app.post("/api/v1/quality/runs", status_code=202)
    def create_run(body: dict):
        kind = body.get("kind", "benchmark")
        if kind not in ("benchmark", "sampling", "storytelling", "custom_reference"):
            raise ValueError("Chọn benchmark, storytelling hoặc sampling study")
        key = body["request_key"]
        frozen = {k: v for k, v in body.items() if k != "request_key"}
        result = quality.prepare(frozen, key, kind)
        task = tasks.submit(
            dict(
                action="quality_benchmark" if kind == "benchmark" else "quality_sampling", run_id=result["id"]
            ),
            key,
        )
        return dict(run_id=result["id"], task_id=task["id"], status=task["status"])

    @app.post("/api/v1/projects/{key}/assembly-ab", status_code=202)
    def assembly_ab(key, body: dict):
        idle(key)
        run = quality.prepare({}, body["request_key"], "assembly_ab", safe_id(key))
        task = tasks.submit(dict(action="quality_ab", run_id=run["id"]), body["request_key"], key)
        return dict(run_id=run["id"], task_id=task["id"], status=task["status"])

    @app.post("/api/v1/quality/runs/{key}/review")
    def review(key, body: dict):
        return quality.review(safe_id(key), body["preferred_variant"], body.get("comment", ""))

    @app.get("/api/v1/quality/runs/{key}/manifest")
    def manifest(key):
        value = dto(store.get("run", safe_id(key)))
        return Response(
            json.dumps(value, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="quality-{key[:8]}.json"'},
        )

    @app.get("/api/v1/pronunciation/entries")
    def pronunciation_entries():
        return store.list("pronunciation")

    @app.post("/api/v1/pronunciation/entries")
    def save_entry(body: dict):
        return lab.save(body)

    @app.post("/api/v1/pronunciation/entries/{key}/approve")
    def approve(key, body: dict):
        return lab.approve(safe_id(key), body["reading"], body["version"])

    def preview_handler(task, should_stop):
        body = task["payload"]
        request = SynthesisRequest(body["spoken_context"], body["voice_id"], parameters=body["parameters"])
        job_id = body["job_id"]
        try:
            job = w.service.registry.job(job_id)
        except KeyError:
            job = None
        if job is None or job["status"] == "pending":
            result = w.service.generate(request, job_id=job_id)
        else:
            result = w.service.retry(job_id)
        return dict(
            job_id=result["job_id"],
            audio_url="/api/v1/audio/" + result["job_id"],
            spoken_context=body["spoken_context"],
            candidate=body["candidate"],
            voice_id=body["voice_id"],
        )

    tasks.handlers["pronunciation_preview"] = preview_handler

    @app.post("/api/v1/pronunciation/entries/{key}/preview", status_code=202)
    def preview(key, body: dict):
        entry = store.get("pronunciation", safe_id(key))
        candidate = body["candidate"]
        if candidate not in [c["input"] for c in entry["candidates"]]:
            raise ValueError("Chọn một ứng viên đã lưu")
        text = bounded_text(body.get("context"), 600)
        if (
            not re.search(r"(?<!\w)" + re.escape(entry["original_term"]) + r"(?!\w)", text)
            or len(text.split()) < 3
        ):
            raise ValueError("Hãy dùng một câu hoàn chỉnh có tên cần thử")
        voice_id = body.get("voice_id") or entry["compatibility"].get("voice_id")
        if not voice_id:
            raise ValueError("Chọn giọng để nghe trong câu")
        voice = w.service.registry.voice(voice_id)
        model = w.service.registry.model(voice.model_id)
        actual = dict(
            voice_id=voice.id,
            voice_version=voice.version,
            model_id=model.id,
            model_revision=model.revision,
            engine=model.engine,
        )
        if any(value and actual.get(field) != value for field, value in entry["compatibility"].items()):
            raise ValueError("Giọng không tương thích với mục từ này")
        spoken = substitute(text, {entry["original_term"]: candidate})
        parameters = default_parameters(model)
        SynthesisRequest(spoken, voice_id, parameters=parameters).validate(model, voice)
        request_key = body["request_key"]
        task = tasks.submit(
            dict(
                action="pronunciation_preview",
                entry_id=entry["id"],
                candidate=candidate,
                spoken_context=spoken,
                voice_id=voice_id,
                parameters=parameters,
                job_id=text_hash("pronunciation-preview:" + request_key)[:32],
            ),
            request_key,
        )
        return dict(task_id=task["id"], status=task["status"])

    @app.post("/api/v1/pronunciation/reapply-preview")
    def reapply_preview(body: dict):
        return lab.preview_reapply(safe_id(body["project_id"]))

    @app.post("/api/v1/pronunciation/reapply")
    def reapply(body: dict):
        key = safe_id(body["project_id"])
        idle(key)
        return lab.reapply(key, body["token"])

    @app.post("/api/v1/intelligence/analyze")
    def analyze(body: dict):
        from .pronunciation import extended_rules

        project = w.get(safe_id(body["project_id"])) if body.get("project_id") else None
        voice_id = body.get("voice_id") or (project["configuration"]["voice"]["id"] if project else "")
        context = {}
        if voice_id:
            voice = w.service.registry.voice(voice_id)
            model = w.service.registry.model(voice.model_id)
            context = dict(
                voice_id=voice.id,
                voice_version=voice.version,
                engine=model.engine,
                model_id=model.id,
                model_revision=model.revision,
            )
        channel = project["channel"] if project else body.get("series", "")
        rules = w.entries() + extended_rules(w, voice_id)
        known = [
            e["source"]
            for e in rules
            if e["enabled"]
            and (
                e["scope"] == "global"
                or e["scope"] == "channel"
                and e["scope_id"] == channel
                or e["scope"] == "project"
                and project
                and e["scope_id"] == project["id"]
            )
        ]
        return intelligence.analyze(
            body["text"], body.get("mode", "local"), body.get("response"), known, context
        )

    @app.post("/api/v1/intelligence/apply")
    def apply_suggestions(body: dict):
        return intelligence.apply(body["text"], body["cache_key"], body["approved_indices"])

    @app.post("/api/v1/quality/direction")
    def create_direction(body: dict):
        binding = director.binding(
            body.get("text"),
            body.get("voice_id"),
            safe_id(body["project_id"]) if body.get("project_id") else None,
        )
        return director.create(binding, body.get("mode", "local"), body.get("response"))

    @app.get("/api/v1/quality/direction/{key}")
    def get_direction(key):
        return director.get(safe_id(key))

    @app.put("/api/v1/quality/direction/{key}")
    def edit_direction(key, body: dict):
        return director.edit(safe_id(key), body["revision"], body["directions"])

    @app.post("/api/v1/quality/direction/{key}/apply")
    def apply_direction(key, body: dict):
        pid = safe_id(body["project_id"])
        idle(pid)
        return director.apply_to_project(safe_id(key), pid)

    @app.post("/api/v1/quality/direction/{key}/feedback")
    def direction_feedback(key, body: dict):
        return director.feedback(safe_id(key), body)

    @app.get("/api/v1/quality/direction/{key}/feedback")
    def get_feedback(key):
        director.get(safe_id(key))
        return [row for row in store.list("direction_feedback") if row["plan_id"] == key]
