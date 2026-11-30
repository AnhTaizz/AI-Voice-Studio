"""Manual transport over production jobs. No upload, provider invocation or paid execution."""

import copy
import json
import os
import time
import uuid
import zipfile
from dataclasses import asdict
from pathlib import Path

from .artifacts import atomic_copy, write_json
from .contracts import SynthesisRequest
from .quality_store import QualityStore
from .remote_contract import BACKEND, read_bundle, safe_json, verify_request
from .resources import exclusive_lock, preflight, process_identity, sha256
from .text_intelligence import text_hash
from .workspace import fingerprint


def gpu_profile():
    return json.loads((Path(__file__).parents[2] / "config/gpu-profile.json").read_text(encoding="utf-8"))


def execution_for(identity):
    profile = gpu_profile()
    return dict(
        version=1,
        backend=BACKEND,
        runtime_fingerprint=fingerprint(
            dict(
                versions=profile["runtime_versions"],
                sources=profile["sdk_source_sha256"],
                adapter=sha256(Path(__file__).with_name("gpu_backend.py")),
            )
        ),
        artifact_fingerprint=fingerprint(profile["files"]),
        cohort=fingerprint(dict(identity=identity, profile=profile)),
    )


def source_identity(project):
    config = copy.deepcopy(project["configuration"])
    config["voice"].pop("favorite", None)
    return fingerprint(
        dict(
            configuration=config,
            segments=[
                {k: s.get(k) for k in ("id", "original", "spoken", "direction", "dictionary_fingerprint")}
                for s in project["segments"]
            ],
        )
    )


class RemoteExecution:
    def __init__(self, workspace, store=None):
        self.w = workspace
        self.service = workspace.service
        self.store = store or QualityStore(workspace)
        for t in self.store.list("remote_transfer"):
            if t["status"] == "importing":
                try:
                    with exclusive_lock(
                        workspace.settings.assets / "locks/remote-import" / (t["id"] + ".lock")
                    ):
                        t.update(
                            status="interrupted",
                            owner=None,
                            failure="Import process interrupted; re-import the same verified bundle",
                        )
                        self.store.put("remote_transfer", t["id"], t)
                except RuntimeError:
                    pass  # A real importer holds the lease; never disturb it.

    def get(self, key):
        value = self.store.get("remote_transfer", key)
        if verify_request(value["request"]) != value["request_sha256"]:
            raise ValueError("Transfer manifest is corrupt")
        return value

    def prepare(self, source_id, request_key, *, source_run_id=None, cohort_id=None):
        if not isinstance(request_key, str) or not 1 <= len(request_key) <= 100:
            raise ValueError("Request key required")
        key = text_hash("remote-v1:" + request_key)[:32]
        with exclusive_lock(self.w.settings.assets / "locks/remote-prepare" / (key + ".lock")):
            try:
                existing = self.get(key)
                if existing["source_project_id"] != source_id:
                    raise ValueError("Transfer key belongs to another production")
                if existing["source_fingerprint"] != source_identity(self.w.get(source_id)):
                    raise ValueError("Nguồn đã đổi; tải lại trang để chuẩn bị cohort mới")
                return existing
            except KeyError:
                pass
            with self.w.lock(source_id):
                source = self.w.get(source_id)
                if source["configuration"]["model"]["engine"] != "vieneu-turbo":
                    raise ValueError("Manual Kaggle GPU currently supports Turbo only")
                profile = gpu_profile()
                frozen_voice = source["configuration"]["voice"]
                preset_sha = next(
                    f["sha256"] for f in profile["files"] if f["name"] == "voices_v3_turbo.json"
                )
                if (
                    source["configuration"]["model"]["id"] != profile["model_id"]
                    or source["configuration"]["model"]["revision"] != profile["model_revision"]
                    or frozen_voice["version"] != preset_sha
                    or frozen_voice["reference"] != "sdk:3.8.5:voices_v3_turbo.json:" + frozen_voice["name"]
                ):
                    raise ValueError(
                        "Pinned GPU backend supports bundled preset identity only; no voice/checkpoint substitution"
                    )
                if source["configuration"].get("execution"):
                    raise ValueError("Resume the existing cohort; do not clone a remote cohort implicitly")
                execution = execution_for(
                    dict(source=source_id, key=key, configuration=source["configuration"])
                )
                if cohort_id:
                    execution["cohort"] = cohort_id
                pid = text_hash("remote-project:" + key)[:32]
                p = copy.deepcopy(source)
                p.update(
                    id=pid,
                    name=source["name"] + " · Kaggle GPU cohort",
                    exports=[],
                    status="waiting_remote",
                    source_project_id=source_id,
                    source_fingerprint=source_identity(source),
                    created_at=time.time(),
                    updated_at=time.time(),
                    archived=False,
                )
                p["configuration"].update(provider="kaggle", execution=execution)
                items = []
                for s in p["segments"]:
                    s.update(
                        status="pending",
                        job_id=text_hash(key + ":" + s["id"])[:32],
                        current=None,
                        versions=[],
                        review="UNREVIEWED",
                        error=None,
                    )
                    parameters = (
                        s["direction"]["effective"]["parameters"]
                        if s.get("direction")
                        else p["configuration"]["parameters"]
                    )
                    request = SynthesisRequest(
                        s["spoken"],
                        p["configuration"]["voice"]["id"],
                        language=p["language"],
                        provider="kaggle",
                        parameters=parameters,
                        execution=execution,
                    )
                    model, voice, cache = self.service._context(request, dispatch=False)
                    item = dict(
                        production_id=pid,
                        segment_id=s["id"],
                        job_id=s["job_id"],
                        original=s["original"],
                        original_text_hash=text_hash(s["original"]),
                        spoken=s["spoken"],
                        spoken_text_hash=text_hash(s["spoken"]),
                        request=asdict(request),
                        cache_key=cache,
                        model=asdict(model),
                        voice=asdict(voice),
                        direction=s.get("direction"),
                        dictionary_fingerprint=s["dictionary_fingerprint"],
                    )
                    item["voice"].pop("favorite", None)
                    item["input_sha256"] = fingerprint(item)
                    items.append(item)
                if len(items) > 80:
                    raise ValueError("Maximum 80 segments per transfer")
                manifest = dict(
                    version=1,
                    transfer_id=key,
                    provider="kaggle",
                    execution=execution,
                    items=items,
                    resources=dict(
                        min_ram_mib=4096,
                        min_free_vram_mib=3072,
                        timeout_seconds=1800,
                        max_attempts=3,
                        max_output_bytes=256 * 1024**2,
                    ),
                    compatibility=gpu_profile()["compatibility"],
                )
                safe_json(manifest)
                preflight(self.w.settings, 32 * 1024**2)
                # Reserve identities durably before any external work. They are pending, never RUNNING.
                self.w.save(p)
                for item in items:
                    try:
                        job = self.service.registry.job(item["job_id"])
                        if asdict(SynthesisRequest(**job["request"])) != item["request"]:
                            raise ValueError("Reserved remote job identity changed")
                    except KeyError:
                        self.service.registry.create_job(
                            item["job_id"],
                            SynthesisRequest(**item["request"]),
                            identity=dict(execution=execution),
                            cache_key=item["cache_key"],
                        )
                transfer = dict(
                    id=key,
                    source_project_id=source_id,
                    project_id=pid,
                    source_run_id=source_run_id,
                    created=time.time(),
                    status="prepared_local",
                    progress=dict(total=len(items), imported=0),
                    transfer_progress="local package prepared; nothing uploaded",
                    request=manifest,
                    request_sha256=fingerprint(manifest),
                    failure=None,
                    readiness="EXPERIMENTAL_NO_GPU_EXECUTION_EVIDENCE",
                )
                root = self.w.settings.assets / "transfers" / key
                write_json(root / "request.json", manifest)
                self.store.put("remote_transfer", key, transfer)
                return transfer

    def package(self, key):
        t = self.get(key)
        root = self.w.settings.assets / "transfers" / key
        target = root / "input.zip"
        preflight(self.w.settings, 4 * 1024**2)
        temporary = root / (uuid.uuid4().hex + ".zip.part")
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("request.json", safe_json(t["request"]))
            z.writestr("request.sha256", t["request_sha256"])
        temporary.replace(target)
        return target

    def import_result(self, key, bundle, *, verified_execution=None):
        import_started = time.perf_counter()
        with exclusive_lock(self.w.settings.assets / "locks/remote-import" / (key + ".lock")):
            transfer = self.get(key)
            self.service.recover_jobs(job_ids=[item["job_id"] for item in transfer["request"]["items"]])
            if verified_execution is not None:
                safe_json(verified_execution)
                if (
                    set(verified_execution) != {"request_sha256", "slug", "version", "peak_worker_rss_bytes"}
                    or verified_execution["request_sha256"] != transfer["request_sha256"]
                    or type(verified_execution["version"]) is not int
                    or verified_execution["version"] < 1
                    or type(verified_execution["peak_worker_rss_bytes"]) is not int
                    or verified_execution["peak_worker_rss_bytes"] <= 0
                ):
                    raise ValueError("Verified Kaggle execution receipt invalid")
            result = read_bundle(bundle)
            if (
                result["transfer_id"] != key
                or result["request_sha256"] != transfer["request_sha256"]
                or result["execution"] != transfer["request"]["execution"]
            ):
                raise ValueError("Remote result is for a different request/cohort")
            runtime = result["runtime"]
            if (
                not isinstance(runtime, dict)
                or runtime.get("backend") != BACKEND
                or runtime.get("versions") != gpu_profile()["runtime_versions"]
                or not runtime.get("cuda_device")
            ):
                raise ValueError("Remote runtime/GPU identity mismatch")
            expected = {i["job_id"]: i for i in transfer["request"]["items"]}
            # Stage and validate ALL supplied outputs before mutating a production/job.
            root = self.w.settings.assets / "transfers" / key / "staging" / sha256(Path(bundle))
            preflight(self.w.settings, Path(bundle).stat().st_size * 4 + 64 * 1024**2)
            with zipfile.ZipFile(bundle) as archive:
                for row in result["items"]:
                    item = expected.get(row["job_id"])
                    if item is None or item["input_sha256"] != row["input_sha256"]:
                        raise ValueError("Unknown or changed remote item")
                    target = root / (row["job_id"] + ".wav")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    temporary = target.with_suffix(".part")
                    with archive.open("audio/" + row["job_id"] + ".wav") as src, temporary.open("wb") as dst:
                        while chunk := src.read(1024**2):
                            dst.write(chunk)
                        dst.flush()
                        os.fsync(dst.fileno())
                    temporary.replace(target)
                    if sha256(target) != row["audio_sha256"]:
                        raise ValueError("Remote audio checksum mismatch")
                    model = self.service.registry.model(item["model"]["id"])
                    q = self.service._quality(target, model)
                    if abs(q["duration_seconds"] - row["metrics"]["audio_seconds"]) > 1 / q["sample_rate"]:
                        raise ValueError("Remote duration metadata differs from WAV")
                    if "near_silent_audio" in q["findings"]:
                        raise ValueError("Near-silent remote output requires explicit review, not completion")
            with self.w.lock(transfer["project_id"]):
                p = self.w.get(transfer["project_id"])
                # Refuse stale edits/config/directions before publishing any item.
                for row in result["items"]:
                    item = expected[row["job_id"]]
                    s = next(s for s in p["segments"] if s["id"] == item["segment_id"])
                    if (
                        s["original"] != item["original"]
                        or s["spoken"] != item["spoken"]
                        or s.get("direction") != item["direction"]
                        or p["configuration"].get("execution") != result["execution"]
                    ):
                        raise ValueError(
                            "Production changed after remote preparation; preserve result and create a new cohort"
                        )
                    prior_audio = self.service._output(item["job_id"]) / "narration.wav"
                    if prior_audio.exists() and sha256(prior_audio) != row["audio_sha256"]:
                        raise ValueError("Existing audio differs; preserve it and create a new cohort")
                transfer.update(
                    status="importing",
                    owner=process_identity(),
                    transfer_progress="validated; committing production artifacts",
                    failure=None,
                )
                self.store.put("remote_transfer", key, transfer)
                for row in result["items"]:
                    item = expected[row["job_id"]]
                    s = next(s for s in p["segments"] if s["id"] == item["segment_id"])
                    with self.service._job_lock(item["job_id"]):
                        request = SynthesisRequest(**item["request"])
                        job = self.service.registry.job(item["job_id"])
                        existing = self.service._existing_result(job)
                        if existing:
                            if sha256(Path(existing["audio"])) != row["audio_sha256"]:
                                raise ValueError("Duplicate completion conflicts with committed audio")
                            self.service.registry.reconcile_success(job["id"], existing)
                            committed = existing
                        else:
                            prior_audio = self.service._output(job["id"]) / "narration.wav"
                            if prior_audio.exists() and sha256(prior_audio) != row["audio_sha256"]:
                                raise ValueError(
                                    "Existing audio differs; preserve it and create a new cohort"
                                )
                            if job["status"] == "succeeded":
                                self.service.registry.interrupt_job(
                                    job["id"], "Explicit re-import of matching audio with invalid metadata"
                                )
                            model, voice, cache = self.service._context(request, job, dispatch=False)
                            if cache != item["cache_key"]:
                                raise ValueError("Remote model/voice/runtime identity changed")
                            token = uuid.uuid4().hex
                            number = self.service.registry.claim_job(job["id"], process_identity(), token)
                            output = self.service._output(job["id"])
                            attempt = output / "attempts" / f"{number:04d}"
                            attempt.mkdir(parents=True, exist_ok=True)
                            target = attempt / "narration.pending.wav"
                            atomic_copy(root / (job["id"] + ".wav"), target)
                            metrics = dict(
                                **row["metrics"],
                                engine=model.engine,
                                backend=BACKEND,
                                provider="kaggle",
                                execution=request.execution,
                                runtime=result["runtime"],
                                cache_hit=False,
                                evidence="owner_imported_gpu_bundle; not independently observed",
                                automatic_retries=0,
                                rtf=row["metrics"]["inference_seconds"] / row["metrics"]["audio_seconds"],
                                transfer_import_seconds=time.perf_counter() - import_started,
                                load_seconds=max(
                                    0, row["metrics"]["wall_seconds"] - row["metrics"]["inference_seconds"]
                                ),
                                transfer_bytes=Path(bundle).stat().st_size,
                            )
                            if verified_execution is not None:
                                metrics.update(
                                    evidence="authenticated_private_kaggle_session; CUDA proof and artifact integrity verified",
                                    kaggle_notebook=verified_execution["slug"],
                                    kaggle_version=verified_execution["version"],
                                    peak_worker_rss_bytes=verified_execution["peak_worker_rss_bytes"],
                                    worker_os_peak_rss_bytes=verified_execution["peak_worker_rss_bytes"],
                                )
                            write_json(
                                attempt / "artifact.json",
                                dict(
                                    job_id=job["id"],
                                    cache_key=cache,
                                    audio_sha256=row["audio_sha256"],
                                    metrics=metrics,
                                    attempt=number,
                                ),
                            )
                            committed = self.service._finalize(
                                job, request, model, voice, cache, target, metrics
                            )
                            self.service.registry.finish_job(job["id"], token, result=committed)
                        self.w.commit_segment(s, committed, self.service.registry.job(item["job_id"]))
                        self.w.save(p)
                        transfer["progress"]["imported"] = sum(self.w.valid(x) for x in p["segments"])
                        # Overall preflight above reserves the bounded manifest/output growth.
                        with self.w.connect() as db:
                            db.execute(
                                "UPDATE studio_quality_state SET payload=? WHERE key=?",
                                (safe_json(transfer), "remote_transfer:" + key),
                            )
                complete = all(self.w.valid(s) for s in p["segments"])
                p["status"] = "succeeded" if complete else "waiting_remote"
                self.w.save(p)
            transfer.update(
                status="completed" if complete else "partial",
                progress=dict(total=len(expected), imported=sum(self.w.valid(s) for s in p["segments"])),
                transfer_progress="local import complete",
                result_sha256=sha256(Path(bundle)),
                benchmark=result["benchmark"],
                readiness="EXPERIMENTAL_OWNER_IMPORTED_EVIDENCE",
                owner=None,
                import_wall_seconds=time.perf_counter() - import_started,
            )
            return self.store.put("remote_transfer", key, transfer)
