"""Pinned local ASR candidates, checksum cache and explicit review-safe corpus adoption."""

import json
import math
import re
import subprocess
import time
import uuid
from pathlib import Path

import psutil

from .artifacts import write_json
from .custom_voices import digest, identity, text
from .dotenv import worker_environment
from .engine_catalog import runtime_packages
from .model_manager import bundle_dir, install_bundle, verify_bundle
from .resources import exclusive_lock, preflight, process_identity, sha256, stop_process_tree

LOCK = Path(__file__).with_name("data") / "stt-model.lock.json"
WORKER = Path(__file__).with_name("engines") / "stt_worker.py"
DEPENDENCIES = Path(__file__).parents[2] / "config/stt-windows.lock.txt"


def config():
    return json.loads(LOCK.read_text(encoding="utf-8"))


def python(settings):
    return settings.assets / "envs/stt/Scripts/python.exe"


def install(settings):
    return install_bundle(settings, lock=config())


def status(settings):
    lock = config()
    root = bundle_dir(settings, lock)
    missing = [
        r["name"]
        for r in lock["files"]
        if not (root / r["name"]).is_file()
        or (root / r["name"]).stat().st_size != r["bytes"]
        or sha256(root / r["name"]) != r["sha256"]
    ]
    evidence_path = settings.assets / "state/stt-validation.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.exists() else {}
    verified = evidence.get("runtime") == fingerprint() and evidence.get("model_revision") == lock["revision"]
    return dict(
        runtime_validation="CPU_INFERENCE_PASS" if verified else "NOT_VALIDATED",
        engine=lock["id"],
        model_revision=lock["revision"],
        status="NOT_INSTALLED" if missing or not python(settings).exists() else "INSTALLED_LOCAL",
        assets_status="MISSING" if missing else "VERIFIED",
        missing=missing,
        automatic_download=False,
        device="cpu",
        compute_type="int8",
        available_ram_bytes=psutil.virtual_memory().available,
        required_ram_bytes=lock["required_ram_bytes"],
        languages=["auto", "vi", "en", "ja"],
        word_timestamps=True,
        external_audio_api=False,
    )


def fingerprint():
    return digest(
        dict(
            model=sha256(LOCK),
            dependencies=sha256(DEPENDENCIES),
            worker=sha256(WORKER),
            guard=sha256(WORKER.with_name("vieneu_worker.py")),
        )
    )


def validate(value, audio_sha, revision, duration):
    if (
        value.get("audio_sha256") != audio_sha
        or value.get("model_revision") != revision
        or abs(value.get("audio_seconds", -1) - duration) > 0.02
    ):
        raise ValueError("STT cache audio/model/duration identity changed")
    text(value.get("text", ""), 8000)
    probability = value.get("language_probability")
    if type(probability) not in (int, float) or not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("Invalid STT language probability")
    if not isinstance(value.get("segments"), list) or len(value["segments"]) > 512:
        raise ValueError("Unbounded ASR timestamp segments")
    last = -0.1
    for segment in value["segments"]:
        words = segment.get("words", [])
        if not isinstance(words, list) or len(words) > 2000:
            raise ValueError("Unbounded ASR words")
        for row in [segment, *words]:
            a, b = row.get("start"), row.get("end")
            if (
                any(type(v) not in (int, float) or not math.isfinite(v) for v in (a, b))
                or not 0 <= a <= b <= duration + 0.08
            ):
                raise ValueError("ASR timestamp outside clip bounds")
        if segment["start"] < last - 0.08:
            raise ValueError("ASR segments are out of order")
        last = segment["end"]
    return value


class SpeechToText:
    def __init__(self, corpus):
        self.c = corpus
        self.settings = corpus.settings

    def subject(self, row, language):
        if not isinstance(language, str) or (language != "auto" and not re.fullmatch("[a-z]{2,3}", language)):
            raise ValueError("Select a supported STT language or auto")
        return dict(
            audio_sha256=row["audio_sha256"],
            model_revision=config()["revision"],
            runtime=fingerprint(),
            language=language,
            options=config()["options"],
        )

    def folder(self, key):
        return self.settings.assets / "cache/stt" / key

    def cached(self, key, row):
        path = self.folder(key) / "result.json"
        if not path.exists():
            return None
        if path.stat().st_size > 2 * 1024**2:
            raise ValueError("Oversized STT cache")
        value = json.loads(path.read_text(encoding="utf-8"))
        checksum = value.pop("result_sha256", None)
        if digest(value) != checksum or value.get("cache_key") != key:
            raise ValueError("STT cache checksum changed")
        validate(value, row["audio_sha256"], config()["revision"], row["duration"])
        return dict(**value, result_sha256=checksum)

    def adopt(self, voice, cid, key, expected_version):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(voice) + ".lock")):
            profile = self.c.get(voice)
            self.c.require_rights(profile)
            row = next(c for c in profile["clips"] if c["id"] == cid)
            result = self.cached(key, row)
            if result is None:
                raise ValueError("STT candidate missing")
            # Even a concurrent manual edit/approval always wins over automated work.
            if (
                row.get("superseded_by")
                or row.get("quality_status") == "OWNER_APPROVED"
                or row.get("version", 1) != expected_version
            ):
                return dict(id=cid, status="PRESERVED_OWNER_EDIT_OR_APPROVAL", cache_key=key)
            if row.get("asr", {}).get("result_sha256") == result["result_sha256"]:
                return dict(id=cid, status="CACHED_UNCHANGED", cache_key=key)
            row["asr"] = dict(
                cache_key=key,
                result_sha256=result["result_sha256"],
                model_revision=result["model_revision"],
                language=result["language"],
                language_probability=result["language_probability"],
                text=result["text"],
                segments=result["segments"],
                metrics=result["metrics"],
                status="AUTOMATIC_CANDIDATE",
                owner_approved=False,
            )
            if not row["transcript"].strip():
                row["transcript"] = result["text"]
                row["transcript_origin"] = dict(
                    kind="automatic", cache_key=key, model_revision=result["model_revision"]
                )
                row["transcript_timestamps"] = result["segments"]
                row["alignment_status"] = "TIMESTAMP_BOUNDS_VALID_CONTENT_UNVERIFIED"
                row["quality_status"] = "OWNER_REVIEW_REQUIRED"
            else:
                row["alignment_status"] = "MANUAL_TRANSCRIPT_ASR_SUGGESTION_ONLY"
            row["version"] = row.get("version", 1) + 1
            write_json(self.c.folder(voice) / "corpus" / cid / f"metadata.v{row['version']:06d}.json", row)
            self.c.save(profile)
            return dict(id=cid, status="AUTOMATIC_REVIEW_REQUIRED", cache_key=key)

    def apply(self, voice, cid, version):
        # Explicit adoption into editable text still never grants review/training approval.
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(voice) + ".lock")):
            profile = self.c.get(voice)
            self.c.require_rights(profile)
            row = next(c for c in profile["clips"] if c["id"] == cid)
            if (
                row.get("superseded_by")
                or row.get("quality_status") == "OWNER_APPROVED"
                or row.get("version", 1) != version
            ):
                raise ValueError(
                    "Approved/changed transcript is preserved; create an explicit manual edit first"
                )
            key = row["asr"]["cache_key"]
            value = self.cached(key, row)
            row.update(
                transcript=value["text"],
                transcript_origin=dict(
                    kind="automatic", cache_key=key, model_revision=value["model_revision"]
                ),
                transcript_timestamps=value["segments"],
                alignment_status="TIMESTAMP_BOUNDS_VALID_CONTENT_UNVERIFIED",
                quality_status="OWNER_REVIEW_REQUIRED",
                version=version + 1,
            )
            write_json(self.c.folder(voice) / "corpus" / cid / f"metadata.v{row['version']:06d}.json", row)
            self.c.save(profile)
            return row

    def execute(self, body, should_stop=lambda: False, progress=lambda **values: None):
        voice = body["voice_id"]
        profile = self.c.get(voice)
        self.c.require_rights(profile)
        ids = body["clip_ids"]
        language = body.get("language", "vi")
        if not isinstance(ids, list) or not 1 <= len(ids) <= 32 or len(set(ids)) != len(ids):
            raise ValueError("Choose 1..32 distinct STT clips")
        selected = [next((c for c in profile["clips"] if c["id"] == key), None) for key in ids]
        if any(c is None or c.get("superseded_by") for c in selected):
            raise ValueError("STT requires active clips from the selected speaker")
        completed, pending, failed = [], [], []
        for row in selected:
            if row.get("quality_status") == "OWNER_APPROVED":
                completed.append(dict(id=row["id"], status="PRESERVED_OWNER_APPROVAL"))
                continue
            path = (self.settings.assets / row["path"]).resolve()
            if not path.is_relative_to(self.c.folder(voice)) or sha256(path) != row["audio_sha256"]:
                raise ValueError("STT source clip checksum changed")
            key = digest(self.subject(row, language))
            cache = self.cached(key, row)
            raw = self.folder(key) / "worker-result.json"
            if cache is None and raw.exists():
                recovered = self.read_receipt(raw, key, row)
                recovered["result_sha256"] = digest(recovered)
                write_json(self.folder(key) / "result.json", recovered)
                cache = self.cached(key, row)
            if cache:
                result = self.adopt(voice, row["id"], key, row.get("version", 1))
                completed.append(dict(**result, cache_reused=True))
                continue
            pending.append(
                dict(
                    id=row["id"],
                    audio=str(path),
                    audio_sha256=row["audio_sha256"],
                    cache_key=key,
                    language=language,
                    receipt=str(self.folder(key) / "worker-result.json"),
                    metadata_version=row.get("version", 1),
                    row=row,
                )
            )
        progress(completed=len(completed), total=len(selected), stage="cached_or_pending")
        telemetry = {}
        if pending and not should_stop():
            lock = config()
            directory = self.verify_runtime(lock)
            run = self.settings.assets / "evidence/stt" / uuid.uuid4().hex
            run.mkdir(parents=True)
            for item in pending:
                self.folder(item["cache_key"]).mkdir(parents=True, exist_ok=True)
            payload = dict(
                lock=lock,
                model_dir=str(directory),
                items=[
                    {k: v for k, v in item.items() if k not in ("row", "metadata_version")}
                    for item in pending
                ],
                parent_identity=process_identity(),
                cancel_file=str(run / "cancel"),
            )
            with exclusive_lock(self.settings.assets / "locks/local.lock"):
                preflight(self.settings, 8 * 1024**2)
                available = psutil.virtual_memory().available
                if available < lock["required_ram_bytes"]:
                    raise MemoryError(
                        f"BLOCKED_RESOURCE STT: actual {available} < required {lock['required_ram_bytes']} bytes"
                    )
                telemetry = self.run_worker(
                    payload,
                    run,
                    should_stop,
                    lambda n: progress(completed=len(completed) + n, total=len(selected), stage="transcribe"),
                )
            for item in pending:
                path = Path(item["receipt"])
                if not path.exists():
                    failure = run / (item["id"] + ".error.json")
                    failed.append(
                        dict(
                            id=item["id"],
                            error=json.loads(failure.read_text(encoding="utf-8"))
                            if failure.exists()
                            else "Not completed; explicit resume required",
                        )
                    )
                    continue
                value = self.read_receipt(path, item["cache_key"], item["row"])
                value["metrics"].update(peak_worker_rss_bytes=telemetry["peak_worker_rss_bytes"])
                value["result_sha256"] = digest(value)
                write_json(self.folder(item["cache_key"]) / "result.json", value)
                completed.append(
                    dict(
                        **self.adopt(voice, item["id"], item["cache_key"], item["metadata_version"]),
                        cache_reused=False,
                    )
                )
            if any(r.get("cache_reused") is False for r in completed):
                write_json(
                    self.settings.assets / "state/stt-validation.json",
                    dict(
                        model_revision=lock["revision"],
                        runtime=fingerprint(),
                        completed=len(completed),
                        failed=len(failed),
                        weights_format="ctranslate2-native-no-pickle",
                        device="cpu",
                    ),
                )
        if pending and should_stop() and not telemetry:
            failed.extend(
                dict(id=item["id"], error="Cancelled before worker start; explicit resume required")
                for item in pending
            )
        progress(completed=len(completed), total=len(selected), stage="done")
        return dict(
            completed=completed,
            failed=failed,
            status="partial" if failed else "completed",
            telemetry=telemetry,
            automatic_approval=False,
            training_ready=False,
        )

    def verify_runtime(self, lock):
        directory = verify_bundle(self.settings, lock)
        packages = runtime_packages(python(self.settings))
        shared = lock.get("shared_dependency")
        if shared:
            if sha256(Path(__file__).parents[2] / "config/engine.lock.txt") != shared["engine_lock_sha256"]:
                raise ValueError("Shared reviewed dependency lock changed")
            paths = (packages / "studio-shared-runtime.pth").read_text(encoding="utf-8").strip().splitlines()
            if (
                len(paths) != 1
                or Path(paths[0]).resolve() != (self.settings.assets / shared["site_packages"]).resolve()
            ):
                raise ValueError("Shared runtime path differs from reviewed dependency")
        for name, checksum in lock["sdk_sources"].items():
            if sha256(packages / name) != checksum:
                raise ValueError("Pinned STT loader changed")
        return directory

    def inspect_audio(self, rows, language="vi"):
        """Read-only ASR for <=6 existing production segments; no corpus/review mutation."""
        if not 1 <= len(rows) <= 6:
            raise ValueError("Select 1..6 short diagnostics")
        lock = config()
        directory = self.verify_runtime(lock)
        values, pending = {}, []
        for row in rows:
            path = Path(row["audio"]).resolve()
            if (
                not path.is_relative_to(self.settings.assets.resolve())
                or sha256(path) != row["audio_sha256"]
                or not 0 < row["duration"] <= 120
            ):
                raise ValueError("Production diagnostic audio identity/duration changed")
            key = digest(self.subject(row, language))
            result = self.cached(key, row)
            if result:
                values[row["id"]] = result
            else:
                self.folder(key).mkdir(parents=True, exist_ok=True)
                pending.append(
                    dict(
                        id=row["id"],
                        audio=str(path),
                        audio_sha256=row["audio_sha256"],
                        language=language,
                        cache_key=key,
                        receipt=str(self.folder(key) / "worker-result.json"),
                        row=row,
                    )
                )
        if pending:
            run = self.settings.assets / "evidence/stt" / uuid.uuid4().hex
            run.mkdir(parents=True)
            payload = dict(
                lock=lock,
                model_dir=str(directory),
                items=[{k: v for k, v in r.items() if k != "row"} for r in pending],
                parent_identity=process_identity(),
                cancel_file=str(run / "cancel"),
            )
            with exclusive_lock(self.settings.assets / "locks/local.lock"):
                preflight(self.settings, 8 * 1024**2)
                available = psutil.virtual_memory().available
                if available < lock["required_ram_bytes"]:
                    raise MemoryError(
                        f"BLOCKED_RESOURCE STT: actual {available} < required {lock['required_ram_bytes']}"
                    )
                telemetry = self.run_worker(payload, run, lambda: False, lambda n: None)
            for item in pending:
                path = Path(item["receipt"])
                if not path.exists():
                    raise RuntimeError(
                        f"STT diagnostic failed; retained partial receipts in {run.name}: {telemetry.get('failure')}"
                    )
                value = self.read_receipt(path, item["cache_key"], item["row"])
                value["metrics"]["peak_worker_rss_bytes"] = telemetry["peak_worker_rss_bytes"]
                value["result_sha256"] = digest(value)
                write_json(self.folder(item["cache_key"]) / "result.json", value)
                values[item["id"]] = value
        return values

    def read_receipt(self, path, key, row):
        if path.stat().st_size > 2 * 1024**2:
            raise ValueError("Oversized ASR worker receipt")
        value = json.loads(path.read_text(encoding="utf-8"))
        checksum = value.pop("worker_result_sha256", None)
        if digest(value) != checksum or value.get("cache_key") != key:
            raise ValueError("Worker receipt checksum/subject changed")
        return validate(value, row["audio_sha256"], config()["revision"], row["duration"])

    def run_worker(self, payload, run, should_stop, progress):
        write_json(run / "request.json", payload)
        env = {
            **worker_environment(),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "CUDA_VISIBLE_DEVICES": "",
            "PYTHONUTF8": "1",
            "HF_HOME": str(self.settings.assets / "cache/huggingface"),
        }
        peak = 0
        started = time.monotonic()
        reported = -1
        failure = None
        with (run / "worker.log").open("w", encoding="utf-8") as log:
            p = subprocess.Popen(
                [str(python(self.settings)), "-I", "-B", str(WORKER), str(run / "request.json"), str(run)],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            owner = process_identity(p.pid)
            try:
                while p.poll() is None:
                    if should_stop():
                        (run / "cancel").touch(exist_ok=True)
                    try:
                        peak = max(
                            peak,
                            sum(
                                x.memory_info().rss
                                for x in [
                                    psutil.Process(p.pid),
                                    *psutil.Process(p.pid).children(recursive=True),
                                ]
                            ),
                        )
                    except psutil.Error:
                        pass
                    file = run / "progress.json"
                    if file.exists():
                        n = json.loads(file.read_text())["completed"]
                        if n != reported:
                            progress(n)
                            reported = n
                    if time.monotonic() - started > min(1800, 180 * len(payload["items"])):
                        raise TimeoutError("STT bounded runtime exceeded; completed item receipts retained")
                    time.sleep(0.1)
            except Exception as exc:
                failure = str(exc)
            finally:
                if p.poll() is None:
                    stop_process_tree(owner)
                p.wait()
        if p.returncode:
            failure = failure or f"STT worker failed ({p.returncode}); inspect local diagnostics {run.name}"
        write_json(
            run / "worker.exit.json",
            dict(exit_code=p.returncode, failure=failure, peak_worker_rss_bytes=peak),
        )
        return dict(
            peak_worker_rss_bytes=peak,
            worker_wall_seconds=time.monotonic() - started,
            device="cpu",
            model_loads=1 if (run / "ready.json").exists() else 0,
            failure=failure,
        )
