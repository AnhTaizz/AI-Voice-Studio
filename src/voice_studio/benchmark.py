"""Small local diagnostic session, deliberately separate from production job lifecycle."""

import time
import uuid
import wave
from pathlib import Path

import psutil

from .artifacts import atomic_text, write_json
from .audio import inspect_wav
from .contracts import SynthesisRequest
from .engines.vieneu import VieneuNanoEngine
from .model_manager import read_lock, verify_bundle
from .production import ProductionService
from .resources import exclusive_lock, preflight, sha256


def split_text(text, limit=140):
    segments, words = [], []
    for word in text.split():
        if len(word) > limit:
            raise ValueError("A word exceeds the benchmark segment limit")
        if words and len(" ".join([*words, word])) > limit:
            segments.append(" ".join(words))
            words = []
        words.append(word)
    if words:
        segments.append(" ".join(words))
    if not segments:
        raise ValueError("Empty benchmark script")
    return segments


def concatenate(paths, target, gap_seconds=0.2):
    temporary = target.with_name(target.stem + ".pending.wav")
    timestamps, position = [], 0
    with wave.open(str(temporary), "wb") as output:
        output.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for index, path in enumerate(paths):
            quality = inspect_wav(path)
            if quality["sample_rate"] != 24000:
                raise ValueError("Unexpected segment format")
            if index:
                output.writeframes(b"\x00\x00" * round(24000 * gap_seconds))
                position += gap_seconds
            with wave.open(str(path), "rb") as segment:
                output.writeframes(segment.readframes(segment.getnframes()))
            timestamps.append(
                {"segment": index, "start": position, "end": position + quality["duration_seconds"]}
            )
            position += quality["duration_seconds"]
    temporary.replace(target)
    return timestamps


def run_baseline(settings, short_text, long_text):
    preflight(settings, 64 * 1024**2)
    directory = settings.assets / "evidence/phase1b/benchmark" / uuid.uuid4().hex
    directory.mkdir(parents=True)
    report = {
        "engineering_status": "RUNNING",
        "voice_quality_approval": "PENDING_OWNER_REVIEW",
        "scope": "one short diagnostic, not 30-60 minute production validation",
        "cold_definition": "fresh subprocess; OS disk cache was not flushed",
        "errors": [],
    }
    atomic_text(directory / "script.original.txt", long_text)
    started = time.perf_counter()
    try:
        service = ProductionService(settings)
        production = [
            service.generate(SynthesisRequest(short_text, "nano-minh-quan"), use_cache=False)
            for _ in range(3)
        ]
        report["fresh_worker_production_runs"] = production
        segments = split_text(long_text)
        items = [{"id": "warmup" if i == 0 else f"warm-{i}", "text": short_text} for i in range(3)]
        items += [{"id": f"long-{i:04d}", "text": text} for i, text in enumerate(segments)]
        for item in items:
            item.update(
                voice="Minh Quân", parameters={"seed": 0}, target=str(directory / (item["id"] + ".wav"))
            )
        lock = read_lock()
        with exclusive_lock(settings.assets / "locks/local.lock"):
            preflight(settings, 64 * 1024**2)
            available = psutil.virtual_memory().available
            if available < 768 * 1024**2:
                raise MemoryError("Insufficient RAM for the diagnostic worker")
            payload = {
                "operation": "benchmark",
                "items": items,
                "threads": settings.threads,
                "model_dir": str(verify_bundle(settings)),
                "runtime_version": lock["runtime_version"],
                "presets_sha256": lock["presets_sha256"],
            }
            session = VieneuNanoEngine(settings).run_payload(payload, directory / "session", timeout=360)
        assert session["complete"]
        assert set(session["engine_preset_names"]) == {v["name"] for v in lock["voices"]}
        for item in session["items"]:
            inspect_wav(Path(item["audio"]))
        long_items = [item for item in session["items"] if item["id"].startswith("long-")]
        paths = [Path(item["audio"]) for item in long_items]
        audio = directory / "narration.wav"
        timestamps = concatenate(paths, audio)
        quality = inspect_wav(audio)
        speech_seconds = sum(item["audio_seconds"] for item in long_items)
        inference = sum(item["inference_seconds"] for item in long_items)
        report.update(
            session=session,
            available_ram_before_session_bytes=available,
            warm_runs=[item for item in session["items"] if item["id"].startswith("warm-")],
            long_script={
                "audio": str(audio),
                "segments": len(long_items),
                "speech_audio_seconds": speech_seconds,
                "assembled_audio_seconds": quality["duration_seconds"],
                "inference_seconds": inference,
                "rtf_speech_only": inference / speech_seconds,
                "gap_seconds": 0.2,
                "audio_sha256": sha256(audio),
                "target_60_to_120_seconds_met": 60 <= quality["duration_seconds"] <= 120,
            },
            total_wall_seconds=time.perf_counter() - started,
        )
        write_json(
            directory / "timestamps.json",
            {"level": "segment", "alignment_performed": False, "segments": timestamps},
        )
        write_json(directory / "segments.json", segments)
        write_json(directory / "quality_report.json", quality)
        report["engineering_status"] = (
            "PASS" if report["long_script"]["target_60_to_120_seconds_met"] else "TARGET_NOT_MET"
        )
        write_json(directory / "benchmark.json", report)
        return {"report": str(directory / "benchmark.json"), **report}
    except Exception as exc:
        report.update(engineering_status="FAIL", errors=[str(exc)])
        write_json(directory / "benchmark.json", report)
        raise
