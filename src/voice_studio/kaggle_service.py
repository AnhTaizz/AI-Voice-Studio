"""Explicit one-session free Kaggle smoke over the existing production transfer."""

import base64
import hashlib
import io
import json
import os
import subprocess
import time
import uuid
import zipfile
from pathlib import Path

from .artifacts import write_json
from .dotenv import reject_credentials, worker_environment
from .quality_service import QualityStudio
from .resources import exclusive_lock, preflight, sha256

SMOKE_TRANSFER = "181970e3460dbe2ef526f3547cbab2ba"
SMOKE_TEXT = "Mai nhìn dòng sông rồi khẽ mỉm cười."
AUTHORIZATION = "owner-2026-11-30-one-private-free-smoke"


class KaggleStudio:
    def __init__(self, remote, transport=None):
        self.remote, self.store = remote, remote.store
        self.settings = remote.w.settings
        self.transport = transport or self._transport
        self._authenticated_signature = None
        self._failed_signature = None

    def _get(self, key):
        try:
            return self.store.get("kaggle", key)
        except KeyError:
            return None

    def _put(self, key, value):
        return self.store.put("kaggle", key, value)

    def _signature(self):
        token = os.getenv("KAGGLE_API_TOKEN", "").strip()
        username = os.getenv("KAGGLE_USERNAME", "").strip()
        return hashlib.sha256((username + ":" + token).encode()).hexdigest() if token and username else None

    def _transport(self, operation, payload):
        default = (
            self.settings.assets / "envs/kaggle" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        )
        configured = os.getenv("AVS_KAGGLE_PYTHON", "").strip()
        python = Path(configured if configured and not configured.startswith("YOUR_") else default)
        if not python.is_file():
            raise ValueError(
                "Kaggle CLI environment missing; install reviewed config/kaggle-cli.lock.txt separately"
            )
        directory = self.settings.assets / "transfers/kaggle-client"
        directory.mkdir(parents=True, exist_ok=True)
        request = directory / (uuid.uuid4().hex + ".json")
        reject_credentials(json.dumps(payload))
        write_json(request, payload)
        env = worker_environment()
        env.update(
            KAGGLE_API_TOKEN=os.getenv("KAGGLE_API_TOKEN", ""),
            KAGGLE_USERNAME=os.getenv("KAGGLE_USERNAME", ""),
            AVS_DOTENV="0",
            PYTHONPATH=str(Path(__file__).parents[1]),
        )
        result = subprocess.run(
            [str(python), "-m", "voice_studio.kaggle_client", operation, str(request)],
            env=env,
            cwd=directory,
            capture_output=True,
            timeout=180 if operation != "download" else 600,
        )
        try:
            value = json.loads(result.stdout)
            reject_credentials(json.dumps(value))
        except (ValueError, UnicodeError):
            raise ValueError("Kaggle client failed; raw headers/credentials withheld") from None
        if not value.get("ok"):
            raise ValueError(
                f"Kaggle {operation} refused ({value.get('error_type')}, HTTP {value.get('http_status')}); no automatic retry"
            )
        return value["result"]

    def verify(self):
        if not self._signature():
            raise ValueError("Kaggle API token and username are required in backend configuration")
        self._authenticated_signature = None
        try:
            value = self.transport("auth", {})
        except Exception:
            self._failed_signature = self._signature()
            raise
        self._put("authentication", value)
        self._authenticated_signature = self._signature()
        self._failed_signature = None
        return self.status()

    def status(self):
        auth, session = self._get("authentication"), self._get("session")
        signature = self._signature()
        ready = False
        if session and session.get("status") == "imported":
            try:
                t = self.remote.get(session["transfer_id"])
                ready = t["status"] == "completed" and all(
                    self.remote.w.valid(s) for s in self.remote.w.get(t["project_id"])["segments"]
                )
            except (KeyError, ValueError, OSError):
                pass
        progress = None
        if session:
            folder = self.folder / "download"
            progress = (
                sum(p.stat().st_size for p in folder.glob("*") if p.is_file()) if folder.is_dir() else 0
            )
        return dict(
            configured=bool(signature),
            authenticated=True
            if signature and signature == self._authenticated_signature
            else False
            if signature and signature == self._failed_signature
            else None,
            last_authentication=auth,
            ready=bool(signature and ready and signature != self._failed_signature),
            gpu_readiness="READY"
            if signature and ready and signature != self._failed_signature
            else "EXPERIMENTAL",
            authorized_smoke=self._get("authorization") is not None,
            remaining_sessions=0 if session else 1 if self._get("authorization") else 0,
            session=session,
            local_download_bytes=progress,
            quota_cost="free GPU only; pay-to-scale must be disabled; 1800 second session cap",
        )

    @property
    def folder(self):
        return self.settings.assets / "transfers/kaggle-live" / SMOKE_TRANSFER

    def _smoke(self):
        t = self.remote.get(SMOKE_TRANSFER)
        items = t["request"]["items"]
        if len(items) != 2 or any(
            i["spoken"].strip() != SMOKE_TEXT
            or i["voice"]["id"] != "turbo-ngoc-huyen"
            or i["request"]["parameters"]
            for i in items
        ):
            raise ValueError("Authorization covers only the frozen two-item synthetic Ngoc Huyen smoke")
        return t

    def authorize_owner_smoke(self):
        """Local execution of the explicit Owner message; never called implicitly at startup."""
        t = self._smoke()
        if not self._get("authorization"):
            self._put(
                "authorization",
                dict(
                    id=AUTHORIZATION,
                    transfer_id=t["id"],
                    request_sha256=t["request_sha256"],
                    max_sessions=1,
                    private=True,
                    free_only=True,
                    timeout_seconds=1800,
                    created=time.time(),
                ),
            )

    def prepare_notebook(self, username):
        t = self._smoke()
        repo = Path(__file__).parents[2]
        files = [
            p for p in (repo / "src/voice_studio").rglob("*") if p.is_file() and p.suffix in (".py", ".json")
        ]
        files += [
            repo / "config" / name
            for name in ("gpu-profile.json", "gpu-linux.lock.txt", "kaggle-bootstrap.json")
        ]
        archive = io.BytesIO()
        hashes = {}
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for path in files:
                data = path.read_bytes()
                reject_credentials(data.decode("utf-8"))
                name = path.relative_to(repo).as_posix()
                hashes[name] = hashlib.sha256(data).hexdigest()
                z.writestr(name, data)
        data = archive.getvalue()
        source = f"""import base64, hashlib, io, json, os, subprocess, sys, zipfile
from pathlib import Path
root = Path('/tmp/avs-approved-smoke')
root.mkdir(parents=True, exist_ok=True)
blob = base64.b64decode({base64.b64encode(data).decode()!r})
assert hashlib.sha256(blob).hexdigest() == {hashlib.sha256(data).hexdigest()!r}
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    for member in z.infolist():
        target = (root / member.filename).resolve()
        assert root in target.parents and member.file_size < 4*1024**2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(member))
request = root / 'request.json'
request.write_text({json.dumps(t["request"], ensure_ascii=False)!r}, encoding='utf-8')
env = {{k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('KEY','TOKEN','SECRET','PASSWORD','CREDENTIAL','COOKIE','AUTHORIZATION'))}}
env['AVS_DOTENV'] = '0'
subprocess.run([sys.executable, str(root/'src/voice_studio/kaggle_bootstrap.py'), str(request), '--source', str(root), '--output', '/kaggle/working/voice-output'], env=env, check=True, timeout=1650)
"""
        reject_credentials(source)
        notebook = dict(
            nbformat=4,
            nbformat_minor=5,
            metadata=dict(kernelspec=dict(display_name="Python 3", language="python", name="python3")),
            cells=[
                dict(
                    cell_type="markdown",
                    metadata={},
                    source="# Owner-authorized private synthetic VieNeu Turbo CUDA smoke\nTwo authored sentences only. One free session, no paid fallback, no credentials embedded.",
                ),
                dict(cell_type="code", metadata={}, execution_count=None, outputs=[], source=source),
            ],
        )
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / "smoke.ipynb"
        write_json(path, notebook)
        write_json(self.folder / "source-checksums.json", hashes)
        slug = username.lower() + "/avs-turbo-smoke-181970e3-20261130"
        return dict(
            slug=slug,
            title="AVS Turbo Smoke 181970e3 20261130",
            notebook=str(path),
            notebook_sha256=sha256(path),
            notebook_bytes=path.stat().st_size,
            source_checksums=hashes,
            code_sha256=hashlib.sha256(source.strip().encode()).hexdigest(),
        )

    def submit(self):
        with exclusive_lock(self.settings.assets / "locks/kaggle-submit.lock"):
            existing = self._get("session")
            if existing:
                return existing  # One reservation survives crashes and ambiguous HTTP outcomes.
            t = self._smoke()
            approval = self._get("authorization")
            if not approval or approval["request_sha256"] != t["request_sha256"]:
                raise ValueError("This exact private/free smoke has no Owner authorization")
            self.verify()
            auth = self._get("authentication")
            q = auth["quota"]
            if q["pay_to_scale_enabled"] or any(
                q[k] is None for k in ("used_seconds", "reserved_seconds", "minimum_seconds", "total_seconds")
            ):
                raise ValueError("Free quota not established or pay-to-scale enabled; refusing dispatch")
            remaining = (
                min(q["minimum_seconds"], q["total_seconds"]) - q["used_seconds"] - q["reserved_seconds"]
            )
            if remaining < 3600:  # Conservative allowance for the two-T4 session shape.
                raise ValueError("Insufficient verified free GPU quota for the bounded smoke")
            preflight(self.settings, 16 * 1024**2)
            notebook = self.prepare_notebook(auth["username"])
            state = dict(
                status="submission_unknown",
                transfer_id=t["id"],
                request_sha256=t["request_sha256"],
                slug=notebook["slug"],
                notebook_sha256=notebook["notebook_sha256"],
                code_sha256=notebook["code_sha256"],
                submitted=time.time(),
                max_sessions=1,
                timeout_seconds=1800,
                private=True,
                free_only=True,
            )
            self._put("session", state)  # Reserve BEFORE the sole mutating remote call.
            started = time.perf_counter()
            try:
                result = self.transport("submit", {k: notebook[k] for k in ("slug", "title", "notebook")})
                state.update(
                    status="submitted",
                    **result,
                    upload_seconds=time.perf_counter() - started,
                    upload_bytes=notebook["notebook_bytes"],
                )
            except Exception:
                state["failure"] = (
                    "Submission outcome unknown/refused; no automatic resubmission. Recover the same notebook only."
                )
                self._put("session", state)
                raise
            return self._put("session", state)

    def refresh(self):
        state = self._get("session")
        if not state or not state.get("version"):
            raise ValueError("No acknowledged Kaggle version; do not create another session")
        value = self.transport("status", dict(slug=state["slug"], version=state["version"]))
        state.update(remote=value, last_checked=time.time())
        if state["status"] not in ("downloading", "imported"):
            state["status"] = value["status"].lower()
        return self._put("session", state)

    def collect(self):
        with exclusive_lock(self.settings.assets / "locks/kaggle-collect.lock"):
            previous = self._get("session")
            if previous and previous["status"] == "imported" and self.status()["ready"]:
                return previous
            state = self.refresh()
            if state["remote"].get("source_sha256") != state["code_sha256"] or not state["remote"].get(
                "is_private"
            ):
                raise ValueError("Returned notebook source/privacy differs from the authorized upload")
            if state["remote"]["status"] not in ("COMPLETE", "ERROR", "CANCELED"):
                raise ValueError("Kaggle notebook still queued/running; no regeneration or extra dispatch")
            preflight(self.settings, 256 * 1024**2)
            state["status"] = "downloading"
            self._put("session", state)
            root = self.folder / "download"
            started = time.perf_counter()
            result = self.transport(
                "download",
                dict(
                    slug=state["slug"],
                    version=state["version"],
                    directory=str(root),
                    request_sha256=state["request_sha256"],
                ),
            )
            state.update(download_seconds=time.perf_counter() - started, download=result)
            bootstrap = json.loads((root / "bootstrap.json").read_text(encoding="utf-8"))
            if bootstrap["status"] != "completed":
                state.update(
                    status="failed",
                    failure="Remote setup/inference failed at "
                    + bootstrap["stage"]
                    + "; inspect downloaded diagnostics; no second GPU session",
                )
                return self._put("session", state)
            proof = json.loads((root / "cuda-proof.json").read_text())
            telemetry = json.loads((root / "gpu-telemetry.json").read_text())
            process = json.loads((root / "process-metrics.json").read_text())
            t = self._smoke()
            if (
                proof["request_sha256"] != t["request_sha256"]
                or proof["execution"] != t["request"]["execution"]
                or proof["model_parameters_cuda"] is not True
                or proof["parameter_count"] <= 0
                or not telemetry["samples"]
                or telemetry["gpu_utilization_max_percent"] <= 0
            ):
                raise ValueError("Real CUDA model/utilization evidence is missing; provider cannot be READY")
            import_started = time.perf_counter()
            imported = self.remote.import_result(
                t["id"],
                root / "result.zip",
                verified_execution=dict(
                    request_sha256=t["request_sha256"],
                    slug=state["slug"],
                    version=state["version"],
                    peak_worker_rss_bytes=process["os_peak_rss_bytes"],
                ),
            )
            if imported["status"] != "completed":
                raise ValueError("Incomplete GPU smoke import; cannot promote provider")
            state["import_seconds"] = time.perf_counter() - import_started
            project = self.remote.w.get(t["project_id"])
            if project["exports"]:
                e = project["exports"][-1]
                exported = dict(
                    audio=str(self.settings.assets / e["artifact"] / "narration.wav"),
                    manifest=json.loads(
                        (self.settings.assets / e["artifact"] / "manifest.json").read_text(encoding="utf-8")
                    ),
                )
            else:
                exported = self.remote.w.export(project["id"])
                project = self.remote.w.get(project["id"])
            quality = QualityStudio(self.remote.w, self.store)
            run_id = hashlib.sha256(("kaggle-live-smoke:" + t["id"]).encode()).hexdigest()[:32]
            try:
                run = self.store.get("run", run_id)
            except KeyError:
                run = dict(
                    id=run_id,
                    kind="remote_smoke",
                    status="succeeded",
                    created=time.time(),
                    voice_id="turbo-ngoc-huyen",
                    text=project["original_script"],
                    text_sha256=hashlib.sha256(project["original_script"].encode()).hexdigest(),
                    configuration=project["configuration"],
                    execution=t["request"]["execution"],
                    pause=project["pause"],
                    parameters={},
                    owner_review=None,
                    voice_quality_approval="PENDING_OWNER_REVIEW",
                    variants=[
                        dict(
                            label="GPU",
                            description="Kaggle real CUDA smoke; technical evidence only",
                            project_id=project["id"],
                            status="succeeded",
                            export=project["exports"][-1],
                            metrics=quality.metrics(project, exported, False),
                        )
                    ],
                )
                quality.save(run)
            state.update(
                status="imported",
                quality_run_id=run_id,
                imported=time.time(),
                total_send_to_audio_seconds=time.time() - state["submitted"],
                gpu=proof["gpu_device"],
                cuda_version=proof["cuda_version"],
                telemetry=telemetry | {"samples": len(telemetry["samples"])},
                bootstrap=bootstrap,
                process=process,
                failure=None,
            )
            return self._put("session", state)
