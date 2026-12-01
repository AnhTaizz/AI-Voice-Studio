"""Dedicated mock-only browser test server; never uses live assets or voice approvals."""

import os
from dataclasses import replace
from pathlib import Path

from voice_studio.config import Settings
from voice_studio.engine_catalog import EngineCatalog
from voice_studio.library import VoiceLibrary
from voice_studio.model_manager import read_lock, register_model
from voice_studio.production import ProductionService
from voice_studio.web_api import create_app

repo = Path(__file__).resolve().parents[2]

settings = Settings(
    Path(os.environ["AVS_TEST_ASSETS"])
    if os.getenv("AVS_TEST_ASSETS")
    else repo.parent / ".local/voice-studio/browser-fixture-assets",
    storage_budget=512 * 1024**2,
    min_free=0,
)
service = ProductionService(settings)
if os.getenv("AVS_TEST_COMPUTE") == "1":
    register_model(service.registry, read_lock("vieneu-turbo-fp32"))
model = replace(service.registry.model("mock-v1"), id="mock-browser")
service.registry.add_model(model)
for key, name in [("a", "Giọng kiểm thử A"), ("b", "Giọng kiểm thử B")]:
    voice = replace(
        service.registry.voice("mock-tone"),
        id="browser-" + key,
        name=name,
        model_id=model.id,
    )
    service.registry.add_voice(voice)
    VoiceLibrary(service).preview(voice.id)
original = EngineCatalog.status


def health(self, model):
    if model.engine == "mock":
        return {
            "status": "READY",
            "engine_status": "READY",
            "evidence": "fixture test tone, not real voice",
        }
    return original(self, model)


EngineCatalog.status = health
if __name__ == "__main__":
    import uvicorn

    app = create_app(
        service,
        legacy=False,
        frontend=Path(os.environ["AVS_TEST_FRONTEND"]) if os.getenv("AVS_TEST_FRONTEND") else None,
    )
    if os.getenv("AVS_TEST_REPAIR") == "1":
        from voice_studio.resources import sha256
        from voice_studio.text_intelligence import text_hash

        w = app.state.workspace
        p = w.create("Browser repair fixture", "A synthetic sentence for repair. " * 5, "browser-a", limit=60)
        list(w.run(p["id"]))
        p = w.get(p["id"])
        source = p["segments"][0]
        path = service._output(source["current"]["job_id"]) / "narration.wav"
        q = app.state.quality
        run = q.prepare({}, "browser-repair-fixture", "assembly_ab", p["id"])
        run.update(
            status="succeeded",
            repair_study=True,
            repair_fixture=True,
            repair_segment_id=source["id"],
            source_spoken_sha256=text_hash(source["spoken"]),
            source_original_sha256=text_hash(source["original"]),
        )
        run["variants"] = [
            dict(
                label="A",
                description="Synthetic baseline fixture",
                status="succeeded",
                project_id=None,
                export=None,
                repair_audio=dict(
                    artifact=path.relative_to(settings.assets).as_posix(),
                    sha256=sha256(path),
                    duration=source["current"]["duration"],
                    timeline=[dict(segment_id=source["id"], start=0, end=source["current"]["duration"])],
                ),
            )
        ]
        q.save(run)

    if os.getenv("AVS_TEST_COMPUTE") == "1":

        @app.get("/api/v1/test/compute/{key}.zip")
        def fake_bundle(key):
            import hashlib
            import io
            import json
            import math
            import wave
            import zipfile
            from array import array

            from fastapi.responses import Response

            from voice_studio.remote_contract import BACKEND
            from voice_studio.remote_service import gpu_profile

            t = app.state.remote.get(key)
            data = io.BytesIO()
            with wave.open(data, "wb") as w:
                w.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                w.writeframes(array("h", (int(4000 * math.sin(i * 0.1)) for i in range(4800))).tobytes())
            audio = data.getvalue()
            result = dict(
                version=1,
                transfer_id=key,
                request_sha256=t["request_sha256"],
                execution=t["request"]["execution"],
                runtime=dict(
                    backend=BACKEND,
                    versions=gpu_profile()["runtime_versions"],
                    cuda_device="MOCK test fixture only",
                    cuda_version="12.8",
                ),
                items=[
                    dict(
                        job_id=i["job_id"],
                        input_sha256=i["input_sha256"],
                        audio_sha256=hashlib.sha256(audio).hexdigest(),
                        metrics=dict(
                            inference_seconds=0.1,
                            audio_seconds=0.1,
                            peak_vram_bytes=1024,
                            wall_seconds=0.2,
                            gpu_used=True,
                        ),
                    )
                    for i in t["request"]["items"]
                ],
                benchmark=dict(note="MOCK, not real GPU evidence"),
            )
            zipped = io.BytesIO()
            with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("result.json", json.dumps(result))
                for i in result["items"]:
                    z.writestr("audio/" + i["job_id"] + ".wav", audio)
            return Response(zipped.getvalue(), media_type="application/zip")

        # Test-only API must precede the production SPA catch-all.
        app.router.routes.insert(0, app.router.routes.pop())

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(os.getenv("AVS_TEST_PORT", "7870")),
    )
