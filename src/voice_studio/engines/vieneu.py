import json
import subprocess
import time
from pathlib import Path

import psutil

from ..artifacts import write_json
from ..model_manager import read_lock, verify_bundle
from ..resources import process_identity, stop_process_tree


class IsolatedEngine:
    """Shared process, ownership, telemetry and timeout implementation."""

    id = ""

    def __init__(self, settings):
        self.settings = settings

    def synthesize(self, request, model, voice, target):
        if model.engine != self.id:
            raise ValueError("Engine/model routing mismatch")
        lock = read_lock(model.id)
        directory = verify_bundle(self.settings, lock)
        python = self.runtime_python()
        if python is None or not python.is_file():
            raise ValueError("AVS_ENGINE_PYTHON must point to the isolated VieNeu Python executable")
        options = dict(lock.get("engine_options", {}))
        if model.engine == "vieneu-turbo" and "experiment" in request.parameters:
            from ..quality_settings import turbo_experiment

            options.update(turbo_experiment(request.parameters["experiment"]))
            options["adapter_version"] = "quality-sprint-01-v1"
        payload = {
            "engine": self.id,
            "text": request.text,
            "voice": voice.name,
            "model_dir": str(directory),
            "target": str(target),
            "parameters": request.resolved_parameters(model.engine),
            "threads": self.settings.threads,
            "runtime_version": model.runtime_version,
            "presets_sha256": lock.get("presets_sha256"),
            "presets_file": lock.get("presets_file", "voices_v3_nano.json"),
            "engine_options": options,
        }
        if voice.reference.startswith("custom-reference:"):
            from ..custom_voice_backend import load_voice_reference

            payload["custom_reference"] = load_voice_reference(self.settings, voice)
        from ..engine_catalog import runtime_fingerprint

        fingerprint = runtime_fingerprint(self.settings, model)
        return {
            **self.run_payload(payload, target.parent),
            "runtime_fingerprint": fingerprint,
            "engine_configuration": options,
        }

    def runtime_python(self):
        return (
            (self.settings.piper_python or self.settings.assets / "envs/piper/Scripts/python.exe")
            if self.id == "piper"
            else self.settings.engine_python
        )

    def run_payload(self, payload, directory, *, timeout=180):
        python = self.runtime_python()
        if python is None or not python.is_file():
            raise ValueError("AVS_ENGINE_PYTHON must point to the isolated VieNeu Python executable")
        directory.mkdir(parents=True, exist_ok=True)
        payload = {**payload, "parent_identity": process_identity()}
        input_path = directory / "worker.request.json"
        metrics_path = directory / "worker.metrics.json"
        write_json(input_path, payload)
        attempt_file = directory / "attempt.json"
        attempt = json.loads(attempt_file.read_text(encoding="utf-8")) if attempt_file.exists() else {}
        cache = self.settings.assets / "cache"
        from ..dotenv import worker_environment

        env = {
            **worker_environment(),
            "HF_HOME": str(cache / "huggingface"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
            "CUDA_VISIBLE_DEVICES": "",
            "PYTHONUTF8": "1",
            "GRADIO_ANALYTICS_ENABLED": "False",
            "NUMBA_CACHE_DIR": str(cache / "numba"),
            "XDG_CACHE_HOME": str(cache),
        }
        worker = Path(__file__).with_name("vieneu_worker.py")
        peak = 0
        started = time.perf_counter()
        with (directory / "worker.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [str(python), "-I", str(worker), str(input_path), str(metrics_path)],
                stdout=log,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            monitored = psutil.Process(process.pid)
            identity = process_identity(process.pid)
            try:
                write_json(
                    directory / "worker.owner.json",
                    {"launcher": identity, "owner": process_identity(), "token": attempt.get("token")},
                )
                while process.poll() is None:
                    try:
                        # Windows venv launchers may spawn the real interpreter as a child.
                        tree = [monitored, *monitored.children(recursive=True)]
                        rss = 0
                        for member in tree:
                            try:
                                rss += member.memory_info().rss
                            except psutil.NoSuchProcess:
                                pass
                        peak = max(peak, rss)
                    except psutil.NoSuchProcess:
                        pass
                    if time.perf_counter() - started > timeout:
                        raise TimeoutError(f"Inference exceeded {timeout} seconds; inspect worker.log")
                    time.sleep(0.05)
            finally:
                if process.poll() is None:
                    stop_process_tree(identity)
                process.wait()
        if process.returncode:
            raise RuntimeError(
                f"VieNeu worker failed ({process.returncode}); inspect {directory / 'worker.log'}"
            )
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        return {
            **metrics,
            "peak_worker_rss_bytes": peak,
            "worker_wall_seconds": time.perf_counter() - started,
        }


class VieneuNanoEngine(IsolatedEngine):
    id = "vieneu-nano"


class VieneuTurboEngine(IsolatedEngine):
    id = "vieneu-turbo"


class PiperEngine(IsolatedEngine):
    id = "piper"
