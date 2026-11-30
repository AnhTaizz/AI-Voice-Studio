"""Manual-host CUDA runner. Never installs, downloads, uploads or dispatches."""

import argparse
import hashlib
import json
import os
import time
import zipfile
from pathlib import Path

import psutil

from .artifacts import write_json
from .audio import inspect_wav
from .dotenv import worker_environment
from .remote_contract import BACKEND, verify_request
from .remote_service import execution_for, gpu_profile
from .resources import exclusive_lock, sha256


def run_gpu(request, assets, output, *, backend_factory=None, pack_only=False):
    digest = verify_request(request)
    profile = gpu_profile()
    e = execution_for("runtime-probe")
    if any(
        request["execution"][k] != e[k] for k in ("backend", "runtime_fingerprint", "artifact_fingerprint")
    ):
        raise ValueError("GPU runner differs from requested runtime/artifacts")
    for item in request["items"]:
        if (
            item["model"]["id"] != profile["model_id"]
            or item["model"]["revision"] != profile["model_revision"]
        ):
            raise ValueError("GPU checkpoint identity does not match requested model")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(output / "runner.lock"):
        state_path = output / "state.json"
        state = (
            json.loads(state_path.read_text())
            if state_path.exists()
            else dict(request_sha256=digest, attempts={})
        )
        if state["request_sha256"] != digest:
            raise ValueError("Output folder belongs to a different study/cohort")
        completed, pending = [], []
        for item in request["items"]:
            audio, receipt = output / (item["job_id"] + ".wav"), output / (item["job_id"] + ".json")
            if audio.exists() or receipt.exists():
                if not audio.is_file() or not receipt.is_file():
                    raise ValueError("Orphan output retained; explicit recovery required")
                row = json.loads(receipt.read_text())
                quality = inspect_wav(audio)
                if (
                    row["input_sha256"] != item["input_sha256"]
                    or row["audio_sha256"] != sha256(audio)
                    or quality["sample_rate"] != 48000
                    or row["metrics"].get("gpu_used") is not True
                    or abs(row["metrics"]["audio_seconds"] - quality["duration_seconds"]) > 1 / 48000
                ):
                    raise ValueError("Completed GPU artifact corrupted; no overwrite")
                completed.append(row)
            else:
                pending.append(item)
        if pending and not pack_only:
            if psutil.virtual_memory().available < profile["min_ram_mib"] * 1024**2:
                raise MemoryError("GPU host RAM guard: 4096 MiB available required")
            if psutil.disk_usage(output).free < 10 * 1024**3 + 256 * 1024**2:
                raise OSError("GPU host must keep 10 GiB disk reserve")
            from .gpu_backend import SafeTurboGPU

            started = time.perf_counter()
            backend = backend_factory(assets) if backend_factory else SafeTurboGPU(assets)
            loaded = time.perf_counter() - started
            if backend_factory is None:
                parameters = list(backend.engine.model.parameters())
                if not parameters or not all(p.device.type == "cuda" for p in parameters):
                    backend.close()
                    raise ValueError("Model parameters are not exclusively on CUDA; refusing inference")
                write_json(
                    output / "cuda-proof.json",
                    dict(
                        version=1,
                        request_sha256=digest,
                        execution=request["execution"],
                        model_parameters_cuda=True,
                        parameter_tensors=len(parameters),
                        parameter_count=sum(p.numel() for p in parameters),
                        dtype=str(parameters[0].dtype),
                        gpu_device=backend.torch.cuda.get_device_name(0),
                        cuda_version=backend.torch.version.cuda,
                    ),
                )
                del parameters
            runtime = dict(
                backend=BACKEND,
                versions={k: v.split("+")[0] for k, v in backend.versions.items()},
                cuda_device=backend.torch.cuda.get_device_name(0),
                cuda_version=backend.torch.version.cuda,
            )
            write_json(output / "runtime.json", runtime)
            try:
                for batch_index, item in enumerate(pending):
                    key = item["job_id"]
                    if time.perf_counter() - started > profile["timeout_seconds"]:
                        raise TimeoutError("GPU batch time budget exhausted at boundary")
                    if state["attempts"].get(key, 0) >= 3:
                        raise ValueError("GPU retry limit exhausted")
                    state["attempts"][key] = state["attempts"].get(key, 0) + 1
                    state["status"] = "running"
                    write_json(state_path, state)
                    backend.torch.cuda.synchronize()
                    backend.torch.cuda.reset_peak_memory_stats()
                    tick = time.perf_counter()
                    samples = backend.infer(item)
                    backend.torch.cuda.synchronize()
                    elapsed = time.perf_counter() - tick
                    import soundfile as sf

                    target = output / (key + ".wav")
                    temporary = output / (key + ".pending.wav")
                    sf.write(str(temporary), samples, 48000, subtype="PCM_16")
                    quality = inspect_wav(temporary)
                    if "near_silent_audio" in quality["findings"]:
                        raise ValueError("GPU output is near silent")
                    with temporary.open("r+b") as stream:
                        os.fsync(stream.fileno())
                    temporary.replace(target)
                    row = dict(
                        job_id=key,
                        input_sha256=item["input_sha256"],
                        audio_sha256=sha256(target),
                        metrics=dict(
                            inference_seconds=elapsed,
                            audio_seconds=quality["duration_seconds"],
                            peak_vram_bytes=backend.torch.cuda.max_memory_allocated(),
                            wall_seconds=elapsed + (loaded if batch_index == 0 else 0),
                            gpu_used=True,
                        ),
                    )
                    write_json(output / (key + ".json"), row)
                    completed.append(row)
                    state.update(completed=len(completed), current_job_id=key)
                    write_json(state_path, state)
            except BaseException as error:
                state.update(
                    status="interrupted", failure_type=type(error).__name__, completed=len(completed)
                )
                write_json(state_path, state)
                raise
            finally:
                backend.close()
            write_json(
                output / "benchmark.json",
                dict(
                    load_seconds=loaded,
                    process_wall_seconds=time.perf_counter() - started,
                    batch_size=1,
                    model_loads=1,
                    resumed_items=len(request["items"]) - len(pending),
                    note="sequential batch; GPU backbone/acoustic plus CPU codec; no concurrency speed claim",
                ),
            )
        runtime = json.loads((output / "runtime.json").read_text())
        if not completed:
            raise ValueError("No committed audio to package")
        benchmark = (
            json.loads((output / "benchmark.json").read_text())
            if (output / "benchmark.json").exists()
            else dict(interrupted_before_benchmark=True)
        )
        result = dict(
            version=1,
            transfer_id=request["transfer_id"],
            request_sha256=digest,
            execution=request["execution"],
            runtime=runtime,
            items=completed,
            benchmark=benchmark,
        )
        total_audio = sum(r["metrics"]["audio_seconds"] for r in completed)
        total_inference = sum(r["metrics"]["inference_seconds"] for r in completed)
        total_wall = sum(r["metrics"]["wall_seconds"] for r in completed)
        benchmark.update(
            audio_seconds=total_audio,
            inference_seconds=total_inference,
            inference_rtf=total_inference / total_audio,
            generation_wall_rtf=total_wall / total_audio,
            throughput_audio_seconds_per_generation_wall=total_audio / total_wall,
            peak_torch_allocated_vram_bytes=max(r["metrics"]["peak_vram_bytes"] for r in completed),
            end_to_end_rtf=None,
            transfer_overhead_seconds=None,
            unmeasured="Owner upload/download/session setup; measure separately; no zero assumption",
        )
        write_json(output / "result.json", result)
        bundle = output / "result.zip"
        temporary = output / "result.zip.part"
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(output / "result.json", "result.json")
            for row in completed:
                z.write(output / (row["job_id"] + ".wav"), "audio/" + row["job_id"] + ".wav")
        temporary.replace(bundle)
        write_json(
            state_path,
            {
                **state,
                "completed": len(completed),
                "status": "completed" if len(completed) == len(request["items"]) else "partial",
            },
        )
        return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument(
        "--pack-only", action="store_true", help="Export committed subset without GPU inference"
    )
    args = parser.parse_args()
    if args.request.stat().st_size > 4 * 1024**2:
        raise ValueError("Request too large")
    request = json.loads(args.request.read_text(encoding="utf-8"))
    verify_request(request)
    if not args.execute and not args.pack_only:
        print(
            json.dumps(
                dict(status="PREPARED_NOT_READY", items=len(request["items"]), remote_dispatched=False)
            )
        )
        return
    clean = worker_environment()
    os.environ.clear()
    os.environ.update(clean)
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1", AVS_DOTENV="0"
    )
    started = time.perf_counter()
    target = run_gpu(request, args.assets, args.output, pack_only=args.pack_only)
    metrics_path = args.output / "process-metrics.json"
    if not args.pack_only and not metrics_path.exists():
        import resource

        write_json(
            metrics_path,
            dict(
                cli_wall_seconds=time.perf_counter() - started,
                os_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                scope="Linux inference CLI; excludes notebook setup, queue and transfer",
            ),
        )
    print(
        json.dumps(
            dict(
                status="GPU_BUNDLE_CREATED_REQUIRES_IMPORT",
                sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            )
        )
    )


if __name__ == "__main__":
    main()
