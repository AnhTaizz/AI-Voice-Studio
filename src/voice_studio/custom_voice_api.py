"""Phase 4A routes reuse the local app, registry, durable tasks and Quality Lab."""

import json
import uuid
from pathlib import Path

from fastapi import Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from .custom_voice_backend import status
from .custom_voices import FORMATS, MAX_UPLOAD, VoiceCorpus, identity
from .model_manager import read_lock
from .resources import preflight, sha256


def register_custom_voice_routes(app, service, tasks, cache):
    corpus = VoiceCorpus(service)
    app.state.voice_corpus = corpus

    def details(key):
        value = corpus.get(key)
        value["statistics"] = corpus.statistics(value)
        value["previews"] = []
        for path in sorted((corpus.folder(key) / "evaluations").glob("*.json")):
            row = json.loads(path.read_text(encoding="utf-8"))
            row["audio_url"] = f"/api/v1/custom-voices/{key}/previews/{row['job_id']}/audio"
            value["previews"].append(row)
        value["previews"].sort(key=lambda p: (p["created"], p["job_id"]))
        return value

    @app.get("/api/v1/custom-voices/config")
    def configuration():
        import shutil

        cases = json.loads(
            (Path(__file__).parents[2] / "examples/custom-voice-listening.vi.json").read_text(
                encoding="utf-8"
            )
        )
        return dict(
            formats=list(FORMATS) if shutil.which("ffmpeg") and shutil.which("ffprobe") else [],
            max_upload_bytes=MAX_UPLOAD,
            max_audio_seconds=600,
            reference_seconds=[3, 8],
            enrollment=status(service.settings),
            cases=cases["cases"],
            automatic_download=False,
            training_available=False,
            commercial_rights="PENDING",
            synthesis_languages=read_lock("vieneu-turbo-fp32")["capabilities"]["languages"],
        )

    @app.get("/api/v1/custom-voices")
    def profiles():
        return corpus.profiles()

    @app.post("/api/v1/custom-voices", status_code=201)
    def create(body: dict):
        return corpus.create(body)

    @app.get("/api/v1/custom-voices/{key}")
    def get(key):
        return details(key)

    @app.patch("/api/v1/custom-voices/{key}")
    def metadata(key, body: dict):
        result = corpus.metadata(key, body)
        cache["at"] = 0
        return result

    @app.post("/api/v1/custom-voices/{key}/audio", status_code=201)
    async def upload(key: str, filename: str, request: Request):
        from .custom_voices import media_tool

        profile = corpus.get(key)
        corpus.require_rights(profile)
        if Path(filename).suffix.lower() not in FORMATS:
            raise ValueError("Unsupported audio format")
        media_tool("ffmpeg")
        media_tool("ffprobe")
        preflight(service.settings, MAX_UPLOAD + 600 * 48000 * 2 + 4 * 1024**2)
        temporary = corpus.folder(key) / "raw_audio" / (uuid.uuid4().hex + ".upload")
        total = 0
        try:
            with temporary.open("xb") as dst:
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > MAX_UPLOAD:
                        raise ValueError("Audio upload exceeds 64 MiB")
                    dst.write(chunk)
            return await run_in_threadpool(corpus.import_audio, key, filename, temporary)
        finally:
            temporary.unlink(missing_ok=True)

    @app.get("/api/v1/custom-voices/{key}/audio/{aid}")
    def audio(key, aid, raw: bool = False):
        profile = corpus.get(key)
        row = next((v for v in profile["audio"] if v["id"] == aid), None)
        if not row:
            raise KeyError("Audio missing")
        return FileResponse(
            corpus.audio_path(profile, row, raw), filename=row["original_filename"] if raw else aid + ".wav"
        )

    @app.post("/api/v1/custom-voices/{key}/clips", status_code=201)
    def clip(key, body: dict):
        return corpus.clip(key, body)

    @app.patch("/api/v1/custom-voices/{key}/clips/{cid}")
    def update_clip(key, cid, body: dict):
        return corpus.update_clip(key, cid, body)

    @app.get("/api/v1/custom-voices/{key}/clips/{cid}/audio")
    def clip_audio(key, cid):
        profile = corpus.get(key)
        row = next((c for c in profile["clips"] if c["id"] == cid), None)
        if row is None:
            raise KeyError("Corpus clip missing")
        path = (service.settings.assets / row["path"]).resolve()
        if not path.is_relative_to(corpus.folder(key).resolve()) or sha256(path) != row["audio_sha256"]:
            raise ValueError("Corpus clip checksum/identity changed")
        return FileResponse(path, media_type="audio/wav")

    @app.post("/api/v1/custom-voices/{key}/references", status_code=201)
    def reference(key, body: dict):
        return corpus.clip(key, body, reference=True)

    @app.get("/api/v1/custom-voices/{key}/references/{ref}/audio")
    def reference_audio(key, ref):
        return FileResponse(corpus.reference(key, ref)[2], media_type="audio/wav")

    def enroll(task, should_stop):
        body = task["payload"]
        return corpus.enroll(body["voice_id"], body["reference_version"])

    def preview(task, should_stop):
        body = task["payload"]
        result = (
            corpus.preview_many(body["voice_id"], body["reference_version"], body["texts"])
            if "texts" in body
            else corpus.preview(body["voice_id"], body["reference_version"], body["text"])
        )
        cache["at"] = 0
        return result

    tasks.handlers.update(custom_enroll=enroll, custom_preview=preview)

    @app.post("/api/v1/custom-voices/{key}/references/{ref}/preview", status_code=202)
    def preview_request(key, ref, body: dict):
        corpus.reference(key, ref)
        return tasks.submit(
            dict(
                action="custom_preview",
                voice_id=key,
                reference_version=ref,
                **({"texts": body["texts"]} if "texts" in body else {"text": body["text"]}),
            ),
            body["request_key"],
        )

    @app.post("/api/v1/custom-voices/{key}/references/{ref}/enroll", status_code=202)
    def enroll_request(key, ref, body: dict):
        corpus.reference(key, ref)
        return tasks.submit(
            dict(action="custom_enroll", voice_id=key, reference_version=ref), body["request_key"]
        )

    @app.post("/api/v1/custom-voices/{key}/references/{ref}/default")
    def choose_default(key, ref, body: dict):
        result = corpus.set_default(key, ref, body["revision"])
        cache["at"] = 0
        return result

    @app.post("/api/v1/custom-voices/{key}/references/{ref}/approve")
    def approve(key, ref, body: dict):
        result = corpus.approve(key, ref, body)
        cache["at"] = 0
        return result

    @app.get("/api/v1/custom-voices/{key}/previews/{job_id}/audio")
    def preview_audio(key, job_id):
        job_id = identity(job_id)
        profile = corpus.get(key)
        receipt = json.loads(
            (corpus.folder(key) / "evaluations" / (job_id + ".json")).read_text(encoding="utf-8")
        )
        job = service.registry.job(job_id)
        result = service._existing_result(job)
        if (
            not result
            or not job["request"]["voice_id"].startswith(profile["id"] + "-")
            or sha256(Path(result["audio"])) != receipt["audio_sha256"]
        ):
            raise ValueError("Preview identity/checksum changed")
        return FileResponse(result["audio"], media_type="audio/wav")

    @app.post("/api/v1/custom-voices/{key}/datasets", status_code=201)
    def freeze(key):
        return corpus.freeze(key)

    @app.get("/api/v1/custom-voices/{key}/datasets/{version}")
    def dataset(key, version):
        return FileResponse(
            corpus.dataset_path(key, version),
            media_type="application/json",
            filename="corpus-" + version[:12] + ".json",
        )
