"""Read actual pinned SDK presets without downloading or assigning listening ratings."""

import html
import os
import uuid
from pathlib import Path

from .artifacts import atomic_text, write_json
from .contracts import SynthesisRequest
from .engines.vieneu import PiperEngine, VieneuNanoEngine, VieneuTurboEngine
from .model_manager import bundle_dir, read_lock, verify_bundle


def discover_voices(settings, registry, model_id="vieneu-nano"):
    lock = read_lock(model_id)
    directory = settings.assets / "evidence/discovery" / uuid.uuid4().hex
    engine_id = lock.get("engine", "vieneu-nano")
    cls = {"vieneu-nano": VieneuNanoEngine, "vieneu-turbo": VieneuTurboEngine, "piper": PiperEngine}[
        engine_id
    ]
    if engine_id == "piper":
        verify_bundle(settings, lock)
    result = cls(settings).run_payload(
        {
            "engine": engine_id,
            "model_dir": str(bundle_dir(settings, lock)),
            "engine_options": lock.get("engine_options", {}),
            "presets_file": lock.get("presets_file", "voices_v3_nano.json"),
            "operation": "discover",
            "runtime_version": lock["runtime_version"],
            "presets_sha256": lock["presets_sha256"],
        },
        directory,
    )
    if engine_id == "piper":
        if set(result["speakers"].values()) != {0} or len(lock["voices"]) != 1:
            raise ValueError("Piper speaker map differs from reviewed single-speaker manifest")
        result["presets"] = [
            {
                "name": lock["voices"][0]["name"],
                "gender": "unknown",
                "upstream_description": "Single speaker; no inferred gender/style",
            }
        ]
    declared = {voice["name"]: voice for voice in lock["voices"]}
    actual = {voice["name"]: voice for voice in result["presets"]}
    if actual.keys() != declared.keys():
        raise ValueError("Actual SDK preset list differs from reviewed manifest; explicit review required")
    for name, metadata in actual.items():
        voice = registry.voice(declared[name]["id"])
        if voice.model_revision != lock["revision"] or voice.version != lock["presets_sha256"]:
            raise ValueError("Registry voice is incompatible with installed preset")
        metadata.update(
            id=voice.id,
            voice_quality_approval="PENDING_OWNER_REVIEW",
            style_provenance="upstream label, not a listening assessment",
        )
        registry.record_discovery(voice.id, metadata)
    result["presets"] = list(actual.values())
    result["voice_quality_approval"] = "PENDING_OWNER_REVIEW"
    write_json(directory / "discovery.json", result)
    return result


def create_previews(settings, service, text):
    discovered = discover_voices(settings, service.registry)
    by_id = {voice["id"]: voice for voice in discovered["presets"]}
    preferred = ["nano-my-duyen", "nano-mai-anh", "nano-truc-ly", "nano-ai-han", "nano-xuan-tien"]
    selected = [by_id[key] for key in preferred if key in by_id and by_id[key]["gender"] == "female"][:5]
    directory = settings.assets / "evidence/phase1b/previews" / uuid.uuid4().hex
    directory.mkdir(parents=True)
    results = []
    for voice in selected:
        result = service.generate(
            SynthesisRequest(text, voice["id"], parameters={"seed": 0, "speed": 1.0}), use_cache=False
        )
        results.append({"voice": voice, "job": result})
    payload = {
        "voice_quality_approval": "PENDING_OWNER_REVIEW",
        "text": text,
        "parameters": {"seed": 0, "speed": 1.0},
        "count": len(results),
        "results": results,
    }
    write_json(directory / "previews.json", payload)
    cards = []
    for item in results:
        relative = os.path.relpath(Path(item["job"]["audio"]), directory).replace("\\", "/")
        cards.append(
            f"<article><h2>{html.escape(item['voice']['name'])}</h2>"
            f'<p>Chờ Project Owner nghe duyệt</p><audio controls preload="none" src="{relative}"></audio></article>'
        )
    page = (
        '<!doctype html><html lang="vi"><meta charset="utf-8"><title>AI Voice Studio — preview</title>'
        "<style>body{font:17px system-ui;max-width:840px;margin:40px auto;padding:0 20px}article{border-top:1px solid #ddd;padding:15px 0}audio{width:100%}</style>"
        "<h1>So sánh preset — cùng một văn bản</h1><p>Engineering checks không thay thế việc nghe duyệt chất lượng.</p>"
        f"<blockquote>{html.escape(text)}</blockquote>" + "".join(cards) + "</html>"
    )
    atomic_text(directory / "index.html", page)
    return {"index": str(directory / "index.html"), "manifest": str(directory / "previews.json"), **payload}
