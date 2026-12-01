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
    return dict(
        status="BLOCKED_BACKEND" if missing else "ASSETS_VERIFIED_NEEDS_REFERENCE_SMOKE",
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
        if psutil.virtual_memory().available < 3 * 1024**3:
            raise MemoryError("Insufficient available RAM: reference enrollment requires 3 GiB available")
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
        metrics=value.get("metrics", {}),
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
