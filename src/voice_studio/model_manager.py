import json
import os
import re
import urllib.request
from dataclasses import asdict
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from .artifacts import write_json
from .config import Settings
from .contracts import Capabilities, Model, Voice
from .registry import Registry
from .resources import exclusive_lock, preflight, process_alive, process_identity, sha256

LOCK_PATH = Path(__file__).with_name("data") / "model.lock.json"


def read_lock(model_id=None):
    if model_id == "vieneu-turbo-reference-v1":
        lock = read_lock("vieneu-turbo-fp32")
        lock["id"] = model_id
        lock["asset_model_id"] = "vieneu-turbo-fp32"
        lock["capabilities"]["voice_cloning"] = True
        lock["engine_options"]["adapter_version"] = "custom-reference-v1"
        lock["voices"] = []
        return lock
    path = (
        LOCK_PATH if model_id in (None, "vieneu-nano") else LOCK_PATH.parent / "models" / (model_id + ".json")
    )
    if model_id is not None and not re.fullmatch(r"[\w-]+", model_id):
        raise ValueError("Invalid model ID")
    lock = json.loads(path.read_text(encoding="utf-8"))
    validate_lock(lock)
    return lock


def safe_relative(name):
    path = PurePosixPath(name)
    return (
        bool(name)
        and not path.is_absolute()
        and "\\" not in name
        and ":" not in name
        and all(p not in (".", "..", "") for p in name.split("/"))
    )


def validate_lock(lock):
    if not re.fullmatch(r"[\w-]+", lock["id"]) or not re.fullmatch(r"[a-f0-9]{40}", lock["revision"]):
        raise ValueError("Model ID/revision must be safe and pinned")
    if not lock["files"] or len({f["name"] for f in lock["files"]}) != len(lock["files"]):
        raise ValueError("Required files must be nonempty and unique")
    for file in lock["files"]:
        if (
            not safe_relative(file["name"])
            or not safe_relative(file.get("remote", file["name"]))
            or file["bytes"] < 0
            or not re.fullmatch(r"[a-f0-9]{64}", file["sha256"])
        ):
            raise ValueError("Invalid required-file specification")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", file.get("source", lock["source"])) or not re.fullmatch(
            r"[a-f0-9]{40}", file.get("revision", lock["revision"])
        ):
            raise ValueError("Every artifact source must be a pinned repository revision")


def bundle_dir(settings, lock=None):
    lock = lock or read_lock()
    return settings.assets / "models" / lock["id"] / lock["revision"]


def _valid(path, spec):
    return path.is_file() and path.stat().st_size == spec["bytes"] and sha256(path) == spec["sha256"]


def _identity(lock):
    return {key: lock[key] for key in ("id", "source", "revision", "runtime_version", "files")}


def _state_path(settings, lock):
    return settings.assets / "state" / f"model-{lock['id']}-{lock['revision']}.json"


def _read_json(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _install_active(settings):
    try:
        with exclusive_lock(settings.assets / "locks/model-install.lock"):
            return False
    except RuntimeError:
        return True


def model_status(settings, lock=None):
    lock = lock or read_lock()
    if lock.get("id") == "vieneu-turbo-reference-v1":
        return model_status(settings, read_lock("vieneu-turbo-fp32"))
    validate_lock(lock)
    directory = bundle_dir(settings, lock)
    files = []
    for spec in lock["files"]:
        path = directory / spec["name"]
        state = "VALID" if _valid(path, spec) else ("CORRUPTED" if path.exists() else "MISSING")
        partial = path.with_name(path.name + ".part")
        files.append(
            {
                "name": spec["name"],
                "state": state,
                "partial_bytes": partial.stat().st_size if partial.is_file() else 0,
            }
        )
    receipt = _read_json(directory / "installation.json")
    receipt_valid = all(receipt.get(key) == value for key, value in _identity(lock).items())
    persisted = _read_json(_state_path(settings, lock))
    valid = all(file["state"] == "VALID" for file in files)
    if valid and receipt_valid:
        state = "READY"
    elif (
        persisted.get("status") == "DOWNLOADING"
        and process_alive(persisted.get("owner"))
        and _install_active(settings)
    ):
        state = "DOWNLOADING"
    elif any(file["state"] == "CORRUPTED" for file in files) or valid:
        state = "CORRUPTED"
    elif persisted.get("status") in ("FAILED", "DOWNLOADING"):
        state = "FAILED"
    elif any(file["state"] == "VALID" or file["partial_bytes"] for file in files):
        state = "CORRUPTED"
    else:
        state = "NOT_INSTALLED"
    return {
        "id": lock["id"],
        "revision": lock["revision"],
        "status": state,
        "files": files,
        "revision_receipt_valid": receipt_valid,
        "error": persisted.get("error"),
        "resume_available": any(file["partial_bytes"] for file in files),
    }


def verify_bundle(settings, lock=None):
    lock = lock or read_lock()
    if lock.get("id") == "vieneu-turbo-reference-v1":
        return verify_bundle(settings, read_lock("vieneu-turbo-fp32"))
    status = model_status(settings, lock)
    if status["status"] != "READY":
        raise ValueError(
            f"Missing or corrupt model artifact/revision ({status['status']}); run install-model"
        )
    return bundle_dir(settings, lock)


def _partial_offset(path, spec, url):
    partial = path.with_name(path.name + ".part")
    meta = _read_json(path.with_name(path.name + ".part.json"))
    expected = {"url": url, "bytes": spec["bytes"], "sha256": spec["sha256"]}
    if partial.is_file() and all(meta.get(k) == v for k, v in expected.items()):
        size = partial.stat().st_size
        if 0 <= size <= spec["bytes"]:
            return size, meta
    return 0, expected


def _download(path, spec, url, opener):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    sidecar = path.with_name(path.name + ".part.json")
    offset, meta = _partial_offset(path, spec, url)
    if offset == spec["bytes"] and _valid(partial, spec):
        partial.replace(path)
        sidecar.unlink(missing_ok=True)
        return {"name": path.name, "downloaded_bytes": 0, "resumed_bytes": offset}
    if offset == spec["bytes"]:
        offset = 0  # A complete-but-corrupt partial must never be reused.
    headers = {"User-Agent": "AI-Voice-Studio/0.1"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
        validator = meta.get("etag") or meta.get("last_modified")
        if validator:
            headers["If-Range"] = validator
    request = urllib.request.Request(url, headers=headers)
    downloaded = 0
    with opener(request, timeout=60) as remote:
        code = remote.status
        if code == 206:
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", remote.headers.get("Content-Range", ""))
            if (
                not match
                or int(match[1]) != offset
                or int(match[3]) != spec["bytes"]
                or int(match[2]) < offset
                or int(match[2]) >= spec["bytes"]
            ):
                raise ValueError("Invalid Content-Range; refusing to append")
        elif code == 200:
            offset = 0  # Range ignored/validator changed: restart this file, never append a full response.
        else:
            raise ValueError(f"Unsupported download response: {code}")
        etag = remote.headers.get("ETag")
        meta = {
            "url": url,
            "bytes": spec["bytes"],
            "sha256": spec["sha256"],
            "etag": etag if etag and not etag.startswith("W/") else None,
            "last_modified": remote.headers.get("Last-Modified"),
        }
        write_json(sidecar, meta)
        with partial.open("ab" if offset else "wb") as output:
            try:
                while True:
                    chunk = remote.read(65536)
                    if not chunk:
                        break
                    if offset + downloaded + len(chunk) > spec["bytes"]:
                        raise ValueError("Download exceeded reviewed size")
                    output.write(chunk)
                    downloaded += len(chunk)
            finally:
                output.flush()
                os.fsync(output.fileno())
    if not _valid(partial, spec):
        raise ValueError(f"Incomplete or checksum-mismatched download: {path.name}")
    partial.replace(path)
    sidecar.unlink(missing_ok=True)
    return {"name": path.name, "downloaded_bytes": downloaded, "resumed_bytes": offset}


def install_bundle(settings: Settings, *, lock=None, opener=None):
    """Explicit bounded download of the reviewed immutable allowlist; no snapshot download."""
    lock = lock or read_lock()
    validate_lock(lock)
    opener = opener or urllib.request.urlopen
    directory = bundle_dir(settings, lock)
    with (
        exclusive_lock(settings.assets / "locks/local.lock"),
        exclusive_lock(settings.assets / "locks/model-install.lock"),
    ):
        needed = [f for f in lock["files"] if not _valid(directory / f["name"], f)]
        receipt = _read_json(directory / "installation.json")
        if not needed and all(receipt.get(key) == value for key, value in _identity(lock).items()):
            return directory  # Already valid: no network, no timestamp churn, no install-state rewrite.
        urls = {
            f[
                "name"
            ]: f"https://huggingface.co/{f.get('source', lock['source'])}/resolve/{f.get('revision', lock['revision'])}/{quote(f.get('remote', f['name']))}"
            for f in needed
        }
        remaining = sum(
            f["bytes"] - _partial_offset(directory / f["name"], f, urls[f["name"]])[0] for f in needed
        )
        preflight(settings, remaining)
        directory.mkdir(parents=True, exist_ok=True)
        state_path = _state_path(settings, lock)
        state = {"status": "DOWNLOADING", "owner": process_identity(), "revision": lock["revision"]}
        write_json(state_path, state)
        try:
            transfers = [
                _download(directory / file["name"], file, urls[file["name"]], opener) for file in needed
            ]
            receipt = directory / "installation.json"
            if _read_json(receipt) != lock:
                write_json(receipt, lock)
            write_json(
                state_path,
                {
                    "status": "READY",
                    "transfers": transfers,
                    "downloaded_bytes": sum(t["downloaded_bytes"] for t in transfers),
                },
            )
            verify_bundle(settings, lock)
        except Exception as exc:
            write_json(state_path, {**state, "status": "FAILED", "error": str(exc)})
            raise
    return directory


def seed_registry(registry: Registry):
    lock = read_lock()
    registry.add_model(
        Model(
            lock["id"],
            "vieneu-nano",
            lock["revision"],
            lock["source"],
            Capabilities(
                ("vi",),
                ("cpu",),
                0,
                768,
                False,
                False,
                False,
                True,
                False,
                600,
                ("wav",),
                "Apache-2.0",
                "Apache-2.0",
                "Upstream asserts consent for bundled presets; see pinned card",
                "Internal corpus provenance not publicly disclosed",
            ),
            lock["runtime_version"],
        )
    )
    for preset in lock["voices"]:
        registry.add_voice(
            Voice(
                preset["id"],
                preset["name"],
                f"upstream-preset:{preset['name']}",
                preset["style"],
                lock["id"],
                lock["revision"],
                f"sdk:{lock['runtime_version']}:voices_v3_nano.json:{preset['name']}",
                lock["presets_sha256"],
            )
        )
    registry.add_model(
        Model(
            "mock-v1",
            "mock",
            "1",
            "builtin:test-tone",
            Capabilities(
                ("vi", "en"),
                ("cpu",),
                0,
                0,
                False,
                False,
                False,
                False,
                False,
                600,
                ("wav",),
                "Project-local",
                "No weights",
                "Synthetic test tone; not a human voice",
                "No training data",
            ),
            "1",
        )
    )
    registry.add_voice(
        Voice(
            "mock-tone",
            "Mock tone (test only, no speech)",
            "synthetic-tone",
            "test",
            "mock-v1",
            "1",
            "builtin:sine-440hz",
            "1",
        )
    )


def registry_summary(registry):
    return [asdict(voice) for voice in registry.voices()]


def register_model(registry, lock):
    validate_lock(lock)
    if lock["id"] == "vieneu-nano":
        if lock != read_lock():
            raise ValueError("Legacy Nano manifest changed; explicit versioned migration required")
        seed_registry(registry)
        return
    cap = lock["capabilities"].copy()
    for name in ("languages", "devices", "audio_formats"):
        cap[name] = tuple(cap[name])
    registry.add_model(
        Model(
            lock["id"],
            lock["engine"],
            lock["revision"],
            lock["source"],
            Capabilities(**cap),
            lock["runtime_version"],
        )
    )
    for preset in lock["voices"]:
        registry.add_voice(
            Voice(
                preset["id"],
                preset["name"],
                preset.get("speaker_identity", f"upstream-preset:{preset['name']}"),
                preset.get("style", "unreviewed"),
                lock["id"],
                lock["revision"],
                preset.get(
                    "reference", f"sdk:{lock['runtime_version']}:{lock['presets_file']}:{preset['name']}"
                ),
                lock.get("presets_sha256", lock["revision"]),
                language=preset.get("language", "vi"),
            )
        )
        registry.record_discovery(
            preset["id"],
            {
                "name": preset["name"],
                "gender": preset.get("gender", "unknown"),
                "upstream_description": preset.get("upstream_description", ""),
                "metadata_source": "pinned model/SDK manifest",
                "voice_quality_approval": "PENDING_OWNER_REVIEW",
            },
        )
