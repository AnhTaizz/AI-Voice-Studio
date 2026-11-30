"""Explicit local preparation/import and honest compute status. No remote dispatch."""

import json
import os
import time
import uuid

from fastapi import File, UploadFile
from fastapi.responses import FileResponse

from .remote_contract import MAX_BUNDLE
from .remote_service import RemoteExecution, gpu_profile
from .remote_study import prepare_study, reconcile_study
from .resources import preflight


def register_compute_routes(app, w, safe_id, idle):
    from .kaggle_service import KaggleStudio

    remote = RemoteExecution(w)
    app.state.remote = remote
    kaggle = KaggleStudio(remote)
    app.state.kaggle = kaggle

    def public(t):
        return {k: v for k, v in t.items() if k not in ("request", "owner")}

    @app.get("/api/v1/compute")
    def compute_status():
        from .provider_config import provider_status

        credentials = {p["id"]: p for p in provider_status()["providers"]}
        rows = []
        for key, label in (
            ("local", "Local CPU"),
            ("local-gpu", "Local GPU"),
            ("kaggle", "Kaggle"),
            ("modal", "Modal"),
            ("colab", "Colab"),
        ):
            rows.append(
                dict(
                    id=key,
                    label=label,
                    status="READY" if key == "local" else "EXPERIMENTAL" if key == "kaggle" else "NOT_READY",
                    configured=credentials.get(key, {}).get("configured", key == "local"),
                    compatibility="installed CPU adapters"
                    if key == "local"
                    else "Turbo pinned hybrid GPU cohort; manual import"
                    if key == "kaggle"
                    else "not implemented",
                    quota_cost="local electricity excluded"
                    if key == "local"
                    else "unknown; verify Owner session allowance"
                    if key == "kaggle"
                    else "spending approval required"
                    if key == "modal"
                    else "not verified",
                    automatic_dispatch=False,
                    real_gpu_execution_verified=False,
                )
            )
        kaggle_status = kaggle.status()
        for row in rows:
            if row["id"] == "kaggle":
                row.update(
                    status=kaggle_status["gpu_readiness"],
                    configured=kaggle_status["configured"],
                    authenticated=kaggle_status["authenticated"],
                    real_gpu_execution_verified=kaggle_status["ready"],
                    quota_cost=kaggle_status["quota_cost"],
                    compatibility="Pinned Turbo hybrid CUDA/ONNX codec; separate cohort; one authorized smoke",
                )
        return dict(
            providers=rows,
            kaggle=kaggle_status,
            transfers=[public(t) for t in remote.store.list("remote_transfer")],
            gpu_profile={
                k: gpu_profile()[k]
                for k in (
                    "backend",
                    "model_revision",
                    "runtime_versions",
                    "compatibility",
                    "linux_environment_verified",
                )
            }
            | {
                "linux_environment_verified": bool(
                    kaggle_status.get("session", {}).get("status") == "imported"
                )
                if kaggle_status.get("session")
                else False
            },
        )

    @app.post("/api/v1/compute/kaggle/verify")
    def verify_kaggle():
        return kaggle.verify()

    @app.post("/api/v1/compute/kaggle/submit")
    def submit_kaggle(body: dict):
        if body:
            raise ValueError("Only the fixed Owner-authorized minimal smoke is accepted")
        return kaggle.submit()

    @app.post("/api/v1/compute/kaggle/refresh")
    def refresh_kaggle():
        return kaggle.refresh()

    @app.post("/api/v1/compute/kaggle/collect")
    def collect_kaggle():
        return kaggle.collect()

    @app.post("/api/v1/compute/prepare")
    def prepare(body: dict):
        pid = safe_id(body["project_id"])
        idle(pid)
        return public(remote.prepare(pid, body["request_key"]))

    @app.post("/api/v1/compute/studies/{key}/prepare")
    def prepare_quality(key, body: dict):
        return app.state.quality.dto(prepare_study(remote, app.state.director, safe_id(key)))

    @app.get("/api/v1/compute/transfers/{key}/input.zip")
    def download(key):
        return FileResponse(
            remote.package(safe_id(key)),
            media_type="application/zip",
            filename="gpu-input-" + key[:8] + ".zip",
        )

    @app.get("/api/v1/compute/runner.zip")
    def runner_package():
        import zipfile
        from pathlib import Path

        from .resources import sha256

        repo = Path(__file__).parents[2]
        target = w.settings.assets / "transfers/gpu-runner.zip"
        target.parent.mkdir(parents=True, exist_ok=True)
        preflight(w.settings, 8 * 1024**2)
        files = [
            p for p in (repo / "src/voice_studio").rglob("*") if p.is_file() and p.suffix in (".py", ".json")
        ]
        files += [repo / "config/gpu-profile.json", repo / "config/gpu-linux.lock.txt"]
        files += list((repo / "examples/kaggle").glob("*"))
        receipt = {str(p.relative_to(repo)).replace("\\", "/"): sha256(p) for p in files if p.is_file()}
        temporary = target.with_suffix(".zip.part")
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as z:
            for p in files:
                if p.is_file():
                    z.write(p, str(p.relative_to(repo)).replace("\\", "/"))
            z.writestr("source-checksums.json", json.dumps(receipt, indent=2))
        temporary.replace(target)
        return FileResponse(target, media_type="application/zip", filename="voice-studio-gpu-runner.zip")

    @app.get("/api/v1/compute/transfers/{key}")
    def transfer(key):
        return public(remote.get(safe_id(key)))

    @app.post("/api/v1/compute/transfers/{key}/import")
    async def import_results(key, file: UploadFile = File(...)):
        key = safe_id(key)
        t = remote.get(key)
        idle(t["project_id"])
        preflight(w.settings, MAX_BUNDLE)
        root = w.settings.assets / "transfers/incoming"
        root.mkdir(parents=True, exist_ok=True)
        temporary = root / (uuid.uuid4().hex + ".zip.part")
        total = 0
        try:
            with temporary.open("wb") as stream:
                while chunk := await file.read(1024**2):
                    total += len(chunk)
                    if total > MAX_BUNDLE:
                        raise ValueError("Bundle exceeds 256 MiB")
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
            path = temporary.with_suffix("")
            temporary.replace(path)
            # Import is synchronous domain work; run it outside the async event loop.
            from starlette.concurrency import run_in_threadpool

            result = await run_in_threadpool(remote.import_result, key, path)
            await run_in_threadpool(reconcile_study, remote, result.get("source_run_id"))
            return public(result)
        except Exception:
            w.service.recover_jobs(job_ids=[item["job_id"] for item in t["request"]["items"]])
            t.update(
                status="import_failed",
                failure="Artifact validation/import refused; prior audio preserved",
                transfer_progress="failed; retry explicit validated import",
            )
            remote.store.put("remote_transfer", key, t)
            raise
        finally:
            await file.close()

    @app.post("/api/v1/providers/gemini/local-budget")
    def set_local_budget(body: dict):
        if set(body) != {"rpm", "tpm", "rpd"} or any(
            type(body[k]) is not int or not 1 <= body[k] <= limit
            for k, limit in (("rpm", 1000), ("tpm", 10000000), ("rpd", 100000))
        ):
            raise ValueError("Positive bounded local RPM/TPM/rolling24h attempts required")
        store = remote.store
        try:
            policy = store.get("provider_policy", "gemini")
        except KeyError:
            raise ValueError("Configure/confirm free policy separately before editing local caps") from None
        store.put(
            "provider_policy_change",
            uuid.uuid4().hex,
            dict(
                created=time.time(),
                source="explicit_owner_settings",
                previous=policy.get("local_budget", dict(rpm=1, tpm=16000, rpd=5)),
                updated=body,
            ),
        )
        policy["local_budget"] = body
        store.put("provider_policy", "gemini", policy)
        return dict(saved=True, ledger_reset=False, status=app.state.intelligence.gemini.public_status())
