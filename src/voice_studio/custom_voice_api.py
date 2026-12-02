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
    from .stt import SpeechToText
    from .stt import status as stt_status

    speech = SpeechToText(corpus)
    app.state.stt = speech
    app.state.voice_corpus = corpus

    def details(key):
        value = corpus.get(key)
        value["statistics"] = corpus.statistics(value)
        value["dataset_exports"] = {}
        for version in value.get("datasets", []):
            path = corpus.folder(key) / "datasets" / version[:24] / "portable/receipt.json"
            if path.is_file():
                value["dataset_exports"][version] = json.loads(path.read_text(encoding="utf-8"))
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
            max_bulk_files=20,
            stt=stt_status(service.settings),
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
    def freeze(key, body: dict = {}):
        if type(body.get("reviewed_only", False)) is not bool:
            raise ValueError("reviewed_only must be a boolean")
        return corpus.freeze(
            key, reviewed_only=body.get("reviewed_only", False), clip_ids=body.get("clip_ids")
        )

    @app.get("/api/v1/custom-voices/{key}/datasets/{version}")
    def dataset(key, version):
        return FileResponse(
            corpus.dataset_path(key, version),
            media_type="application/json",
            filename="corpus-" + version[:12] + ".json",
        )

    @app.post("/api/v1/custom-voices/{key}/audio/{aid}/segments/propose")
    def propose(key, aid, body: dict):
        return corpus.propose_segments(key, aid, body)

    @app.post("/api/v1/custom-voices/{key}/segments", status_code=201)
    def create_segments(key, body: dict):
        return corpus.create_segments(key, body)

    @app.post("/api/v1/custom-voices/{key}/clips/{cid}/recut", status_code=201)
    def recut(key, cid, body: dict):
        return corpus.recut(key, cid, body)

    @app.post("/api/v1/custom-voices/{key}/datasets/{version}/export", status_code=201)
    def export(key, version):
        from .corpus_manager import export_dataset

        result = export_dataset(corpus, key, version)
        base = f"/api/v1/custom-voices/{key}/datasets/{version}/export"
        return dict(**result, manifest_url=base + "/manifest", package_url=base + "/zip")

    @app.get("/api/v1/custom-voices/{key}/datasets/{version}/export/{kind}")
    def export_file(key, version, kind):
        from .corpus_manager import verify_export

        if kind not in ("manifest", "zip"):
            raise ValueError("Unknown dataset export artifact")
        verify_export(corpus, key, version)
        folder = corpus.dataset_path(key, version).parent / "portable"
        path = folder / ("manifest.json" if kind == "manifest" else "dataset.zip")
        return FileResponse(
            path,
            media_type="application/json" if kind == "manifest" else "application/zip",
            filename="corpus-" + version[:12] + path.suffix,
        )

    @app.get("/api/v1/custom-voices/guide/recording")
    def recording_guide():
        return FileResponse(
            Path(__file__).parents[2] / "docs/CUSTOM_VOICE_RECORDING_GUIDE.vi.md",
            media_type="text/markdown; charset=utf-8",
            filename="recording-guide.vi.md",
        )

    def transcribe(task, should_stop):
        def progress(**values):
            current = tasks.get(task["id"])
            current.update(values)
            tasks.save(current)

        return speech.execute(task["payload"], should_stop, progress)

    tasks.handlers["corpus_stt"] = transcribe

    @app.post("/api/v1/custom-voices/{key}/stt", status_code=202)
    def transcribe_request(key, body: dict):
        profile = corpus.get(key)
        corpus.require_rights(profile)
        return tasks.submit(
            dict(
                action="corpus_stt",
                voice_id=key,
                clip_ids=body["clip_ids"],
                language=body.get("language", "vi"),
            ),
            body["request_key"],
        )

    @app.post("/api/v1/custom-voices/{key}/clips/{cid}/stt/apply")
    def apply_stt(key, cid, body: dict):
        return speech.apply(key, cid, body["version"])

    @app.get("/api/v1/custom-voices/{key}/datasets/{version}/training-readiness")
    def training_readiness(key, version):
        from .training_readiness import inspect

        return inspect(corpus, key, version)
