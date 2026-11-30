import pytest

from voice_studio.engine_catalog import runtime_packages
from voice_studio.portable_inference import completed_receipt, validate_manifest
from voice_studio.workspace import fingerprint


def test_portable_gpu_and_identity_fail_closed_before_execution(service, tmp_path):
    model = service.registry.model("vieneu-nano")
    voice = next(v for v in service.registry.voices() if v.model_id == model.id)
    manifest = dict(
        version=1,
        backend="pytorch-cuda",
        voice_id=voice.id,
        model_revision=model.revision,
        runtime_version=model.runtime_version,
        items=[dict(id="case", text="Xin chào.", parameters={})],
    )
    with pytest.raises(ValueError, match="GPU_NOT_READY"):
        validate_manifest(manifest, service.registry)
    target = tmp_path / "case.wav"
    target.write_bytes(b"orphan")
    with pytest.raises(ValueError, match="orphan"):
        completed_receipt(target, fingerprint(manifest))


def test_portable_batch_resumes_committed_items_and_rejects_corruption(service, monkeypatch):
    from voice_studio.artifacts import write_json
    from voice_studio.audio import inspect_wav
    from voice_studio.portable_inference import run_batch
    from voice_studio.resources import sha256

    model = service.registry.model("vieneu-nano")
    voice = next(v for v in service.registry.voices() if v.model_id == model.id)
    manifest = dict(
        version=1,
        backend="onnx-cpu",
        voice_id=voice.id,
        model_revision=model.revision,
        runtime_version=model.runtime_version,
        items=[dict(id=key, text="Xin chào.", parameters={}) for key in ("one", "two")],
    )
    monkeypatch.setattr(
        "voice_studio.portable_inference.verify_bundle", lambda *args: service.settings.assets
    )
    monkeypatch.setattr(
        "voice_studio.portable_inference.runtime_fingerprint", lambda *args: "fixture-runtime"
    )
    monkeypatch.setattr(
        "voice_studio.portable_inference.psutil.virtual_memory",
        lambda: type("RAM", (), {"available": 8 * 1024**3})(),
    )
    seen = []

    class Batch:
        def __init__(self, settings):
            pass

        def run_payload(self, payload, root, timeout):
            for row in payload["items"]:
                seen.append(row["id"])
                target = root / (row["id"] + ".wav")
                service.engines["mock"].synthesize(None, None, None, target)
                write_json(
                    target.with_suffix(".receipt.json"),
                    dict(
                        request_sha256=row["request_sha256"],
                        audio_sha256=sha256(target),
                        audio_seconds=inspect_wav(target)["duration_seconds"],
                    ),
                )
                if len(seen) == 1:
                    raise RuntimeError("fixture worker death after first receipt")
            return {"load_seconds": 0, "inference_seconds": 0}

    key = "f" * 32
    with pytest.raises(RuntimeError, match="worker death"):
        run_batch(service.settings, service.registry, manifest, key, execute=True, runner_factory=Batch)
    report = run_batch(service.settings, service.registry, manifest, key, execute=True, runner_factory=Batch)
    assert seen == ["one", "two"] and report["reused"] == 1 and report["completed"] == 2
    assert run_batch(service.settings, service.registry, manifest, key)["remaining"] == 0
    target = service.settings.assets / "evidence/portable" / key / "one.wav"
    target.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="mismatch"):
        run_batch(service.settings, service.registry, manifest, key, execute=True, runner_factory=Batch)
    assert seen == ["one", "two"]


def test_isolated_runtime_layout_supports_linux_and_rejects_ambiguity(tmp_path):
    root = tmp_path / "venv"
    packages = root / "lib/python3.11/site-packages"
    packages.mkdir(parents=True)
    assert runtime_packages(root / "bin/python") == packages
    (root / "lib/python3.12/site-packages").mkdir(parents=True)
    with pytest.raises(ValueError):
        runtime_packages(root / "bin/python")
