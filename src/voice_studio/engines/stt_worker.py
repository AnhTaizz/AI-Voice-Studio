"""Offline CPU-only faster-whisper worker. Local normalized WAVs; no API or model fallback."""

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import sys
import time
import traceback
import wave
from pathlib import Path


def write(path, value):
    tmp = path.with_suffix(".part")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    lock = request["lock"]
    spec = importlib.util.spec_from_file_location("guard", Path(__file__).with_name("vieneu_worker.py"))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    guard.guard_parent(request["parent_identity"])
    for name, version in lock["packages"].items():
        if importlib.metadata.version(name) != version:
            raise ValueError("Pinned STT dependency differs: " + name)
    packages = Path(sys.prefix) / "Lib/site-packages"
    for name, checksum in lock["sdk_sources"].items():
        if digest(packages / name) != checksum:
            raise ValueError("Pinned STT loader source changed: " + name)
    model = Path(request["model_dir"])
    for row in lock["files"]:
        path = model / row["name"]
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise ValueError("STT model checksum changed: " + row["name"])
    from faster_whisper import WhisperModel

    started = time.perf_counter()
    engine = WhisperModel(
        str(model), device="cpu", compute_type="int8", cpu_threads=2, num_workers=1, local_files_only=True
    )
    loaded = time.perf_counter() - started
    write(out / "ready.json", dict(device="cpu", compute_type="int8", load_seconds=loaded))
    for i, item in enumerate(request["items"]):
        if Path(request["cancel_file"]).exists():
            break
        try:
            source = Path(item["audio"])
            if digest(source) != item["audio_sha256"]:
                raise ValueError("STT input audio checksum changed")
            with wave.open(str(source), "rb") as audio:
                duration = audio.getnframes() / audio.getframerate()
                if audio.getnchannels() != 1 or audio.getsampwidth() != 2 or not 0 < duration <= 120.01:
                    raise ValueError("STT requires a bounded mono PCM16 corpus clip")
            began = time.perf_counter()
            segments, info = engine.transcribe(
                str(source),
                language=None if item["language"] == "auto" else item["language"],
                **lock["options"],
            )
            rows = []
            for segment in segments:
                rows.append(
                    dict(
                        start=segment.start,
                        end=segment.end,
                        text=segment.text,
                        words=[
                            dict(start=w.start, end=w.end, word=w.word, probability=w.probability)
                            for w in segment.words or []
                        ],
                        no_speech_probability=segment.no_speech_prob,
                    )
                )
            elapsed = time.perf_counter() - began
            value = dict(
                cache_key=item["cache_key"],
                audio_sha256=item["audio_sha256"],
                model_revision=lock["revision"],
                language=info.language,
                language_probability=info.language_probability,
                text="".join(s["text"] for s in rows).strip(),
                segments=rows,
                audio_seconds=duration,
                metrics=dict(
                    inference_seconds=elapsed,
                    load_seconds=loaded if i == 0 else 0,
                    rtf=elapsed / duration,
                    device="cpu",
                    compute_type="int8",
                    worker_os_peak_rss_bytes=guard.peak_rss_bytes(),
                ),
                origin="automatic",
                owner_approved=False,
            )
            value["worker_result_sha256"] = hashlib.sha256(
                json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
            ).hexdigest()
            write(Path(item["receipt"]), value)
        except Exception as exc:
            write(
                out / (item["id"] + ".error.json"),
                dict(
                    stage="transcribe",
                    exception_type=type(exc).__name__,
                    exception=str(exc),
                    traceback=traceback.format_exc(),
                ),
            )
        write(out / "progress.json", dict(completed=i + 1, total=len(request["items"]), stage="transcribe"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        write(
            Path(sys.argv[2]) / "failure.json",
            dict(
                stage="import_or_model_load",
                exception_type=type(exc).__name__,
                exception=str(exc),
                traceback=traceback.format_exc(),
            ),
        )
        raise
