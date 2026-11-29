"""Dedicated mock-only browser test server; never uses live assets or voice approvals."""

import os
from dataclasses import replace
from pathlib import Path

from voice_studio.config import Settings
from voice_studio.engine_catalog import EngineCatalog
from voice_studio.library import VoiceLibrary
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

    uvicorn.run(
        create_app(service, legacy=False),
        host="127.0.0.1",
        port=int(os.getenv("AVS_TEST_PORT", "7870")),
    )
