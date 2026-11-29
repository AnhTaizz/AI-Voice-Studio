"""Explicit local/manual-host batch research. Never submits jobs, installs or downloads."""

import argparse
import json
import re
import time
from pathlib import Path

import psutil

from .artifacts import write_json
from .audio import inspect_wav
from .compute import ResourceLimitError
from .contracts import SynthesisRequest
from .dotenv import reject_credentials
from .engine_catalog import runtime_fingerprint
from .engines.vieneu import VieneuNanoEngine, VieneuTurboEngine
from .model_manager import read_lock, verify_bundle
from .resources import exclusive_lock, preflight, sha256
from .workspace import fingerprint


def validate_manifest(manifest, registry):
    reject_credentials(json.dumps(manifest, ensure_ascii=False))
    if (
        set(manifest) != {"version", "backend", "voice_id", "model_revision", "runtime_version", "items"}
        or manifest["version"] != 1
    ):
        raise ValueError("Portable batch manifest v1 required")
    voice = registry.voice(manifest["voice_id"])
    model = registry.model(voice.model_id)
    if model.engine not in ("vieneu-nano", "vieneu-turbo"):
        raise ValueError("Portable study supports installed Nano/Turbo only")
    if model.revision != manifest["model_revision"] or model.runtime_version != manifest["runtime_version"]:
        raise ValueError("Portable model/runtime identity differs")
    if manifest["backend"] != "onnx-cpu":
        raise ValueError(
            "GPU_NOT_READY: pinned PyTorch/codec bundle and Linux CUDA lock have not been reviewed; no CPU/GPU substitution"
        )
    rows = manifest["items"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 80:
        raise ValueError("Portable batch needs 1..80 items")
    ids = set()
    for row in rows:
        if set(row) != {"id", "text", "parameters"} or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", row["id"]):
            raise ValueError("Unsafe portable item")
        if row["id"] in ids:
            raise ValueError("Duplicate portable item ID")
        ids.add(row["id"])
        request = SynthesisRequest(row["text"], voice.id, parameters=row["parameters"])
        request.validate(model, voice)
    reject_credentials(json.dumps(manifest, ensure_ascii=False))
    if sum(len(row["text"]) for row in rows) > 20000:
        raise ValueError("Bounded batch text budget exceeded")
    return model, voice


def completed_receipt(target, expected, sample_rate=None):
    receipt = target.with_suffix(".receipt.json")
    if not target.exists() and not receipt.exists():
        return None
    if not receipt.is_file() or not target.is_file():
        raise ValueError("Incomplete batch publication; preserve orphan audio/receipt for explicit review")
    value = json.loads(receipt.read_text(encoding="utf-8"))
    if value.get("request_sha256") != expected or value.get("audio_sha256") != sha256(target):
        raise ValueError("Batch artifact/identity mismatch; no overwrite")
    quality = inspect_wav(target)
    if sample_rate is not None and quality["sample_rate"] != sample_rate:
        raise ValueError("Batch audio sample rate differs from pinned engine")
    if abs(value.get("audio_seconds", -1) - quality["duration_seconds"]) > 1 / quality["sample_rate"]:
        raise ValueError("Batch receipt duration differs from actual audio")
    return {**value, "audio": str(target)}


def run_batch(settings, registry, manifest, run_id, *, execute=False, runner_factory=None):
    """Dry run by default. Whole-item resume; at most 3 explicit attempts per item."""
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Portable run ID must be 32 hex characters")
    model, voice = validate_manifest(manifest, registry)
    directory = verify_bundle(settings, read_lock(model.id))
    runtime_fingerprint(settings, model)  # Validate installed versions/presets; host paths are not identity.
    runtime = fingerprint(
        dict(
            dependencies=sha256(Path(__file__).parents[2] / "config/engine.lock.txt"),
            runtime_version=model.runtime_version,
            presets=read_lock(model.id)["presets_sha256"],
        )
    )
    identity = fingerprint(
        dict(
            manifest=manifest,
            runtime=runtime,
            worker=sha256(Path(__file__).with_name("engines") / "vieneu_worker.py"),
        )
    )
    root = settings.assets / "evidence/portable" / run_id
    rate = read_lock(model.id).get("sample_rate", 24000)
    with exclusive_lock(settings.assets / "locks/portable" / (run_id + ".lock")):
        pending, results, identities = [], [], {}
        for row in manifest["items"]:
            key = fingerprint(dict(run=identity, item=row))
            identities[row["id"]] = key
            target = root / (row["id"] + ".wav")
            receipt = completed_receipt(target, key, rate)
            if receipt:
                results.append(receipt)
            else:
                pending.append(dict(**row, voice=voice.name, target=str(target), request_sha256=key))
        report = dict(
            run_id=run_id,
            identity=identity,
            backend="onnx-cpu",
            remote_dispatched=False,
            remaining=len(pending),
            completed=len(results),
            reused=len(results),
            items=results,
            available_ram_bytes=psutil.virtual_memory().available,
            required_ram_bytes=model.capabilities.min_ram_mib * 1024**2,
            execute=execute,
        )
        if not execute or not pending:
            return report
        with exclusive_lock(settings.assets / "locks/local.lock"):
            preflight(settings, 128 * 1024**2)
            available = psutil.virtual_memory().available
            if available < report["required_ram_bytes"]:
                raise ResourceLimitError(available, report["required_ram_bytes"])
            state_path = root / "study.json"
            state = (
                json.loads(state_path.read_text(encoding="utf-8"))
                if state_path.is_file()
                else dict(identity=identity, attempts={})
            )
            if state["identity"] != identity:
                raise ValueError("Portable study request or runtime changed; new run ID required")
            for row in pending:
                if state["attempts"].get(row["id"], 0) >= 3:
                    raise ValueError("Portable retry limit: three explicit attempts per item")
                state["attempts"][row["id"]] = state["attempts"].get(row["id"], 0) + 1
            state.update(status="running", updated=time.time())
            write_json(state_path, state)
            lock = read_lock(model.id)
            payload = dict(
                engine=model.engine,
                operation="benchmark",
                items=pending,
                model_dir=str(directory),
                parameters={},
                threads=settings.threads,
                runtime_version=model.runtime_version,
                presets_file=lock.get("presets_file", "voices_v3_nano.json"),
                presets_sha256=lock["presets_sha256"],
                engine_options=lock.get("engine_options", {}),
            )
            engine_type = VieneuTurboEngine if model.engine == "vieneu-turbo" else VieneuNanoEngine
            engine = runner_factory(settings) if runner_factory else engine_type(settings)
            try:
                telemetry = engine.run_payload(payload, root, timeout=min(3600, 180 * len(pending)))
                # Completion is derived from every artifact, never solely a worker success flag.
                results = [
                    completed_receipt(root / (row["id"] + ".wav"), identities[row["id"]], rate)
                    for row in manifest["items"]
                ]
                if any(result is None for result in results):
                    raise ValueError("Worker returned without all validated item receipts")
                report.update(items=results, completed=len(results), remaining=0, telemetry=telemetry)
                state.update(status="succeeded", report=report)
            except BaseException:
                state.update(status="interrupted", updated=time.time())
                write_json(state_path, state)
                raise
            write_json(state_path, state)
            return report


def main():
    from .config import Settings
    from .production import ProductionService

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--execute", action="store_true", help="Explicit manual-host local execution; default is dry-run"
    )
    args = parser.parse_args()
    if args.manifest.stat().st_size > 1024**2:
        raise ValueError("Manifest too large")
    settings = Settings.from_env()
    service = ProductionService(settings)
    result = run_batch(
        settings,
        service.registry,
        json.loads(args.manifest.read_text(encoding="utf-8")),
        args.run_id,
        execute=args.execute,
    )
    # Text, credentials and source paths are not printed by the launcher.
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "run_id",
                    "backend",
                    "remote_dispatched",
                    "remaining",
                    "completed",
                    "reused",
                    "execute",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
