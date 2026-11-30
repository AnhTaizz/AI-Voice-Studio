"""Portable execution identities and bounded data-only bundles. No provider calls."""

import json
import math
import re
import stat
import zipfile
from pathlib import Path

from .dotenv import reject_credentials
from .resources import sha256
from .text_intelligence import text_hash
from .workspace import fingerprint

BACKEND = "pytorch-cuda-fp32-onnx-codec-v1"
MAX_BUNDLE = 256 * 1024**2


def validate_execution(value):
    fields = {"version", "backend", "runtime_fingerprint", "artifact_fingerprint", "cohort"}
    if (
        not isinstance(value, dict)
        or set(value) != fields
        or type(value["version"]) is not int
        or value["version"] != 1
    ):
        raise ValueError("Execution envelope v1 required")
    if value["backend"] != BACKEND or any(
        not isinstance(value[k], str) or not re.fullmatch("[a-f0-9]{64}", value[k])
        for k in fields - {"version", "backend"}
    ):
        raise ValueError("Unsupported backend or execution fingerprint")
    return value


def safe_json(value):
    text = json.dumps(value, ensure_ascii=False, allow_nan=False)
    reject_credentials(text)
    return text


def read_bundle(path):
    """Never extract arbitrary paths. Bound count, uncompressed bytes, ratios and file kinds."""
    if Path(path).stat().st_size > MAX_BUNDLE:
        raise ValueError("Bundle exceeds 256 MiB")
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 162 or len({e.filename for e in entries}) != len(entries):
                raise ValueError("Too many or duplicate bundle members")
            if sum(e.file_size for e in entries) > MAX_BUNDLE:
                raise ValueError("Uncompressed bundle exceeds budget")
            for e in entries:
                if not re.fullmatch(r"result.json|audio/[a-f0-9]{32}\.wav", e.filename) or stat.S_ISLNK(
                    e.external_attr >> 16
                ):
                    raise ValueError("Unsafe bundle path/type")
                if (
                    e.file_size > 64 * 1024**2
                    or e.file_size > max(1, e.compress_size) * 500
                    or e.flag_bits & 1
                ):
                    raise ValueError("Bundle member too large/compressed/encrypted")
            value = json.loads(archive.read("result.json"))
            safe_json(value)
            if (
                not isinstance(value, dict)
                or set(value)
                != {"version", "transfer_id", "request_sha256", "execution", "runtime", "items", "benchmark"}
                or value["version"] != 1
            ):
                raise ValueError("Result envelope schema mismatch")
            validate_execution(value["execution"])
            runtime = value["runtime"]
            if not isinstance(runtime, dict) or set(runtime) != {
                "backend",
                "versions",
                "cuda_device",
                "cuda_version",
            }:
                raise ValueError("Unexpected runtime fields; no credentials accepted")
            if (
                not isinstance(runtime["cuda_device"], str)
                or not 1 <= len(runtime["cuda_device"]) <= 200
                or runtime["cuda_version"] != "12.8"
            ):
                raise ValueError("Invalid GPU runtime metadata")
            allowed_benchmark = {
                "load_seconds",
                "process_wall_seconds",
                "batch_size",
                "model_loads",
                "resumed_items",
                "note",
                "interrupted_before_benchmark",
                "audio_seconds",
                "inference_seconds",
                "inference_rtf",
                "generation_wall_rtf",
                "throughput_audio_seconds_per_generation_wall",
                "peak_torch_allocated_vram_bytes",
                "end_to_end_rtf",
                "transfer_overhead_seconds",
                "unmeasured",
            }
            if not isinstance(value["benchmark"], dict) or set(value["benchmark"]) - allowed_benchmark:
                raise ValueError("Unexpected benchmark fields")
            if not isinstance(value["items"], list) or not 1 <= len(value["items"]) <= 80:
                raise ValueError("Result needs 1..80 items")
            ids = set()
            expected = {"result.json"}
            for row in value["items"]:
                if (
                    set(row) != {"job_id", "input_sha256", "audio_sha256", "metrics"}
                    or not re.fullmatch("[a-f0-9]{32}", row["job_id"])
                    or row["job_id"] in ids
                ):
                    raise ValueError("Invalid/duplicate completed job")
                ids.add(row["job_id"])
                expected.add("audio/" + row["job_id"] + ".wav")
                for k in ("input_sha256", "audio_sha256"):
                    if not isinstance(row[k], str) or not re.fullmatch("[a-f0-9]{64}", row[k]):
                        raise ValueError("Invalid item checksum")
                metrics = row["metrics"]
                if not isinstance(metrics, dict) or set(metrics) != {
                    "inference_seconds",
                    "audio_seconds",
                    "peak_vram_bytes",
                    "wall_seconds",
                    "gpu_used",
                }:
                    raise ValueError("Unexpected metrics schema")
                if metrics["gpu_used"] is not True:
                    raise ValueError("GPU bundle cannot claim CPU output")
                for k in ("inference_seconds", "audio_seconds", "peak_vram_bytes", "wall_seconds"):
                    n = metrics[k]
                    if type(n) not in (int, float) or not math.isfinite(n) or not 0 <= n <= 10**12:
                        raise ValueError("Invalid metrics")
                if metrics["audio_seconds"] <= 0 or metrics["peak_vram_bytes"] <= 0:
                    raise ValueError("Missing real GPU/audio telemetry")
            if {e.filename for e in entries} != expected:
                raise ValueError("Unexpected or missing audio members")
            return value
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as error:
        raise ValueError("Invalid result archive") from error


def verify_request(request):
    safe_json(request)
    if request.get("version") != 1 or not re.fullmatch("[a-f0-9]{32}", request.get("transfer_id", "")):
        raise ValueError("Portable production request v1 required")
    validate_execution(request["execution"])
    if not isinstance(request["items"], list) or not 1 <= len(request["items"]) <= 80:
        raise ValueError("Request needs 1..80 segments")
    seen = set()
    for item in request["items"]:
        if fingerprint({k: v for k, v in item.items() if k != "input_sha256"}) != item["input_sha256"]:
            raise ValueError("Input checksum mismatch")
        for key in ("production_id", "segment_id", "job_id"):
            if not re.fullmatch("[a-f0-9]{32}", item[key]):
                raise ValueError("Unsafe production identity")
        if item["job_id"] in seen:
            raise ValueError("Duplicate job in request")
        seen.add(item["job_id"])
        from .contracts import Capabilities, Model, SynthesisRequest, Voice

        model = Model(**{**item["model"], "capabilities": Capabilities(**item["model"]["capabilities"])})
        voice = Voice(**item["voice"])
        synthesis = SynthesisRequest(**item["request"])
        synthesis.validate(model, voice)
        if synthesis.text != item["spoken"] or synthesis.execution != request["execution"]:
            raise ValueError("Resolved request differs from portable segment/execution")
        if (
            text_hash(item["original"]) != item["original_text_hash"]
            or text_hash(item["spoken"]) != item["spoken_text_hash"]
        ):
            raise ValueError("Source text checksum mismatch")
    return fingerprint(request)


def verify_assets(root, profile):
    for entry in profile["files"]:
        name = entry["name"]
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+", name) or ".." in name.split("/") or name.startswith("/"):
            raise ValueError("Unsafe pinned asset path")
        path = root / name
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_size != entry["bytes"]
            or sha256(path) != entry["sha256"]
        ):
            raise ValueError("Pinned GPU artifact missing/corrupt: " + name)
