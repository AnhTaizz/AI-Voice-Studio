"""Offline, pinned reference enrollment. No downloads, preset rewrites or pickle."""

import json
import math
from pathlib import Path

import psutil

from .artifacts import write_json
from .engine_catalog import runtime_fingerprint, runtime_packages
from .model_manager import read_lock, verify_bundle
from .resources import preflight, sha256

CONFIG = Path(__file__).with_name("data") / "custom-reference.lock.json"


def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def asset_lock():
    """Explicit installer allowlist; never called from status or inference."""
    lock = config()
    base = read_lock("vieneu-turbo-fp32")
    if (
        lock.get("version") != 1
        or lock["base_revision"] != base["revision"]
        or lock["runtime_version"] != base["runtime_version"]
    ):
        raise ValueError("Reference assets differ from pinned SDK/base model")
    expected = {
        "speaker_encoder.onnx",
        "denoiser.onnx",
        "codec/moss_audio_tokenizer_encode.onnx",
        "codec/moss_audio_tokenizer_encode.data",
    }
    if {row["name"] for row in lock["files"]} != expected or len(lock["files"]) != 4:
        raise ValueError("Unexpected reference enrollment asset scope")
    codec = next(f for f in base["files"] if f["name"].startswith("codec/"))
    for row in lock["files"]:
        source, revision = (
            (codec["source"], codec["revision"])
            if row["name"].startswith("codec/")
            else (base["source"], base["revision"])
        )
        if (row["source"], row["revision"]) != (source, revision):
            raise ValueError("Unreviewed enrollment source/revision")
    files = [dict(row, remote=row["name"].removeprefix("codec/")) for row in lock["files"]]
    return dict(
        id="vieneu-turbo-reference-assets",
        source=base["source"],
        revision=base["revision"],
        runtime_version=base["runtime_version"],
        files=files,
        purpose="reference-enrollment-only",
    )


def install_reference_assets(settings):
    from .model_manager import install_bundle

    return install_bundle(settings, lock=asset_lock())


def status(settings):
    lock = config()
    root = settings.assets / "models/vieneu-turbo-reference-assets" / lock["base_revision"]
    missing = [
        v["name"]
        for v in lock["files"]
        if not (root / v["name"]).is_file()
        or (root / v["name"]).stat().st_size != v["bytes"]
        or sha256(root / v["name"]) != v["sha256"]
    ]
    available = psutil.virtual_memory().available
    return dict(
        status="BLOCKED_BACKEND"
        if missing
        else "BLOCKED_RESOURCE"
        if available < 3 * 1024**3
        else "ASSETS_VERIFIED_NEEDS_REFERENCE_SMOKE",
        assets_status="MISSING_OR_CORRUPT" if missing else "VERIFIED",
        available_ram_bytes=available,
        enrollment_required_ram_bytes=3 * 1024**3,
        synthesis_required_ram_bytes=2 * 1024**3,
        cpu_onnx=True,
        gpu_custom_reference_integrated=False,
        missing=missing,
        automatic_download=False,
        required_bytes=sum(v["bytes"] for v in lock["files"]),
    )


def validate_codes(value):
    embedding, codes = value.get("speaker_emb"), value.get("codes")
    if (
        not isinstance(embedding, list)
        or len(embedding) != 192
        or any(type(x) not in (float, int) or not math.isfinite(x) or abs(x) > 1000 for x in embedding)
    ):
        raise ValueError("Invalid 192-dimensional speaker embedding")
    if (
        not isinstance(codes, list)
        or not 1 <= len(codes) <= 100
        or any(
            not isinstance(row, list)
            or len(row) != 16
            or any(type(x) is not int or not 0 <= x < 1024 for x in row)
            for row in codes
        )
    ):
        raise ValueError("Invalid bounded Turbo reference code tensor")
    return value


def enroll_reference(service, source, row):
    from .custom_voices import BASE_MODEL, digest
    from .engines.vieneu import VieneuTurboEngine

    lock = config()
    model = service.registry.model(BASE_MODEL)
    runtime = runtime_fingerprint(service.settings, model)
    subject = dict(
        reference_sha256=row["audio_sha256"],
        reference_version=row["reference_version"],
        voice_id=row["voice_id"],
        model_revision=model.revision,
        runtime_fingerprint=runtime,
        enrollment_config_sha256=sha256(CONFIG),
    )
    target = source.with_name("enrollment.json")
    if target.exists():
        value = json.loads(target.read_text(encoding="utf-8"))
        if value.get("subject") != subject:
            raise ValueError("Cached reference identity/runtime changed; create a new reference version")
        validate_codes(value)
        if value.get("sha256") != digest({k: v for k, v in value.items() if k != "sha256"}):
            raise ValueError("Cached reference checksum changed")
        return dict(**value, cache_reused=True)
    available = status(service.settings)
    if available["missing"]:
        raise ValueError(
            "BLOCKED_BACKEND: missing pinned reference enrollment assets: " + ", ".join(available["missing"])
        )
    packages = runtime_packages(service.settings.engine_python)
    for name, checksum in lock["sdk_sources"].items():
        if sha256(packages / name) != checksum:
            raise ValueError("Pinned enrollment SDK source changed")
    directory = verify_bundle(service.settings, read_lock(BASE_MODEL))
    root = service.settings.assets / "models/vieneu-turbo-reference-assets" / lock["base_revision"]
    from .resources import exclusive_lock

    with exclusive_lock(service.settings.assets / "locks/local.lock"):
        preflight(service.settings, 4 * 1024**2)
        available_ram = psutil.virtual_memory().available
        if available_ram < 3 * 1024**3:
            error = MemoryError(
                f"BLOCKED_RESOURCE: reference enrollment requires {3 * 1024**3} bytes available RAM; "
                f"actual {available_ram}; guard unchanged"
            )
            error.snapshot = dict(
                stage="reference_enrollment",
                status="BLOCKED_RESOURCE",
                available_ram_bytes=available_ram,
                required_ram_bytes=3 * 1024**3,
            )
            raise error
        payload = dict(
            engine="vieneu-turbo",
            operation="enroll-reference",
            model_dir=str(directory),
            addon_dir=str(root),
            reference=str(source),
            reference_sha256=row["audio_sha256"],
            threads=service.settings.threads,
            runtime_version=model.runtime_version,
            presets_file=read_lock(BASE_MODEL)["presets_file"],
            presets_sha256=read_lock(BASE_MODEL)["presets_sha256"],
            enrollment_lock=lock,
        )
        value = VieneuTurboEngine(service.settings).run_payload(payload, source.parent / "enrollment-worker")
    validate_codes(value)
    value = dict(
        subject=subject,
        speaker_emb=value["speaker_emb"],
        codes=value["codes"],
        metrics={
            **value.get("metrics", {}),
            "peak_worker_rss_bytes": value.get("peak_worker_rss_bytes"),
            "worker_wall_seconds": value.get("worker_wall_seconds"),
        },
        safe_format="json-numeric-no-pickle",
    )
    value["sha256"] = digest(value)
    write_json(target, value)
    return dict(**value, cache_reused=False)


def load_voice_reference(settings, voice):
    from .custom_voices import digest

    prefix, path, expected = voice.reference.split(":", 2)
    root = settings.assets.resolve()
    file = (root / path).resolve()
    if (
        prefix != "custom-reference"
        or not file.is_relative_to(root / "voices")
        or file.stat().st_size > 256 * 1024
    ):
        raise ValueError("Invalid custom reference artifact")
    value = json.loads(file.read_text(encoding="utf-8"))
    validate_codes(value)
    if value["sha256"] != expected or digest({k: v for k, v in value.items() if k != "sha256"}) != expected:
        raise ValueError("Custom embedding/codes checksum changed")
    if (
        value["subject"]["reference_sha256"] != voice.version
        or value["subject"]["model_revision"] != voice.model_revision
        or value["subject"]["voice_id"] != voice.speaker_identity
    ):
        raise ValueError("Custom embedding/codes identity mismatch")
    return dict(
        speaker_emb=value["speaker_emb"],
        codes=value["codes"],
        reference_version=value["subject"]["reference_version"],
        sha256=expected,
    )


def render_preview_batch(service, voice, texts):
    """At most four explicit previews, one short-lived existing SDK worker, ordinary jobs."""
    import time
    import uuid
    from contextlib import ExitStack

    from .artifacts import atomic_text
    from .compute import ResourceLimitError
    from .contracts import SynthesisRequest
    from .custom_voices import validate_custom_use
    from .engines.vieneu import VieneuTurboEngine
    from .resources import exclusive_lock, process_identity

    if not isinstance(texts, list) or not 1 <= len(texts) <= 4 or len(set(texts)) != len(texts):
        raise ValueError("Choose one to four distinct preview texts")
    validate_custom_use(service, voice, preview=True)
    model = service.registry.model(voice.model_id)
    requests = [SynthesisRequest(t, voice.id, language=voice.language) for t in texts]
    for request in requests:
        request.validate(model, voice)
    if model.engine != "vieneu-turbo":
        raise ValueError("Preview batching supports only the pinned local Turbo adapter")
    directory = verify_bundle(service.settings, read_lock(voice.model_id))
    lock = read_lock(voice.model_id)
    reference = load_voice_reference(service.settings, voice)
    fingerprint = runtime_fingerprint(service.settings, model)
    batch_id = uuid.uuid4().hex
    folder = (
        service.settings.assets / "voices" / voice.speaker_identity / "evaluations" / ("batch-" + batch_id)
    )
    prepared, completed, errors = [], [], []
    started = time.perf_counter()
    with ExitStack() as leases:
        leases.enter_context(exclusive_lock(service.settings.assets / "locks/local.lock"))
        preflight(service.settings, len(texts) * 64 * 1024**2)
        available = psutil.virtual_memory().available
        required = model.capabilities.min_ram_mib * 1024**2
        if available < required:
            raise ResourceLimitError(available, required)
        for request in requests:
            _, _, key = service._context(request)
            job_id, token = uuid.uuid4().hex, uuid.uuid4().hex
            leases.enter_context(service._job_lock(job_id))
            service.registry.create_job(
                job_id,
                request,
                identity=dict(
                    model=model.id,
                    revision=model.revision,
                    runtime=model.runtime_version,
                    voice=voice.id,
                    reference_version=voice.version,
                ),
                cache_key=key,
            )
            number = service.registry.claim_job(job_id, process_identity(), token)
            attempt = service._output(job_id) / "attempts" / f"{number:04d}"
            attempt.mkdir(parents=True)
            atomic_text(service._output(job_id) / "script.original.txt", request.text)
            atomic_text(service._output(job_id) / "script.spoken.txt", request.text)
            prepared.append(
                dict(
                    id=job_id,
                    request=request,
                    token=token,
                    cache_key=key,
                    attempt=number,
                    target=attempt / "narration.pending.wav",
                )
            )
        failure = None
        try:
            payload = dict(
                operation="benchmark",
                engine="vieneu-turbo",
                voice=voice.name,
                custom_reference=reference,
                model_dir=str(directory),
                threads=service.settings.threads,
                runtime_version=model.runtime_version,
                presets_file=lock["presets_file"],
                presets_sha256=lock["presets_sha256"],
                engine_options=lock["engine_options"],
                items=[
                    dict(
                        id=p["id"],
                        text=p["request"].text,
                        voice=voice.name,
                        parameters={},
                        target=str(p["target"]),
                        request_sha256=p["cache_key"],
                        production_receipt=dict(
                            job_id=p["id"], cache_key=p["cache_key"], attempt=p["attempt"]
                        ),
                    )
                    for p in prepared
                ],
            )
            session = VieneuTurboEngine(service.settings).run_payload(
                payload, folder, timeout=180 * len(texts)
            )
        except Exception as exc:
            failure, session = exc, {}
        for item in prepared:
            try:
                path = item["target"].with_suffix(".receipt.json")
                value = json.loads(path.read_text(encoding="utf-8"))
                if (
                    value["id"] != item["id"]
                    or value["request_sha256"] != item["cache_key"]
                    or sha256(item["target"]) != value["audio_sha256"]
                ):
                    raise ValueError("Preview batch receipt identity/checksum changed")
                metrics = dict(
                    engine="vieneu-turbo",
                    runtime_version=model.runtime_version,
                    runtime_fingerprint=fingerprint,
                    engine_configuration=lock["engine_options"],
                    provider="local",
                    gpu_used=False,
                    cache_hit=False,
                    backend="onnx-cpu",
                    model_vram_mib=0,
                    model_loads_in_batch=1,
                    batch_id=batch_id,
                    inference_seconds=value["inference_seconds"],
                    load_seconds=value["load_seconds"],
                    audio_seconds=value["audio_seconds"],
                    rtf=value["rtf"],
                    peak_worker_rss_bytes=session.get("peak_worker_rss_bytes"),
                    worker_os_peak_rss_bytes=value["worker_os_peak_rss_bytes_so_far"],
                    actual_cost=0,
                )
                result = service._finalize(
                    service.registry.job(item["id"]),
                    item["request"],
                    model,
                    voice,
                    item["cache_key"],
                    item["target"],
                    metrics,
                )
                service.registry.finish_job(item["id"], item["token"], result=result)
                completed.append(dict(text=item["request"].text, result=result))
                from .engine_catalog import EngineCatalog

                EngineCatalog(service).record_success(model, result)
            except Exception as exc:
                message = str(failure or exc)
                service.registry.finish_job(item["id"], item["token"], error=message)
                errors.append(dict(job_id=item["id"], error=message))
    if not completed:
        raise failure or ValueError("No valid preview WAV completed; inspect batch receipts")
    return dict(
        items=completed,
        failed=errors,
        model_loads=1,
        status="partial" if errors else "completed",
        elapsed_seconds=time.perf_counter() - started,
        session=session,
    )
