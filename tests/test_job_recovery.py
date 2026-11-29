import os
import sqlite3
import subprocess
import sys
import threading
import uuid
from pathlib import Path

import pytest

from voice_studio.contracts import SynthesisRequest
from voice_studio.engines.mock import MockEngine
from voice_studio.production import ProductionService
from voice_studio.registry import Registry
from voice_studio.resources import sha256


def test_schema_v1_migrates_without_losing_history(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as db:
        db.executescript(
            "CREATE TABLE jobs(id TEXT PRIMARY KEY,status TEXT,request TEXT,result TEXT,error TEXT,created_at TEXT); PRAGMA user_version=1;"
        )
        db.execute("INSERT INTO jobs VALUES('legacy','succeeded','{}','{}',NULL,'before')")
    registry = Registry(path)
    assert registry.job("legacy")["status"] == "succeeded"
    assert registry.job("legacy")["attempts"] == 1
    with registry.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3


@pytest.mark.parametrize("mode", ["during", "receipt", "completed"])
def test_actual_app_crash_recovery_preserves_valid_work(settings, mode):
    job_id = uuid.uuid4().hex
    env = {
        **os.environ,
        "AVS_ASSETS_DIR": str(settings.assets),
        "AVS_MIN_FREE_GIB": "0",
        "PYTHONPATH": str(Path(__file__).parents[1] / "src"),
        "PYTHONUTF8": "1",
    }
    helper = Path(__file__).with_name("helpers") / "crash_job.py"
    process = subprocess.run(
        [sys.executable, str(helper), mode, job_id], env=env, capture_output=True, text=True, timeout=30
    )
    assert process.returncode in (86, 87, 89), process.stderr
    service = ProductionService(settings)
    job = service.registry.job(job_id)
    output = settings.assets / "outputs" / job_id
    if mode == "during":
        assert job["status"] == "interrupted"
        assert not (output / "narration.wav").exists()
        result = service.retry(job_id, use_cache=False)
        assert result["job_id"] == job_id
        assert service.registry.job(job_id)["attempts"] == 2
    else:
        assert job["status"] == "succeeded"
        assert job["attempts"] == 1
        before = sha256(output / "narration.wav")
        service.retry(job_id)
        assert sha256(output / "narration.wav") == before
        assert service.registry.job(job_id)["attempts"] == 1


def test_live_claim_is_not_stolen_and_idempotency_prevents_duplicate_output(settings):
    ready, finish = threading.Event(), threading.Event()

    class Blocking(MockEngine):
        def synthesize(self, *args):
            ready.set()
            assert finish.wait(20)
            return super().synthesize(*args)

    service = ProductionService(settings, engines={"mock": Blocking()})
    job_id = uuid.uuid4().hex
    request = SynthesisRequest("Xin chào", "mock-tone")
    results = []
    thread = threading.Thread(target=lambda: results.append(service.generate(request, job_id=job_id)))
    thread.start()
    try:
        assert ready.wait(10)
        second = ProductionService(settings)
        assert second.registry.job(job_id)["status"] == "running"
        with pytest.raises(RuntimeError, match="active"):
            second.retry(job_id)
    finally:
        finish.set()
        thread.join(20)
    assert len(results) == 1
    before = Path(results[0]["audio"]).stat().st_mtime_ns
    assert service.generate(request, job_id=job_id)["audio"] == results[0]["audio"]
    assert service.retry(job_id)["audio"] == results[0]["audio"]
    assert service.registry.job(job_id)["attempts"] == 1
    assert Path(results[0]["audio"]).stat().st_mtime_ns == before
    with pytest.raises(ValueError, match="different"):
        service.generate(SynthesisRequest("Khác", "mock-tone"), job_id=job_id)


def test_retry_bound_and_durable_failure(settings):
    class Broken(MockEngine):
        calls = 0

        def synthesize(self, *args):
            self.calls += 1
            raise RuntimeError("worker died")

    engine = Broken()
    service = ProductionService(settings, engines={"mock": engine})
    job_id = uuid.uuid4().hex
    with pytest.raises(RuntimeError, match="worker died"):
        service.generate(SynthesisRequest("Xin chào", "mock-tone"), job_id=job_id)
    for _ in range(2):
        with pytest.raises(RuntimeError, match="worker died"):
            service.retry(job_id, use_cache=False)
    with pytest.raises(RuntimeError, match="limit"):
        service.retry(job_id)
    assert engine.calls == 3
    assert service.registry.job(job_id)["attempts"] == 3
    assert service.registry.job(job_id)["status"] == "failed"


def test_corrupted_completed_audio_is_restored_without_inference(service, settings):
    result = service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    path = Path(result["audio"])
    original = path.read_bytes()
    path.write_bytes(b"damaged output")
    reopened = ProductionService(settings, engines={"mock": object()})
    assert reopened.registry.job(result["job_id"])["status"] == "succeeded"
    assert path.read_bytes() == original
    assert next(path.parent.glob("quarantine/*.wav")).read_bytes() == b"damaged output"
    assert reopened.registry.job(result["job_id"])["attempts"] == 1


def test_completed_state_cannot_survive_missing_all_audio(service, settings):
    result = service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    path = Path(result["audio"])
    path.unlink()
    for artifact in path.parent.glob("attempts/*/narration.pending.wav"):
        artifact.unlink()
    reopened = ProductionService(settings)
    assert reopened.registry.job(result["job_id"])["status"] == "interrupted"


def test_completed_artifact_remains_valid_when_runtime_is_unavailable(service, settings):
    result = service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    reopened = ProductionService(settings, engines={})
    assert reopened.registry.job(result["job_id"])["status"] == "succeeded"


def test_pending_or_dead_claim_is_detected_on_startup(service, settings):
    for claimed in (False, True):
        key = uuid.uuid4().hex
        service.registry.create_job(key, SynthesisRequest("Xin chào", "mock-tone"))
        if claimed:
            service.registry.claim_job(key, {"pid": 99999999, "created": 0}, "old")
        reopened = ProductionService(settings)
        assert reopened.registry.job(key)["status"] == "interrupted"


def test_truncated_wav_is_not_completed(settings):
    class Truncated(MockEngine):
        def synthesize(self, *args):
            result = super().synthesize(*args)
            path = args[-1]
            path.write_bytes(path.read_bytes()[:-20])
            return result

    service = ProductionService(settings, engines={"mock": Truncated()})
    with pytest.raises(ValueError, match="Truncated"):
        service.generate(SynthesisRequest("Xin chào", "mock-tone"))
    assert service.registry.jobs()[0]["status"] == "failed"
    assert not list(settings.assets.glob("outputs/*/narration.wav"))
