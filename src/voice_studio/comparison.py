import csv
import json
import time
import uuid
from pathlib import Path

import psutil

from .artifacts import write_json
from .compute import ResourceLimitError
from .library import VoiceLibrary
from .resources import preflight


def compare_voices(service, voice_ids, text):
    if not 1 <= len(voice_ids) <= 5 or len(set(voice_ids)) != len(voice_ids):
        raise ValueError("Choose 1..5 distinct voices; no implicit substitutions")
    library = VoiceLibrary(service)
    for voice_id in voice_ids:
        request, _ = library._preview_request(voice_id, text)
    preflight(service.settings, 64 * 1024**2)
    directory = service.settings.assets / "evidence/phase2/comparisons" / uuid.uuid4().hex
    directory.mkdir(parents=True)
    results = []
    started = time.perf_counter()
    for voice_id in voice_ids:
        voice = service.registry.voice(voice_id)
        model = service.registry.model(voice.model_id)
        reviews = service.registry.reviews(voice_id)
        row = {
            "voice_id": voice_id,
            "name": voice.name,
            "engine": model.engine,
            "model_revision": model.revision,
            "owner_rating": reviews[0]["mean"] if reviews else None,
            "owner_review_id": reviews[0]["id"] if reviews else None,
        }
        try:
            # A blocked preview creates no durable failed job. Cached valid audio needs no model RAM.
            if not library.existing_preview(voice_id, text):
                available = psutil.virtual_memory().available
                required = model.capabilities.min_ram_mib * 1024**2
                if available < required:
                    raise ResourceLimitError(available, required)
            result = library.preview(voice_id, text)
            row.update(
                status="SUCCEEDED",
                audio=result["audio"],
                job_id=result["job_id"],
                audio_seconds=result["quality"]["duration_seconds"],
                sample_rate=result["quality"]["sample_rate"],
                inference_seconds=result["metrics"]["inference_seconds"],
                load_seconds=result["metrics"].get("load_seconds", 0),
                rtf=result["metrics"]["rtf"],
                peak_worker_rss_bytes=result["metrics"].get("peak_worker_rss_bytes"),
                applied_parameters=result["applied_parameters"],
                preview_reused=result["preview_reused"],
                engine_configuration=result["metrics"].get("engine_configuration", {}),
            )
        except (OSError, ValueError, RuntimeError, MemoryError) as exc:
            row.update(
                status="BLOCKED_OR_FAILED",
                error=str(exc),
                resource_snapshot=getattr(exc, "snapshot", None),
                audio=None,
            )
        results.append(row)
        write_json(directory / "comparison.json", {"status": "RUNNING", "text": text, "results": results})
    columns = [
        "voice_id",
        "name",
        "engine",
        "model_revision",
        "status",
        "audio_seconds",
        "sample_rate",
        "load_seconds",
        "inference_seconds",
        "rtf",
        "peak_worker_rss_bytes",
        "owner_rating",
        "preview_reused",
        "applied_parameters",
        "audio",
        "error",
    ]
    csv_path = directory / "comparison.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for result in results:
            cells = {
                k: (json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v)
                for k, v in result.items()
            }
            for key, value in cells.items():
                if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
                    cells[key] = "'" + value
            writer.writerow(cells)
    output = {
        "status": "PASS" if all(r["status"] == "SUCCEEDED" for r in results) else "PARTIAL",
        "text": text,
        "voice_ids": voice_ids,
        "results": results,
        "wall_seconds": time.perf_counter() - started,
        "voice_quality_approval": "PENDING_OWNER_REVIEW",
        "csv": str(csv_path),
        "json": str(directory / "comparison.json"),
    }
    write_json(directory / "comparison.json", output)
    return output


def run_configured_benchmark(service, configuration):
    path = Path(configuration).resolve()
    config = json.loads(path.read_text(encoding="utf-8"))
    voices = config["voice_ids"]
    if (
        not 1 <= config["maximum_voices"] <= 5
        or not 1 <= len(voices) <= config["maximum_voices"]
        or len(set(voices)) != len(voices)
    ):
        raise ValueError("Benchmark configuration must explicitly select at most five distinct voices")
    corpus_path = (path.parent / config["corpus"]).resolve()
    if not corpus_path.is_relative_to(path.parent):
        raise ValueError("Corpus must remain within configuration directory")
    cases = json.loads(corpus_path.read_text(encoding="utf-8"))["cases"]
    if len(cases) != 8 or len({c["id"] for c in cases}) != 8:
        raise ValueError("Benchmark requires eight distinct corpus cases")
    # Validate the entire configuration before producing any audio.
    for case in cases:
        for voice in voices:
            VoiceLibrary(service)._preview_request(voice, case["text"])
    output = {"configuration": config, "cases": [], "voice_quality_approval": "PENDING_OWNER_REVIEW"}
    target = service.settings.assets / "evidence/phase2/configured-benchmark.json"
    for case in cases:
        result = compare_voices(service, voices, case["text"])
        output["cases"].append({"id": case["id"], "category": case["category"], **result})
        write_json(target, output)
    output["status"] = "PASS" if all(c["status"] == "PASS" for c in output["cases"]) else "PARTIAL"
    write_json(target, output)
    return output
