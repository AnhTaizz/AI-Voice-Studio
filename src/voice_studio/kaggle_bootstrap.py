"""One authorized remote smoke: pinned setup, bounded inference and data-only output.

Executed only inside the Owner-authorized private Kaggle notebook. Standard library only until setup.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import threading
import time
import urllib.request
from pathlib import Path


def save(path, value):
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.source, args.output
    output.mkdir(parents=True, exist_ok=True)
    profile = json.loads((root / "config/kaggle-bootstrap.json").read_text())
    request = json.loads(args.request.read_text(encoding="utf-8"))
    digest = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    report = dict(started=time.time(), request_sha256=digest, status="setting_up", stage="runtime")
    tick = time.perf_counter()
    env = {
        k: v
        for k, v in os.environ.items()
        if not any(
            s in k.upper()
            for s in ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "COOKIE", "AUTHORIZATION")
        )
    }
    env.update(
        AVS_DOTENV="0",
        PYTHONPATH=str(root / "src"),
        CUDA_VISIBLE_DEVICES="0",
        HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
        PIP_NO_CACHE_DIR="1",
    )
    temporary_root = Path("/tmp/voice-studio-smoke")
    temporary_root.mkdir(parents=True, exist_ok=True)

    def run(command, name, timeout):
        with (output / name).open("ab") as log:
            subprocess.run(
                command, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout
            )

    samples, stop = [], threading.Event()
    try:
        if shutil.disk_usage(temporary_root).free < 10 * 1024**3 + 8 * 1024**3:
            raise OSError("Setup disk guard: 10 GiB reserve plus 8 GiB planned pinned environment")
        entry = profile["python_archive"]
        archive = temporary_root / "python.tar.gz"
        if not archive.is_file() or sha(archive) != entry["sha256"]:
            part = archive.with_suffix(".part")
            with urllib.request.urlopen(entry["url"], timeout=60) as response, part.open("wb") as stream:
                size = 0
                while chunk := response.read(1024**2):
                    size += len(chunk)
                    if size > entry["bytes"]:
                        raise ValueError("Python runtime exceeds reviewed bytes")
                    stream.write(chunk)
            if part.stat().st_size != entry["bytes"] or sha(part) != entry["sha256"]:
                raise ValueError("Python runtime checksum mismatch")
            part.replace(archive)
        runtime = temporary_root / "runtime"
        runtime.mkdir(exist_ok=True)
        with tarfile.open(archive) as bundle:
            bundle.extractall(runtime, filter="data")
        base_python = runtime / "python/bin/python3.11"
        environment = temporary_root / "environment"
        python = environment / "bin/python"
        if not python.exists():
            run([str(base_python), "-m", "venv", str(environment)], "setup.log", 90)
        report["stage"] = "hash_locked_dependencies"
        save(output / "bootstrap.json", report)
        remaining = max(1, profile["setup_timeout_seconds"] - int(time.perf_counter() - tick))
        run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--no-deps",
                "--require-hashes",
                "--only-binary=:all:",
                "--disable-pip-version-check",
                "--extra-index-url",
                "https://download.pytorch.org/whl/cu128",
                "-r",
                str(root / "config/gpu-linux.lock.txt"),
            ],
            "setup.log",
            remaining,
        )
        report["stage"] = "verified_public_assets"
        save(output / "bootstrap.json", report)
        remaining = max(1, profile["setup_timeout_seconds"] - int(time.perf_counter() - tick))
        assets = temporary_root / "model-assets"
        run(
            [str(python), "-m", "voice_studio.gpu_assets", str(assets), "--download-reviewed-public-assets"],
            "setup.log",
            remaining,
        )
        report.update(setup_seconds=time.perf_counter() - tick, stage="cuda_inference")
        save(output / "bootstrap.json", report)

        def monitor():
            while not stop.is_set() and len(samples) < 9000:
                try:
                    result = subprocess.run(
                        [
                            "nvidia-smi",
                            "--id=0",
                            "--query-gpu=utilization.gpu,memory.used,memory.free",
                            "--format=csv,noheader,nounits",
                        ],
                        capture_output=True,
                        text=True,
                        timeout=3,
                        env=env,
                        check=True,
                    )
                    values = [int(v.strip()) for v in result.stdout.strip().split(",")]
                    samples.append([time.perf_counter() - tick, *values])
                except (OSError, subprocess.SubprocessError, ValueError):
                    pass
                stop.wait(0.2)

        monitor_thread = threading.Thread(target=monitor, daemon=True)
        monitor_thread.start()
        run(
            [
                str(python),
                "-m",
                "voice_studio.gpu_runner",
                str(args.request),
                "--assets",
                str(assets),
                "--output",
                str(output),
                "--execute",
            ],
            "inference.log",
            profile["inference_timeout_seconds"],
        )
        stop.set()
        monitor_thread.join(timeout=4)
        save(
            output / "gpu-telemetry.json",
            dict(
                samples=samples,
                physical_device=0,
                sample_interval_seconds=0.2,
                gpu_utilization_max_percent=max((r[1] for r in samples), default=None),
                device_peak_vram_bytes=max((r[2] * 1024**2 for r in samples), default=None),
            ),
        )
        report.update(status="completed", stage="finished")
    except Exception as error:
        report.update(status="failed", failure_type=type(error).__name__)
        raise
    finally:
        stop.set()
        report["notebook_wall_seconds"] = time.perf_counter() - tick
        save(output / "bootstrap.json", report)
        # Setup/runtime/model stay under /tmp; output contains only approved smoke artifacts and diagnostics.
        files = {
            p.name: dict(bytes=p.stat().st_size, sha256=sha(p))
            for p in output.iterdir()
            if p.is_file() and p.name != "delivery-manifest.json" and p.suffix not in (".part", ".lock")
        }
        save(
            output / "delivery-manifest.json",
            dict(version=1, request_sha256=digest, status=report["status"], files=files),
        )


if __name__ == "__main__":
    main()
