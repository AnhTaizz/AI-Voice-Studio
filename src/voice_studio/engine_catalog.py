"""Model file verification and actual-engine readiness remain distinct evidence."""

import hashlib
import importlib.metadata
import json
from pathlib import Path

from .environment import read_requirements
from .model_manager import model_status, read_lock
from .resources import sha256


def runtime_packages(python):
    """Locate a venv without resolving its bin/python symlink to the global interpreter."""
    root = python.parent.parent
    windows = root / "Lib/site-packages"
    if windows.is_dir():
        return windows
    unix = list((root / "lib").glob("python3.*/site-packages"))
    if len(unix) != 1:
        raise ValueError("Expected one isolated engine site-packages directory")
    return unix[0]


def runtime_fingerprint(settings, model):
    manifest = read_lock(model.id)
    python = (
        (settings.piper_python or settings.assets / "envs/piper/Scripts/python.exe")
        if model.engine == "piper"
        else settings.engine_python
    )
    if python is None or not python.is_file():
        raise ValueError("Engine Python executable is not configured")
    packages = runtime_packages(python)
    actual = {
        d.metadata["Name"].lower().replace("_", "-"): d.version
        for d in importlib.metadata.distributions(path=[str(packages)])
    }
    config = Path(__file__).resolve().parents[2] / "config"
    expected = read_requirements(
        config / ("piper.lock.txt" if model.engine == "piper" else "engine.lock.txt")
    )
    if any(actual.get(name) != version for name, version in expected.items()):
        raise ValueError("Installed engine dependencies differ from exact lock")
    package = "piper-tts" if model.engine == "piper" else "vieneu"
    if actual.get(package) != model.runtime_version:
        raise ValueError("Installed engine version differs from manifest")
    if model.engine.startswith("vieneu"):
        presets = packages / "vieneu/assets" / manifest.get("presets_file", "voices_v3_nano.json")
        if sha256(presets) != manifest["presets_sha256"]:
            raise ValueError("Preset asset changed")
    value = {"manifest": manifest, "python": str(python.resolve()), "dependencies": expected}
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class EngineCatalog:
    def __init__(self, service):
        self.service = service
        self.settings = service.settings
        self.registry = service.registry

    def fingerprint(self, model):
        return runtime_fingerprint(self.settings, model)

    def record_success(self, model, result):
        if (
            model.engine not in ("vieneu-nano", "vieneu-turbo", "piper")
            or result["metrics"].get("engine") != model.engine
        ):
            return
        try:
            fingerprint = self.fingerprint(model)
        except (OSError, ValueError):
            return
        self.registry.record_engine_validation(
            model.id,
            {
                "fingerprint": fingerprint,
                "job_id": result["job_id"],
                "audio_sha256": sha256(Path(result["audio"])),
                "model_revision": model.revision,
                "status": "READY",
            },
        )

    def status(self, model):
        try:
            manifest = read_lock(model.id)
            health = model_status(self.settings, manifest)
        except (OSError, ValueError) as exc:
            return {"status": "NOT_INSTALLED", "engine_status": "UNAVAILABLE", "error": str(exc)}
        if health["status"] != "READY":
            return {**health, "engine_status": "UNAVAILABLE"}
        try:
            fingerprint = self.fingerprint(model)
        except (OSError, ValueError) as exc:
            return {**health, "engine_status": "RUNTIME_UNAVAILABLE", "runtime_error": str(exc)}
        proof = self.registry.engine_validation(model.id)
        if isinstance(proof, dict) and proof.get("fingerprint") == fingerprint:
            try:
                result = self.service._existing_result(self.registry.job(proof["job_id"]))
                if result and sha256(Path(result["audio"])) == proof["audio_sha256"]:
                    return {**health, "engine_status": "READY", "smoke_job": proof["job_id"]}
            except (KeyError, OSError, ValueError):
                pass
        for job in reversed(self.registry.jobs()):
            if job["status"] != "succeeded":
                continue
            try:
                voice = self.registry.voice(job["request"]["voice_id"])
                if voice.model_id != model.id:
                    continue
                result = self.service._existing_result(job)
                compatible = result and result["metrics"].get("runtime_fingerprint") == fingerprint
                legacy = (
                    model.engine == "vieneu-nano"
                    and not proof
                    and result
                    and result["metrics"].get("runtime_version") == model.runtime_version
                )
                if result and result["metrics"].get("engine") == model.engine and (compatible or legacy):
                    self.record_success(model, result)
                    return {**health, "engine_status": "READY", "smoke_job": job["id"]}
            except (KeyError, OSError, ValueError):
                continue
        return {**health, "engine_status": "VERIFIED_NEEDS_SMOKE"}
