"""Intentional crash fixture. Only touches its configured isolated test assets."""

import os
import sys

from voice_studio.artifacts import write_json
from voice_studio.config import Settings
from voice_studio.contracts import SynthesisRequest
from voice_studio.engines.mock import MockEngine
from voice_studio.production import ProductionService
from voice_studio.resources import process_identity

mode, job_id = sys.argv[1:3]
settings = Settings.from_env()


class CrashEngine(MockEngine):
    def synthesize(self, request, model, voice, target):
        target.write_bytes(b"incomplete wave data")
        os._exit(89)


service = (
    ProductionService(settings)
    if mode == "real"
    else ProductionService(settings, engines={"mock": CrashEngine() if mode == "during" else MockEngine()})
)
if mode == "receipt":
    service._finalize = lambda *a, **k: os._exit(87)
elif mode == "completed":
    service.registry.finish_job = lambda *a, **k: os._exit(86)
elif mode == "real":
    write_json(settings.assets / "state" / (job_id + ".parent.json"), process_identity())
    service.generate(
        SynthesisRequest(
            "Xin chào các bạn. Đây là bài kiểm tra phục hồi khi ứng dụng dừng đột ngột. " * 4,
            "nano-minh-quan",
        ),
        job_id=job_id,
        use_cache=False,
    )
    raise SystemExit(0)
service.generate(SynthesisRequest("Xin chào", "mock-tone"), job_id=job_id, use_cache=False)
