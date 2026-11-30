import hashlib
import io
import json

import pytest

from voice_studio.contracts import SynthesisRequest
from voice_studio.kaggle_client import download_verified
from voice_studio.kaggle_service import SMOKE_TEXT, SMOKE_TRANSFER, KaggleStudio
from voice_studio.model_manager import read_lock, register_model
from voice_studio.remote_service import RemoteExecution
from voice_studio.workspace import Workspace


def setup(service, monkeypatch):
    monkeypatch.setenv("KAGGLE_API_TOKEN", "fixture-private-api-token-not-uploaded")
    monkeypatch.setenv("KAGGLE_USERNAME", "fixture-user")
    register_model(service.registry, read_lock("vieneu-turbo-fp32"))
    w = Workspace(service)
    p = w.create("Synthetic fixture only", SMOKE_TEXT + "\n" + SMOKE_TEXT, "turbo-ngoc-huyen", limit=40)
    remote = RemoteExecution(w)
    assert remote.prepare(p["id"], "phase3b-reviewed-synthetic-smoke-v1")["id"] == SMOKE_TRANSFER
    calls = []

    def transport(operation, payload):
        calls.append((operation, payload))
        if operation == "auth":
            return dict(
                username="fixture-user",
                authenticated=True,
                checked=1,
                quota=dict(
                    used_seconds=0,
                    reserved_seconds=0,
                    minimum_seconds=108000,
                    total_seconds=108000,
                    pay_to_scale_enabled=False,
                ),
            )
        if operation == "submit":
            return dict(slug=payload["slug"], version=1, kernel_id=42)
        raise AssertionError("Unexpected network operation in isolated fixture")

    return KaggleStudio(remote, transport), calls


def test_startup_presence_is_not_authentication_or_dispatch(service, monkeypatch):
    studio, calls = setup(service, monkeypatch)
    assert studio.status()["configured"]
    assert studio.status()["authenticated"] is None and not studio.status()["ready"]
    assert not calls
    with pytest.raises(ValueError, match="authorization"):
        studio.submit()
    assert not calls


def test_import_recovery_scope_preserves_unrelated_queued_jobs(service):
    for key in ("a" * 32, "b" * 32):
        service.registry.create_job(key, SynthesisRequest("Isolated mock fixture.", "mock-tone"))
    service.recover_jobs(job_ids=["a" * 32])
    assert service.registry.job("a" * 32)["status"] == "interrupted"
    assert service.registry.job("b" * 32)["status"] == "pending"
    service.recover_jobs()
    assert service.registry.job("b" * 32)["status"] == "interrupted"


def test_failed_reverification_does_not_retain_authenticated_status(service, monkeypatch):
    studio, _ = setup(service, monkeypatch)
    assert studio.verify()["authenticated"] is True

    def expired(*args):
        raise ValueError("fixture expired token")

    studio.transport = expired
    with pytest.raises(ValueError, match="expired"):
        studio.verify()
    assert studio.status()["authenticated"] is False and not studio.status()["ready"]


def test_one_session_reservation_deduplicates_and_excludes_credentials(service, monkeypatch):
    studio, calls = setup(service, monkeypatch)
    studio.authorize_owner_smoke()
    first = studio.submit()
    assert studio.submit() == first
    assert sum(op == "submit" for op, _ in calls) == 1
    assert studio.status()["remaining_sessions"] == 0
    assert not studio.status()["ready"]
    notebook = json.loads((studio.folder / "smoke.ipynb").read_text(encoding="utf-8"))
    source = notebook["cells"][1]["source"]
    assert "fixture-private-api-token-not-uploaded" not in source
    assert SMOKE_TEXT in source
    assert hashlib.sha256(source.strip().encode()).hexdigest() == first["code_sha256"]
    # A new backend process can recover the same reserved session without another submit.
    restarted = KaggleStudio(studio.remote, lambda *args: pytest.fail("Unexpected duplicate dispatch"))
    assert restarted.submit()["version"] == 1


def test_ambiguous_submit_is_never_automatically_repeated(service, monkeypatch):
    studio, calls = setup(service, monkeypatch)
    studio.authorize_owner_smoke()
    original = studio.transport

    def ambiguous(op, payload):
        if op == "submit":
            calls.append((op, payload))
            raise TimeoutError("fixture lost acknowledgment")
        return original(op, payload)

    studio.transport = ambiguous
    with pytest.raises(TimeoutError):
        studio.submit()
    assert studio.submit()["status"] == "submission_unknown"
    assert sum(op == "submit" for op, _ in calls) == 1


def test_pay_to_scale_blocks_submit_without_changing_account(service, monkeypatch):
    studio, calls = setup(service, monkeypatch)
    studio.authorize_owner_smoke()
    original = studio.transport

    def paid(op, payload):
        value = original(op, payload)
        value["quota"]["pay_to_scale_enabled"] = True
        return value

    studio.transport = paid
    with pytest.raises(ValueError, match="pay-to-scale"):
        studio.submit()
    assert not any(op == "submit" for op, _ in calls)


def test_mock_completed_session_imports_once_and_quality_stays_unapproved(service, monkeypatch, tmp_path):
    from test_remote_execution import bundle

    studio, calls = setup(service, monkeypatch)
    studio.authorize_owner_smoke()
    studio.submit()
    original = studio.transport

    def completed(op, payload):
        if op == "status":
            return dict(
                status="COMPLETE",
                is_private=True,
                source_sha256=studio._get("session")["code_sha256"],
                machine_shape="NvidiaTeslaT4",
                failure="",
            )
        if op == "download":
            import shutil
            from pathlib import Path

            root = Path(payload["directory"])
            root.mkdir(parents=True, exist_ok=True)
            t = studio._smoke()
            shutil.copyfile(bundle(tmp_path, t), root / "result.zip")
            for name, value in {
                "bootstrap.json": dict(status="completed", stage="finished"),
                "cuda-proof.json": dict(
                    request_sha256=t["request_sha256"],
                    execution=t["request"]["execution"],
                    model_parameters_cuda=True,
                    parameter_count=1,
                    gpu_device="MOCK fixture, no actual GPU",
                    cuda_version="12.8",
                ),
                "gpu-telemetry.json": dict(samples=[[0, 50, 100, 200]], gpu_utilization_max_percent=50),
                "process-metrics.json": dict(os_peak_rss_bytes=128 * 1024**2),
            }.items():
                (root / name).write_text(json.dumps(value), encoding="utf-8")
            return dict(bytes=1234, downloaded_files=5, reused=0)
        return original(op, payload)

    studio.transport = completed
    result = studio.collect()
    assert result["status"] == "imported" and studio.status()["ready"]
    run = studio.store.get("run", result["quality_run_id"])
    assert run["owner_review"] is None and run["voice_quality_approval"] == "PENDING_OWNER_REVIEW"
    jobs = service.registry.jobs()
    assert studio.collect() == result and service.registry.jobs() == jobs
    assert all(
        len(s["versions"]) == 1 for s in studio.remote.w.get(studio._smoke()["project_id"])["segments"]
    )


@pytest.mark.parametrize("range_supported", [True, False])
def test_interrupted_result_download_resumes_or_restarts_safely(tmp_path, monkeypatch, range_supported):
    data = b"completed-verified-artifact"
    target = tmp_path / "result.zip"
    target.with_suffix(".zip.part").write_bytes(data[:7])
    seen = []

    class Response(io.BytesIO):
        status = 206 if range_supported else 200
        headers = {"Content-Range": f"bytes 7-{len(data) - 1}/{len(data)}"} if range_supported else {}

    def open_url(request, timeout):
        seen.append(request.get_header("Range"))
        return Response(data[7:] if range_supported else data)

    monkeypatch.setattr("voice_studio.kaggle_client.urllib.request.urlopen", open_url)
    digest = hashlib.sha256(data).hexdigest()
    assert not download_verified("https://artifact.example/result", target, digest, limit=len(data))["reused"]
    assert seen == ["bytes=7-"] and target.read_bytes() == data
    assert download_verified("https://artifact.example/result", target, digest)["reused"]
    assert len(seen) == 1


def test_corrupt_partial_is_retained_without_publishing(tmp_path, monkeypatch):
    class Response(io.BytesIO):
        status = 200
        headers = {}

    monkeypatch.setattr(
        "voice_studio.kaggle_client.urllib.request.urlopen", lambda *a, **k: Response(b"wrong")
    )
    target = tmp_path / "result.zip"
    with pytest.raises(ValueError, match="checksum"):
        download_verified("https://artifact.example/result", target, "0" * 64, limit=5)
    assert not target.exists() and list(tmp_path.glob("*.corrupt-*"))
