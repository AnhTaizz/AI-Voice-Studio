import hashlib
import json
import os
import re
import time
import uuid
import wave
from dataclasses import asdict
from pathlib import Path

from .artifacts import atomic_copy, atomic_text, write_json
from .audio import inspect_wav
from .compute import LocalComputeProvider
from .contracts import SynthesisRequest
from .engines.mock import MockEngine
from .engines.vieneu import PiperEngine, VieneuNanoEngine, VieneuTurboEngine
from .model_manager import seed_registry
from .registry import Registry
from .resources import exclusive_lock, preflight, process_identity, sha256, stop_process_tree

ARTIFACT_ERRORS = (OSError, ValueError, KeyError, TypeError, EOFError, wave.Error)


def cache_identity(request, model, voice):
    identity = {
        "schema": 1,
        "text": request.text,
        "voice": asdict(voice),
        "model": asdict(model),
        "language": request.language,
        "format": request.audio_format,
        "parameters": request.resolved_parameters(model.engine),
    }
    identity["voice"].pop("favorite")
    if request.execution is not None:
        identity["execution"] = request.execution
    if model.engine not in ("mock", "vieneu-nano"):
        from .model_manager import read_lock

        try:
            manifest = read_lock(model.id)
            identity["engine_configuration"] = manifest.get("engine_options", {})
            identity["output_sample_rate"] = manifest["sample_rate"]
        except FileNotFoundError:
            pass
    return hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class ProductionService:
    def __init__(self, settings, engines=None):
        self.settings = settings
        settings.prepare()
        self.registry = Registry(settings.assets / "state/registry.sqlite3")
        seed_registry(self.registry)
        self.engines = (
            engines
            if engines is not None
            else {
                "mock": MockEngine(),
                "vieneu-nano": VieneuNanoEngine(settings),
                "vieneu-turbo": VieneuTurboEngine(settings),
                "piper": PiperEngine(settings),
            }
        )
        self.providers = {"local": LocalComputeProvider(settings)}
        self.recovery = self.recover_jobs()

    def _output(self, key):
        if not re.fullmatch(r"[a-f0-9]{32}", key):
            raise ValueError("Job ID must be a 32-character hexadecimal identifier")
        return self.settings.assets / "outputs" / key

    def _job_lock(self, key):
        self._output(key)
        return exclusive_lock(self.settings.assets / "locks/jobs" / (key + ".lock"))

    def _context(self, request, job=None, *, dispatch=True):
        voice = self.registry.voice(request.voice_id)
        model = self.registry.model(voice.model_id)
        request.validate(model, voice)
        if dispatch and request.provider not in self.providers:
            raise ValueError("Provider unavailable; no remote dispatch or paid fallback is implemented")
        if dispatch and model.engine not in self.engines:
            raise ValueError("Engine unavailable")
        key = cache_identity(request, model, voice)
        if job and job["cache_key"] and key != job["cache_key"]:
            raise ValueError("Pinned job identity changed; explicit migration/new job required")
        return model, voice, key

    def generate(
        self, request: SynthesisRequest, *, use_cache=True, job_id=None, allow_unapproved_custom=False
    ):
        model, voice, key = self._context(request)
        if voice.reference.startswith("custom-reference:"):
            from .custom_voices import validate_custom_use

            validate_custom_use(self, voice, preview=allow_unapproved_custom)
        job_id = job_id or uuid.uuid4().hex
        with self._job_lock(job_id):
            try:
                job = self.registry.job(job_id)
            except KeyError:
                preflight(self.settings, 64 * 1024**2)
                self._output(job_id).mkdir(parents=True, exist_ok=True)
                self.registry.create_job(
                    job_id,
                    request,
                    cache_key=key,
                    identity={
                        "model": model.id,
                        "revision": model.revision,
                        "runtime": model.runtime_version,
                        "voice": voice.id,
                        "reference_version": voice.version,
                    },
                )
                job = self.registry.job(job_id)
            if asdict(SynthesisRequest(**job["request"])) != asdict(request) or (
                job["cache_key"] and job["cache_key"] != key
            ):
                raise ValueError("Job ID already belongs to a different immutable request")
            result = self._existing_result(job)
            if result:
                self.registry.reconcile_success(job_id, result)
                return result
            if job["status"] != "pending":
                raise RuntimeError(f"Job is {job['status']}; use explicit retry/resume")
            return self._execute(job, request, model, voice, key, use_cache)

    def retry(self, job_id, *, use_cache=True):
        self.recover_jobs()
        with self._job_lock(job_id):
            job = self.registry.job(job_id)
            request = SynthesisRequest(**job["request"])
            model, voice, key = self._context(request, job)
            if voice.reference.startswith("custom-reference:"):
                from .custom_voices import validate_custom_use

                validate_custom_use(self, voice)
            result = self._existing_result(job)
            if result:
                return result
            if job["status"] == "succeeded":
                self.registry.interrupt_job(job_id, "Completed artifact missing or invalid")
                job = self.registry.job(job_id)
            return self._execute(job, request, model, voice, key, use_cache)

    def _cache(self, key, model=None):
        directory = self.settings.assets / "cache/audio" / key
        audio = directory / "narration.wav"
        try:
            entry = json.loads((directory / "entry.json").read_text(encoding="utf-8"))
            if sha256(audio) != entry["sha256"] or not isinstance(entry["metrics"], dict):
                return None
            self._quality(audio, model)
            return audio, entry
        except ARTIFACT_ERRORS:
            return None

    @staticmethod
    def _quality(target, model=None):
        quality = inspect_wav(target)
        expected = 24000
        if model and model.engine not in ("mock", "vieneu-nano"):
            from .model_manager import read_lock

            expected = read_lock(model.id)["sample_rate"]
        if quality["sample_rate"] != expected:
            raise ValueError("Engine returned unexpected sample rate")
        return quality

    def _execute(self, job, request, model, voice, key, use_cache):
        preflight(self.settings, 64 * 1024**2)
        self.registry.bind_job_identity(
            job["id"],
            {
                "model": model.id,
                "revision": model.revision,
                "runtime": model.runtime_version,
                "voice": voice.id,
                "reference_version": voice.version,
            },
            key,
        )
        token = uuid.uuid4().hex
        number = self.registry.claim_job(job["id"], process_identity(), token)
        output = self._output(job["id"])
        attempt = output / "attempts" / f"{number:04d}"
        started = time.perf_counter()
        try:
            attempt.mkdir(parents=True, exist_ok=False)
            write_json(attempt / "attempt.json", {"job_id": job["id"], "number": number, "token": token})
            atomic_text(output / "script.original.txt", request.text)
            atomic_text(output / "script.spoken.txt", request.text)
            target = attempt / "narration.pending.wav"
            cached = self._cache(key, model) if use_cache else None
            if cached:
                atomic_copy(cached[0], target)
                metrics = {
                    "cache_hit": True,
                    "source_generation_metrics": cached[1]["metrics"],
                    "generation_wall_seconds": 0,
                    "inference_seconds": 0,
                    "provider": request.provider,
                    "actual_cost": 0,
                    "gpu_used": False,
                }
            else:
                metrics = self.providers[request.provider].execute(
                    self.engines[model.engine], request, model, voice, target
                )
                metrics["cache_hit"] = False
            quality = self._quality(target, model)
            with target.open("r+b") as stream:
                os.fsync(stream.fileno())
            metrics.update(
                audio_seconds=quality["duration_seconds"],
                rtf=metrics["inference_seconds"] / quality["duration_seconds"],
            )
            write_json(
                attempt / "artifact.json",
                {
                    "job_id": job["id"],
                    "cache_key": key,
                    "audio_sha256": sha256(target),
                    "metrics": metrics,
                    "attempt": number,
                },
            )
            result = self._finalize(job, request, model, voice, key, target, metrics, started=started)
            self.registry.finish_job(job["id"], token, result=result)
            from .engine_catalog import EngineCatalog

            EngineCatalog(self).record_success(model, result)
            if not cached and not quality["findings"]:
                directory = self.settings.assets / "cache/audio" / key
                try:
                    with exclusive_lock(self.settings.assets / "locks/cache.lock"):
                        # Explicit regeneration creates a new job/version, not an overwrite of a valid cache.
                        if self._cache(key, model) is None:
                            atomic_copy(Path(result["audio"]), directory / "narration.wav")
                            write_json(
                                directory / "entry.json",
                                {"sha256": sha256(Path(result["audio"])), "metrics": result["metrics"]},
                            )
                except (OSError, RuntimeError):
                    pass  # Optional cache failure never invalidates production audio.
            return result
        except Exception as exc:
            self.registry.finish_job(job["id"], token, error=str(exc))
            write_json(
                output / "failure.json",
                {
                    "job_id": job["id"],
                    "attempt": number,
                    "error": str(exc),
                    "review_status": "human_review_required",
                    "automatic_retries": 0,
                    "resource_snapshot": getattr(exc, "snapshot", None),
                },
            )
            raise

    def _finalize(self, job, request, model, voice, key, source, metrics, *, started=None):
        quality = self._quality(source, model)
        output = self._output(job["id"])
        target = output / "narration.wav"
        digest = sha256(source)
        if target.exists() and sha256(target) != digest:
            quarantine = output / "quarantine" / (uuid.uuid4().hex + ".wav")
            quarantine.parent.mkdir(exist_ok=True)
            target.replace(quarantine)
        if not target.is_file():
            atomic_copy(source, target)
        self._quality(target, model)
        atomic_text(output / "script.original.txt", request.text)
        atomic_text(output / "script.spoken.txt", request.text)
        write_json(output / "quality_report.json", quality)
        write_json(
            output / "timestamps.json",
            {
                "level": "segment",
                "alignment_performed": False,
                "segments": [{"id": "0", "start": 0, "end": quality["duration_seconds"]}],
            },
        )
        metrics = dict(metrics)
        if started is not None:
            metrics["total_wall_seconds"] = time.perf_counter() - started
        manifest = {
            "schema_version": 1,
            "job_id": job["id"],
            "status": "succeeded",
            "review_status": "human_review_required",
            "model": asdict(model),
            "voice": asdict(voice),
            "provider": request.provider,
            "parameters": request.resolved_parameters(model.engine),
            **({"execution": request.execution} if request.execution is not None else {}),
            "cache_key": key,
            "audio_sha256": digest,
            "metrics": metrics,
            "artifacts": [
                "narration.wav",
                "script.original.txt",
                "script.spoken.txt",
                "quality_report.json",
                "timestamps.json",
                "manifest.json",
            ],
            "not_exported": {
                "mp3": "FFmpeg export deferred",
                "srt": "subtitle export deferred",
                "word_timestamps": "forced alignment not implemented",
            },
        }
        write_json(output / "manifest.json", manifest)
        return {
            "job_id": job["id"],
            "audio": str(target),
            "manifest": str(output / "manifest.json"),
            "quality": quality,
            "metrics": metrics,
        }

    def _existing_result(self, job):
        output = self._output(job["id"])
        try:
            request = SynthesisRequest(**job["request"])
            model, _, key = self._context(request, job, dispatch=False)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            audio = output / "narration.wav"
            if (
                manifest["job_id"] != job["id"]
                or manifest.get("execution") != request.execution
                or manifest["cache_key"] != key
                or manifest["audio_sha256"] != sha256(audio)
            ):
                return None
            quality = self._quality(audio, model)
            for script in ("script.original.txt", "script.spoken.txt"):
                if (output / script).read_text(encoding="utf-8") != request.text:
                    return None
            for artifact in manifest["artifacts"]:
                if Path(artifact).name != artifact or not (output / artifact).is_file():
                    return None
            return {
                "job_id": job["id"],
                "audio": str(audio),
                "manifest": str(output / "manifest.json"),
                "quality": quality,
                "metrics": manifest["metrics"],
            }
        except ARTIFACT_ERRORS:
            return None

    def recover_jobs(self, *, job_ids=None):
        actions = []
        snapshots = (
            self.registry.jobs() if job_ids is None else [self.registry.job(key) for key in set(job_ids)]
        )
        for snapshot in snapshots:
            if (
                snapshot["status"] == "pending"
                and snapshot.get("attempts", 0) == 0
                and snapshot["request"].get("provider", "local") != "local"
            ):
                # Prepared remote slots are not interrupted local workers or execution authorization.
                continue
            try:
                with self._job_lock(snapshot["id"]):
                    job = self.registry.job(snapshot["id"])
                    output = self._output(job["id"])
                    if job["status"] == "running":
                        owner_file = output / "attempts" / f"{job['attempts']:04d}" / "worker.owner.json"
                        try:
                            owner = json.loads(owner_file.read_text(encoding="utf-8"))
                            if owner["token"] == job["claim_token"]:
                                stop_process_tree(owner["launcher"])
                        except ARTIFACT_ERRORS:
                            pass
                    result = self._existing_result(job)
                    if result:
                        if job["status"] != "succeeded":
                            self.registry.reconcile_success(job["id"], result)
                            actions.append({"job": job["id"], "action": "reconciled", "status": "succeeded"})
                        continue
                    restored = False
                    for receipt_path in sorted(output.glob("attempts/*/artifact.json"), reverse=True):
                        try:
                            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                            request = SynthesisRequest(**job["request"])
                            model, voice, key = self._context(request, job, dispatch=False)
                            source = receipt_path.with_name("narration.pending.wav")
                            if (
                                receipt["job_id"] != job["id"]
                                or receipt["cache_key"] != key
                                or receipt["audio_sha256"] != sha256(source)
                            ):
                                continue
                            result = self._finalize(
                                job,
                                request,
                                model,
                                voice,
                                key,
                                source,
                                {**receipt["metrics"], "recovered_artifact": True},
                            )
                            self.registry.reconcile_success(job["id"], result)
                            actions.append(
                                {"job": job["id"], "action": "restored_receipt", "status": "succeeded"}
                            )
                            restored = True
                            break
                        except ARTIFACT_ERRORS:
                            continue
                    if not restored and job["status"] in ("running", "pending", "succeeded"):
                        self.registry.interrupt_job(
                            job["id"],
                            "No live claim and no validated complete artifact; explicit retry required",
                        )
                        actions.append({"job": job["id"], "action": "interrupted", "status": "interrupted"})
            except RuntimeError:
                continue  # Live executor holds the OS lock: do not steal its claim.
        return actions
