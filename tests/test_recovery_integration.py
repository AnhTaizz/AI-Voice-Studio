import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import psutil
import pytest

from voice_studio.config import Settings
from voice_studio.production import ProductionService
from voice_studio.resources import process_alive


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("AVS_RUN_INTEGRATION") != "1", reason="Requires installed pinned Nano")
@pytest.mark.parametrize("kill_target", ["worker", "application"])
def test_real_worker_or_application_death_and_retry(kill_target):
    settings = Settings.from_env()
    ProductionService(settings)
    key = uuid.uuid4().hex
    helper = Path(__file__).with_name("helpers") / "crash_job.py"
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src"), "PYTHONUTF8": "1"}
    process = subprocess.Popen(
        [sys.executable, str(helper), "real", key],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    owner_file = settings.assets / "outputs" / key / "attempts/0001/worker.owner.json"
    ready_file = owner_file.with_name("worker.ready.json")
    identity = None
    try:
        # Live assets can contain hundreds of validated jobs: startup reconciles their
        # artifacts before launching a worker. Keep that real work in the test, but
        # allow the same 180-second observation window as the isolated worker driver.
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if owner_file.exists() and ready_file.exists():
                try:
                    identity = json.loads(owner_file.read_text(encoding="utf-8"))["launcher"]
                    break
                except ValueError:
                    pass
            if process.poll() is not None:
                pytest.fail("Fixture exited before worker could be observed")
            time.sleep(0.05)
        assert identity is not None, "Worker did not become ready after startup reconciliation"
        if kill_target == "worker":
            # Kill actual interpreter, not merely the Windows launcher.
            worker = psutil.Process(identity["pid"])
            children = worker.children(recursive=True)
            for child in children:
                child.kill()
            worker.kill()
        else:
            parent = json.loads((settings.assets / "state" / (key + ".parent.json")).read_text())
            assert process_alive(parent)
            psutil.Process(parent["pid"]).kill()
        process.wait(timeout=15)
        deadline = time.monotonic() + 10
        while process_alive(identity) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not process_alive(identity), "orphan worker launcher survived parent death"
        reopened = ProductionService(settings)
        assert reopened.registry.job(key)["status"] in ("failed", "interrupted")
        result = reopened.retry(key, use_cache=False)
        assert result["job_id"] == key
        assert result["quality"]["duration_seconds"] > 1
        assert reopened.registry.job(key)["attempts"] == 2
        assert reopened.registry.job(key)["status"] == "succeeded"
        assert reopened.retry(key)["audio"] == result["audio"]
        assert reopened.registry.job(key)["attempts"] == 2
    finally:
        # This fixture owns these PIDs. Never terminate processes found by name.
        parent_file = settings.assets / "state" / (key + ".parent.json")
        if parent_file.exists():
            from voice_studio.resources import stop_process_tree

            parent_identity = json.loads(parent_file.read_text())
            stop_process_tree(parent_identity)
        if process.poll() is None:
            process.kill()
        process.wait(timeout=15)
        if identity and process_alive(identity):
            from voice_studio.resources import stop_process_tree

            stop_process_tree(identity)
