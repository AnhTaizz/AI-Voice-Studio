"""Standalone subprocess entrypoint: runs only inside the isolated engine environment."""

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import sys
import threading
import time
from pathlib import Path


class TurboPresetAdapter:
    """Compose pinned SDK inference/normalization APIs with local decoder-only artifacts."""

    sample_rate = 48000

    def __init__(self, request, presets):
        from vieneu._v3_turbo_engine.onnx_runtime_lite import OnnxV3LiteEngine

        root = Path(request["model_dir"])
        self.engine = OnnxV3LiteEngine(
            checkpoint_path=str(root),
            onnx_dir=str(root / "graphs"),
            codec_dir=str(root / "codec"),
            threads=request["threads"],
        )
        self.engine.babble_retries = 0
        self.presets = dict(presets["presets"])
        if request.get("custom_reference"):
            self.presets[request["voice"]] = request["custom_reference"]
        self.options = request.get("engine_options", {})
        self.trace = []

    def infer(self, text, voice, **parameters):
        if set(parameters) - {"experiment"}:
            raise ValueError("Turbo preset adapter supports no seed/speed/emotion parameters")
        if "experiment" in parameters:
            path = Path(__file__).parents[1] / "quality_settings.py"
            spec = importlib.util.spec_from_file_location("studio_quality_settings", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            resolved = module.turbo_experiment(parameters["experiment"])
            if any(self.options.get(k) != v for k, v in resolved.items()):
                raise ValueError("Experimental request/effective configuration mismatch")
        import numpy as np
        from vieneu_utils.core_utils import gaps_to_silence, join_audio_chunks, max_expected_frames
        from vieneu_utils.phonemize_text import normalize_to_chunks_v3_with_gaps, phonemize_text_with_emotions

        preset = self.presets[voice]
        chunks, gaps = normalize_to_chunks_v3_with_gaps(text, max_chars=self.options.get("max_chars", 140))
        sampling = {
            key: self.options.get(key, default)
            for key, default in dict(
                temperature=0.8, top_k=25, top_p=0.95, max_new_frames=300, repetition_penalty=1.2
            ).items()
        }
        wavs = []
        traces = []
        for chunk in chunks:
            phonemes = phonemize_text_with_emotions(chunk)
            frame_cap = min(sampling["max_new_frames"], max_expected_frames(phonemes))
            tokens = len(self.engine.tokenizer.encode(phonemes, add_special_tokens=False).ids)
            prompt = tokens + 3 + len(preset["codes"])
            context = self.engine.cfg["max_position_embeddings"]
            if prompt + frame_cap > context:
                raise ValueError("Turbo prompt and frame budget exceed pinned model context")
            started = time.perf_counter()
            audio = self.engine.infer(
                phonemes=phonemes,
                speaker_emb=np.asarray(preset["speaker_emb"], dtype=np.float32),
                ref_codes=np.asarray(preset["codes"], dtype=np.int64),
                **sampling,
            )
            wavs.append(audio)
            traces.append(
                dict(
                    text=chunk,
                    phonemes=phonemes,
                    phone_tokens=tokens,
                    prompt_rows=prompt,
                    max_position_embeddings=context,
                    effective_frame_cap=frame_cap,
                    audio_seconds=len(audio) / self.sample_rate,
                    inference_seconds=time.perf_counter() - started,
                    frame_cap_contact_possible=len(audio) / 3840 >= frame_cap,
                )
            )
        self.trace.append(
            dict(
                source=text,
                chunks=traces,
                gaps=gaps,
                target_gap_seconds=gaps_to_silence(gaps),
                sampling=sampling,
                internal_max_chars=self.options.get("max_chars", 140),
                deterministic=False,
                seed_supported=False,
                automatic_retries=0,
            )
        )
        return join_audio_chunks(wavs, self.sample_rate, silence_ps=gaps_to_silence(gaps))

    def save(self, audio, target):
        import soundfile as sf

        sf.write(target, audio, self.sample_rate, subtype="PCM_16")

    def close(self):
        self.engine = None


def piper_request(request, result_path):
    if importlib.metadata.version("piper-tts") != request["runtime_version"]:
        raise RuntimeError("Piper dependency version mismatch")
    root = Path(request["model_dir"])
    options = request["engine_options"]
    config = json.loads((root / options["config_file"]).read_text(encoding="utf-8"))
    if request.get("operation") == "discover":
        names = config.get("speaker_id_map") or {f"speaker_{i}": i for i in range(config["num_speakers"])}
        write_result(
            result_path,
            {
                "runtime_version": request["runtime_version"],
                "speakers": names,
                "sample_rate": config["audio"]["sample_rate"],
            },
        )
        return
    import wave

    import onnxruntime as ort
    from piper.config import PiperConfig, SynthesisConfig
    from piper.voice import PiperVoice

    started = time.perf_counter()
    so = ort.SessionOptions()
    so.intra_op_num_threads = request["threads"]
    so.inter_op_num_threads = 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    engine = PiperVoice(
        session=ort.InferenceSession(
            str(root / options["model_file"]), so, providers=["CPUExecutionProvider"]
        ),
        config=PiperConfig.from_dict(config),
        download_dir=root,
    )
    loaded = time.perf_counter() - started
    write_result(result_path.with_name("worker.ready.json"), {"pid": os.getpid(), "model_loaded": True})
    parameters = request["parameters"]
    if set(parameters) - {"speed"}:
        raise ValueError("Unsupported Piper parameters")
    syn = SynthesisConfig(speaker_id=0, length_scale=1.0 / parameters.get("speed", 1.0))
    started = time.perf_counter()
    chunks = list(engine.synthesize(request["text"], syn_config=syn))
    elapsed = time.perf_counter() - started
    if not chunks:
        raise ValueError("Piper returned no audio")
    with wave.open(request["target"], "wb") as stream:
        stream.setparams((1, 2, engine.config.sample_rate, 0, "NONE", "not compressed"))
        for chunk in chunks:
            stream.writeframes(chunk.audio_int16_bytes)
    write_result(
        result_path,
        {
            "engine": "piper",
            "load_seconds": loaded,
            "inference_seconds": elapsed,
            "runtime_version": request["runtime_version"],
            "sample_rate": engine.config.sample_rate,
            "device": "cpu",
            "onnx_threads": request["threads"],
            "worker_os_peak_rss_bytes": peak_rss_bytes(),
            "applied_parameters": parameters,
            "sdk_transforms": {"length_scale": syn.length_scale, "speaker_id": 0},
            "model_vram_mib": 0,
            "backend": "onnx-cpu",
        },
    )


def write_result(path, value):
    temporary = path.with_name(path.name + ".part")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def guard_parent(identity):
    """The actual interpreter exits if the application dies, including on Windows venv launchers."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x00101000, False, identity["pid"])
        if not handle:
            os._exit(75)
        creation, exit_time, user, system = (wintypes.FILETIME() for _ in range(4))
        kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        if not kernel.GetProcessTimes(
            handle, ctypes.byref(creation), ctypes.byref(exit_time), ctypes.byref(user), ctypes.byref(system)
        ):
            os._exit(75)
        born = ((creation.dwHighDateTime << 32) | creation.dwLowDateTime) / 10**7 - 11644473600
        if abs(born - identity["created"]) > 0.01:
            os._exit(75)
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]

        def watch():
            if kernel.WaitForSingleObject(handle, 0xFFFFFFFF) != 0x102:
                os._exit(75)
    else:

        def watch():
            while True:
                try:
                    os.kill(identity["pid"], 0)
                except ProcessLookupError:
                    os._exit(75)
                time.sleep(0.25)

    threading.Thread(target=watch, daemon=True).start()


def peak_rss_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "peak_working_set",
                    "working_set",
                    "peak_paged",
                    "paged",
                    "peak_nonpaged",
                    "nonpaged",
                    "pagefile",
                    "peak_pagefile",
                )
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        get_process = ctypes.windll.kernel32.GetCurrentProcess
        get_process.restype = wintypes.HANDLE
        measure = ctypes.windll.psapi.GetProcessMemoryInfo
        measure.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if not measure(get_process(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError()
        return counters.peak_working_set
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def main():
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    guard_parent(request["parent_identity"])
    if request.get("engine") == "piper":
        piper_request(request, Path(sys.argv[2]))
        return
    if importlib.metadata.version("vieneu") != request["runtime_version"]:
        raise RuntimeError("SDK version mismatch; install the pinned engine environment")
    distribution = importlib.metadata.distribution("vieneu")
    presets = Path(
        distribution.locate_file("vieneu/assets/" + request.get("presets_file", "voices_v3_nano.json"))
    )
    if hashlib.sha256(presets.read_bytes()).hexdigest() != request["presets_sha256"]:
        raise RuntimeError("Preset voice fingerprint changed; refusing silent voice substitution")
    if request.get("operation") == "discover":
        data = json.loads(presets.read_text(encoding="utf-8"))
        result = {
            "runtime_version": request["runtime_version"],
            "presets_sha256": request["presets_sha256"],
            "default_voice": data.get("default_voice"),
            "presets": [
                {
                    "name": name,
                    "gender": voice.get("gender"),
                    "upstream_description": voice.get("description", ""),
                }
                for name, voice in data["presets"].items()
            ],
        }
        write_result(Path(sys.argv[2]), result)
        return
    if request.get("operation") == "enroll-reference":
        import numpy as np
        from vieneu._v3_turbo_engine.onnx_runtime_lite import OnnxV3LiteEngine

        addon = Path(request["addon_dir"])
        for spec in request["enrollment_lock"]["files"]:
            path = addon / spec["name"]
            if (
                path.stat().st_size != spec["bytes"]
                or hashlib.sha256(path.read_bytes()).hexdigest() != spec["sha256"]
            ):
                raise ValueError("Reference enrollment artifact checksum changed")
        if hashlib.sha256(Path(request["reference"]).read_bytes()).hexdigest() != request["reference_sha256"]:
            raise ValueError("Reference input checksum changed")
        started = time.perf_counter()
        root = Path(request["model_dir"])
        engine = OnnxV3LiteEngine(
            checkpoint_path=str(addon),
            onnx_dir=str(root / "graphs"),
            codec_dir=str(root / "codec"),
            threads=request["threads"],
        )
        engine._codec_enc_path = str(addon / "codec/moss_audio_tokenizer_encode.onnx")
        embedding, codes = engine.prepare_reference(
            request["reference"], denoise=False, use_ref_codes=True, max_seconds=8.0
        )
        write_result(
            Path(sys.argv[2]),
            dict(
                speaker_emb=np.asarray(embedding).reshape(-1).tolist(),
                codes=np.asarray(codes, dtype=np.int64).tolist(),
                metrics=dict(
                    elapsed_seconds=time.perf_counter() - started,
                    device="cpu",
                    automatic_retries=0,
                    denoise=False,
                ),
            ),
        )
        return
    import vieneu

    started = time.perf_counter()
    if request.get("engine") == "vieneu-turbo":
        engine = TurboPresetAdapter(request, json.loads(presets.read_text(encoding="utf-8")))
    else:
        engine = vieneu.Vieneu(mode="v3nano", onnx_dir=request["model_dir"], threads=request["threads"])
    load_seconds = time.perf_counter() - started
    try:
        write_result(
            Path(sys.argv[2]).with_name("worker.ready.json"), {"pid": os.getpid(), "model_loaded": True}
        )
        if request.get("operation") == "benchmark":
            results = []
            for item in request["items"]:
                if isinstance(engine, TurboPresetAdapter):
                    engine.options = dict(request.get("engine_options", {}))
                    if "experiment" in item["parameters"]:
                        spec = importlib.util.spec_from_file_location(
                            "studio_batch_quality", Path(__file__).parents[1] / "quality_settings.py"
                        )
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        engine.options.update(module.turbo_experiment(item["parameters"]["experiment"]))
                started = time.perf_counter()
                audio = engine.infer(item["text"], voice=item["voice"], **item["parameters"])
                elapsed = time.perf_counter() - started
                target = Path(item["target"])
                temporary = target.with_name(target.stem + ".pending.wav")
                engine.save(audio, str(temporary))
                with temporary.open("r+b") as stream:
                    os.fsync(stream.fileno())
                temporary.replace(target)
                duration = len(audio) / engine.sample_rate
                import wave

                with wave.open(str(target), "rb") as stream:
                    if stream.getnchannels() != 1 or stream.getsampwidth() != 2 or stream.getnframes() <= 0:
                        raise ValueError("Invalid batch audio; receipt refused")
                item_result = {
                    "id": item["id"],
                    "audio": str(target),
                    "inference_seconds": elapsed,
                    "audio_seconds": duration,
                    "rtf": elapsed / duration,
                    "worker_os_peak_rss_bytes_so_far": peak_rss_bytes(),
                    "request_sha256": item.get("request_sha256"),
                    "audio_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                    "load_seconds": load_seconds if not results else 0,
                    "internal_trace": list(getattr(engine, "trace", [])),
                }
                # A receipt commits each validated item before the next starts. Parent death retains
                # completed items; a WAV without a receipt is never silently treated as completed.
                write_result(target.with_suffix(".receipt.json"), item_result)
                if item.get("production_receipt"):
                    write_result(
                        target.parent / "artifact.json",
                        dict(
                            **item["production_receipt"],
                            audio_sha256=item_result["audio_sha256"],
                            metrics=dict(
                                engine="vieneu-turbo",
                                provider="local",
                                gpu_used=False,
                                inference_seconds=elapsed,
                                audio_seconds=duration,
                                rtf=elapsed / duration,
                                load_seconds=item_result["load_seconds"],
                                worker_os_peak_rss_bytes=peak_rss_bytes(),
                                model_loads_in_batch=1,
                            ),
                        ),
                    )
                results.append(item_result)
                if hasattr(engine, "trace"):
                    engine.trace.clear()
                write_result(
                    Path(sys.argv[2]),
                    {
                        "load_seconds": load_seconds,
                        "items": results,
                        "complete": len(results) == len(request["items"]),
                    },
                )
            write_result(
                Path(sys.argv[2]),
                {
                    "load_seconds": load_seconds,
                    "items": results,
                    "complete": True,
                    "engine_preset_names": list(engine.presets)
                    if isinstance(engine, TurboPresetAdapter)
                    else [v[1] for v in engine.list_preset_voices()],
                    "worker_os_peak_rss_bytes": peak_rss_bytes(),
                },
            )
            return
        started = time.perf_counter()
        audio = engine.infer(request["text"], voice=request["voice"], **request["parameters"])
        inference_seconds = time.perf_counter() - started
        engine.save(audio, request["target"])
        result = {
            "engine": request.get("engine", "vieneu-nano"),
            "inference_seconds": inference_seconds,
            "load_seconds": load_seconds,
            "runtime_version": request["runtime_version"],
            "sample_rate": engine.sample_rate,
            "device": "cpu",
            "onnx_threads": request["threads"],
            "worker_os_peak_rss_bytes": peak_rss_bytes(),
            "applied_parameters": request["parameters"],
            "model_vram_mib": 0,
            "backend": "onnx-cpu",
            "internal_trace": getattr(engine, "trace", None),
            "adapter_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        }
        write_result(Path(sys.argv[2]), result)
    finally:
        engine.close()


if __name__ == "__main__":
    main()
