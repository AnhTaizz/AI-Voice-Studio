import os
from pathlib import Path

import pytest

from voice_studio.config import Settings
from voice_studio.contracts import SynthesisRequest
from voice_studio.production import ProductionService


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("AVS_RUN_INTEGRATION") != "1", reason="Set AVS_RUN_INTEGRATION=1 for real ONNX")
def test_vietnamese_speech_from_pinned_nano():
    service = ProductionService(Settings.from_env())
    text = (Path(__file__).parents[1] / "examples/vietnamese.txt").read_text(encoding="utf-8").strip()
    result = service.generate(SynthesisRequest(text, "nano-minh-quan"), use_cache=False)
    assert Path(result["audio"]).is_file()
    assert result["quality"]["duration_seconds"] > 1
    assert result["quality"]["sample_rate"] == 24000
    assert result["quality"]["rms"] > 0.001
    assert result["metrics"]["inference_seconds"] > 0
    assert result["metrics"]["peak_worker_rss_bytes"] > 64 * 1024**2
    assert result["metrics"]["worker_os_peak_rss_bytes"] > 64 * 1024**2
    assert result["metrics"]["gpu_used"] is False
    assert result["quality"]["content_verified"] is False


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("AVS_RUN_INTEGRATION") != "1", reason="Set AVS_RUN_INTEGRATION=1 for real ONNX")
@pytest.mark.parametrize(
    "model_id,voice_id,rate",
    [("vieneu-turbo-fp32", "turbo-truc-ly", 48000), ("piper-vais1000-medium", "piper-vais1000-0", 22050)],
)
def test_real_additional_engine_smoke_with_guards(model_id, voice_id, rate):
    import psutil

    from voice_studio.engine_catalog import EngineCatalog
    from voice_studio.model_manager import model_status, read_lock, register_model

    service = ProductionService(Settings.from_env())
    manifest = read_lock(model_id)
    register_model(service.registry, manifest)
    if model_status(service.settings, manifest)["status"] != "READY":
        pytest.skip("Pinned optional model not installed; no downloads in tests")
    required = service.registry.model(model_id).capabilities.min_ram_mib * 1024**2
    available = psutil.virtual_memory().available
    if available < required:
        pytest.skip(
            f"Resource guard: {available} available bytes, {required} required; engine not validated by this test"
        )
    result = service.generate(
        SynthesisRequest("Xin chào, đây là kiểm thử giọng đọc tiếng Việt.", voice_id), use_cache=False
    )
    assert result["quality"]["sample_rate"] == rate and result["quality"]["duration_seconds"] > 1
    assert result["metrics"]["engine"] == manifest["engine"] and result["metrics"]["inference_seconds"] > 0
    assert result["metrics"]["model_vram_mib"] == 0
    assert EngineCatalog(service).status(service.registry.model(model_id))["engine_status"] == "READY"
