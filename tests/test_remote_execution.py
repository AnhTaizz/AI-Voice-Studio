import copy
import io
import json
import math
import wave
import zipfile
from array import array

import pytest
from fastapi.testclient import TestClient

from voice_studio.contracts import SynthesisRequest
from voice_studio.direction_service import DirectionStudio
from voice_studio.gemini_provider import GeminiTextProvider
from voice_studio.model_manager import read_lock, register_model
from voice_studio.production import cache_identity
from voice_studio.quality_service import QualityStudio
from voice_studio.remote_contract import BACKEND, read_bundle, verify_request
from voice_studio.remote_service import RemoteExecution, gpu_profile
from voice_studio.remote_study import prepare_study, reconcile_study
from voice_studio.resources import sha256
from voice_studio.web_api import create_app
from voice_studio.workspace import Workspace, fingerprint


def setup(service, text="Mai nhìn dòng sông. Một ngày bình yên lại đến."):
    register_model(service.registry, read_lock("vieneu-turbo-fp32"))
    w = Workspace(service)
    p = w.create("Remote test fixture only", text, "turbo-ngoc-huyen", limit=40)
    remote = RemoteExecution(w)
    return w, p, remote


def wav():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as output:
        output.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        output.writeframes(array("h", (int(4000 * math.sin(i * 0.1)) for i in range(4800))).tobytes())
    return stream.getvalue()


def bundle(tmp_path, transfer, *, count=None, change=None, extra=None):
    data = wav()
    import hashlib

    result = dict(
        version=1,
        transfer_id=transfer["id"],
        request_sha256=transfer["request_sha256"],
        execution=transfer["request"]["execution"],
        runtime=dict(
            backend=BACKEND,
            versions=gpu_profile()["runtime_versions"],
            cuda_device="MOCK GPU; not real execution",
            cuda_version="12.8",
        ),
        items=[
            dict(
                job_id=i["job_id"],
                input_sha256=i["input_sha256"],
                audio_sha256=hashlib.sha256(data).hexdigest(),
                metrics=dict(
                    inference_seconds=0.2,
                    audio_seconds=0.1,
                    peak_vram_bytes=1024,
                    wall_seconds=0.3,
                    gpu_used=True,
                ),
            )
            for i in transfer["request"]["items"][:count]
        ],
        benchmark=dict(note="MOCK metrics, no real GPU execution"),
    )
    if change:
        change(result)
    path = tmp_path / (fingerprint(result)[:16] + ".zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("result.json", json.dumps(result))
        for row in result["items"]:
            z.writestr("audio/" + row["job_id"] + ".wav", data)
        if extra:
            z.writestr(*extra)
    return path


def test_request_binding_pending_jobs_new_cohort_and_cache_identity(service):
    w, p, remote = setup(service)
    before = copy.deepcopy(w.get(p["id"]))
    t = remote.prepare(p["id"], "fixture-preparation")
    assert remote.prepare(p["id"], "fixture-preparation")["id"] == t["id"]
    assert verify_request(t["request"]) == t["request_sha256"]
    assert w.get(p["id"]) == before
    assert all(service.registry.job(i["job_id"])["status"] == "pending" for i in t["request"]["items"])
    i = t["request"]["items"][0]
    r = SynthesisRequest(**i["request"])
    model, voice, _ = service._context(r, dispatch=False)
    local = SynthesisRequest(r.text, r.voice_id, parameters=r.parameters)
    assert cache_identity(r, model, voice) != cache_identity(local, model, voice)
    assert t["request"]["execution"]["cohort"]
    assert w.get(t["project_id"])["segments"][0]["current"] is None


def test_partial_import_duplicate_completion_and_recovery_without_overwrite(service, tmp_path, monkeypatch):
    w, p, remote = setup(service)
    t = remote.prepare(p["id"], "partial-import")
    partial = bundle(tmp_path, t, count=1)
    first = remote.import_result(t["id"], partial)
    assert first["status"] == "partial" and first["progress"]["imported"] == 1
    segment = w.get(t["project_id"])["segments"][0]
    path = service._output(segment["job_id"]) / "narration.wav"
    before = (sha256(path), path.stat().st_mtime_ns)
    remote.import_result(t["id"], partial)
    assert (sha256(path), path.stat().st_mtime_ns) == before
    assert len(w.get(t["project_id"])["segments"][0]["versions"]) == 1
    assert service.registry.job(segment["job_id"])["attempts"] == 1
    complete = bundle(tmp_path, t)
    assert remote.import_result(t["id"], complete)["status"] == "completed"
    assert w.get(p["id"])["exports"] == []
    assert all(w.valid(s) for s in w.get(t["project_id"])["segments"])


@pytest.mark.parametrize("damage", ["hash", "identity", "runtime", "metrics", "path", "duplicate"])
def test_untrusted_remote_bundles_rejected_before_production_changes(service, tmp_path, damage):
    w, p, remote = setup(service)
    t = remote.prepare(p["id"], "bad-" + damage)

    def change(value):
        if damage == "hash":
            value["items"][0]["audio_sha256"] = "0" * 64
        if damage == "identity":
            value["request_sha256"] = "0" * 64
        if damage == "runtime":
            value["runtime"]["versions"] = {}
        if damage == "metrics":
            value["items"][0]["metrics"]["inference_seconds"] = float("nan")
        if damage == "duplicate":
            value["items"].append(value["items"][0])

    path = bundle(tmp_path, t, change=change, extra=("../escape.txt", "unsafe") if damage == "path" else None)
    with pytest.raises(ValueError):
        remote.import_result(t["id"], path)
    assert all(s["current"] is None for s in w.get(t["project_id"])["segments"])
    assert all(service.registry.job(i["job_id"])["attempts"] == 0 for i in t["request"]["items"])


def test_stale_segment_and_resolved_direction_refused(service, tmp_path):
    w, p, remote = setup(service)
    t = remote.prepare(p["id"], "stale-source")
    changed = w.get(t["project_id"])
    changed["segments"][0]["spoken"] += " changed"
    w.save(changed)
    with pytest.raises(ValueError, match="Production changed"):
        remote.import_result(t["id"], bundle(tmp_path, t))
    assert service.registry.job(t["request"]["items"][0]["job_id"])["attempts"] == 0


def test_late_duplicate_conflict_refuses_entire_subset_before_new_claims(service, tmp_path):
    import hashlib

    w, p, remote = setup(service)
    t = remote.prepare(p["id"], "late-conflicting-duplicate")
    remote.import_result(t["id"], bundle(tmp_path, t, count=1))
    path = bundle(tmp_path, t)
    with zipfile.ZipFile(path) as archive:
        contents = {e.filename: archive.read(e) for e in archive.infolist()}
    value = json.loads(contents["result.json"])
    old = value["items"][0]
    name = "audio/" + old["job_id"] + ".wav"
    changed = bytearray(contents[name])
    changed[44:46] = b"\x01\x00"  # Still a valid non-silent PCM16 WAV, different content.
    contents[name] = bytes(changed)
    old["audio_sha256"] = hashlib.sha256(changed).hexdigest()
    value["items"] = value["items"][1:] + [old]  # A new item precedes the conflicting duplicate.
    contents["result.json"] = json.dumps(value).encode()
    conflict = tmp_path / "valid-wav-conflicting-completion.zip"
    with zipfile.ZipFile(conflict, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in contents.items():
            archive.writestr(name, data)
    with pytest.raises(ValueError, match="Existing audio differs"):
        remote.import_result(t["id"], conflict)
    project = w.get(t["project_id"])
    assert sum(bool(s["current"]) for s in project["segments"]) == 1
    assert service.registry.job(t["request"]["items"][1]["job_id"])["attempts"] == 0


def test_import_crash_window_reconciles_actual_audio_once(service, tmp_path, monkeypatch):
    w, p, remote = setup(service, "Mai mỉm cười.")
    t = remote.prepare(p["id"], "crash-recovery")
    path = bundle(tmp_path, t)
    original = service._finalize
    calls = []

    def fail_once(*args, **kwargs):
        result = original(*args, **kwargs)
        if not calls:
            calls.append(True)
            raise RuntimeError("fixture death after atomic finalization")
        return result

    monkeypatch.setattr(service, "_finalize", fail_once)
    with pytest.raises(RuntimeError):
        remote.import_result(t["id"], path)
    assert remote.import_result(t["id"], path)["status"] == "completed"
    job = service.registry.job(t["request"]["items"][0]["job_id"])
    assert job["attempts"] == 1 and job["status"] == "succeeded"


def test_interrupted_import_recovery_respects_live_lease(service):
    from voice_studio.resources import exclusive_lock

    w, p, remote = setup(service)
    t = remote.prepare(p["id"], "dead-import")
    t.update(status="importing", owner="fixture-dead-process")
    remote.store.put("remote_transfer", t["id"], t)
    lock = w.settings.assets / "locks/remote-import" / (t["id"] + ".lock")
    with exclusive_lock(lock):
        assert RemoteExecution(w).get(t["id"])["status"] == "importing"
    recovered = RemoteExecution(w).get(t["id"])
    assert recovered["status"] == "interrupted" and recovered["owner"] is None
    assert all(service.registry.job(i["job_id"])["attempts"] == 0 for i in t["request"]["items"])


def test_saved_study_gpu_cohort_is_separate_and_b_reuses_gpu_a(service, tmp_path):
    w, p, remote = setup(service)
    quality = QualityStudio(w, remote.store)
    old = quality.prepare(
        dict(text="Mai nhìn dòng sông.\n\nCô khẽ mỉm cười.", voice_id="turbo-ngoc-huyen"),
        "old-study",
        "storytelling",
    )
    director = DirectionStudio(w, remote.store, GeminiTextProvider(remote.store))
    # Legacy saved studies bind their identity through the first frozen production.
    old.pop("configuration", None)
    old["variants"][0]["project_id"] = p["id"]
    remote.store.put("run", old["id"], old)
    cohort = prepare_study(remote, director, old["id"])
    assert cohort["id"] != old["id"] and len(cohort["transfers"]) == 4
    assert prepare_study(remote, director, old["id"])["id"] == cohort["id"]
    for key in cohort["transfers"]:
        remote.import_result(key, bundle(tmp_path, remote.get(key)))
        reconcile_study(remote, cohort["id"])
    finished = remote.store.get("run", cohort["id"])
    assert finished["status"] == "succeeded"
    assert fingerprint(remote.store.get("run", old["id"])) == fingerprint(old)
    assert finished["variants"][1]["metrics"]["raw_audio_reused"]
    assert finished["owner_review"] is None
    before = len(service.registry.jobs())
    reconcile_study(remote, cohort["id"])
    assert len(service.registry.jobs()) == before


def test_local_budget_config_preserves_ledger_and_no_network_startup(service):
    app = create_app(service, legacy=False)
    store = app.state.remote.store
    events = [dict(time=12345, tokens=99)]
    store.put("provider_policy", "gemini", dict(basis="explicit_owner_free_tier_confirmation"))
    store.put("provider_budget", "gemini", events)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/providers/gemini/local-budget",
            headers={"X-Studio-Client": "web"},
            json=dict(rpm=2, tpm=20000, rpd=6),
        )
        assert response.status_code == 200 and response.json()["ledger_reset"] is False
        assert store.get("provider_budget", "gemini") == events
        assert client.get("/api/v1/compute").json()["providers"][2]["status"] == "EXPERIMENTAL"
        assert not any(
            p["real_gpu_execution_verified"] for p in client.get("/api/v1/compute").json()["providers"]
        )


def test_legacy_requests_without_execution_field_remain_reusable(service):
    r = SynthesisRequest("Fixture test tone.", "mock-tone")
    result = service.generate(r)
    job = service.registry.job(result["job_id"])
    payload = job["request"]
    payload.pop("execution", None)
    with service.registry.connect() as db:
        db.execute("UPDATE jobs SET request=? WHERE id=?", (json.dumps(payload), job["id"]))
    assert service.generate(r, job_id=job["id"])["job_id"] == job["id"]


def test_bad_zip_secret_echo_not_exposed(service, tmp_path, monkeypatch):
    _, p, remote = setup(service)
    t = remote.prepare(p["id"], "secret-output")
    sentinel = "fixture-secret-never-expose-12345"
    monkeypatch.setenv("GEMINI_API_KEY", sentinel)
    path = bundle(tmp_path, t, change=lambda value: value["runtime"].update(cuda_device=sentinel))
    with pytest.raises(ValueError, match="credential"):
        read_bundle(path)


def test_gpu_runner_reuses_model_commits_each_item_and_resumes_with_fake_sessions(
    service, tmp_path, monkeypatch
):
    import sys
    from types import SimpleNamespace

    from voice_studio.gpu_runner import run_gpu

    _, p, remote = setup(service)
    t = remote.prepare(p["id"], "fake-gpu-runner")
    monkeypatch.setattr(
        "voice_studio.gpu_runner.psutil.virtual_memory", lambda: SimpleNamespace(available=16 * 1024**3)
    )
    monkeypatch.setattr(
        "voice_studio.gpu_runner.psutil.disk_usage", lambda p: SimpleNamespace(free=50 * 1024**3)
    )

    def write(path, samples, rate, subtype):
        with wave.open(path, "wb") as out:
            out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            out.writeframes(array("h", samples).tobytes())

    monkeypatch.setitem(sys.modules, "soundfile", SimpleNamespace(write=write))
    loads = []
    calls = []

    class Fake:
        def __init__(self, assets):
            loads.append(True)
            self.versions = gpu_profile()["runtime_versions"]
            self.torch = SimpleNamespace(
                version=SimpleNamespace(cuda="12.8"),
                cuda=SimpleNamespace(
                    get_device_name=lambda n: "MOCK GPU",
                    synchronize=lambda: None,
                    reset_peak_memory_stats=lambda: None,
                    max_memory_allocated=lambda: 1024,
                ),
            )

        def infer(self, item):
            calls.append(item["job_id"])
            if len(calls) == 2:
                raise RuntimeError("mock worker interruption")
            return [int(4000 * math.sin(i * 0.1)) for i in range(4800)]

        def close(self):
            pass

    output = tmp_path / "gpu-output"
    with pytest.raises(RuntimeError, match="interruption"):
        run_gpu(t["request"], tmp_path, output, backend_factory=Fake)
    partial = run_gpu(t["request"], tmp_path, output, backend_factory=Fake, pack_only=True)
    assert len(read_bundle(partial)["items"]) == 1
    assert len(loads) == 1
    result = run_gpu(t["request"], tmp_path, output, backend_factory=Fake)
    assert len(read_bundle(result)["items"]) == len(t["request"]["items"])
    assert len(loads) == 2 and calls.count(t["request"]["items"][0]["job_id"]) == 1
    run_gpu(t["request"], tmp_path, output, backend_factory=Fake)
    assert len(loads) == 2


def test_gpu_profile_locks_source_and_disallows_unsafe_loading():
    import ast
    from pathlib import Path

    root = Path(__file__).parents[1]
    profile = gpu_profile()
    assert profile["runtime_versions"]["transformers"] == "4.57.6"
    assert profile["runtime_versions"]["huggingface-hub"] == "0.36.0"
    assert profile["linux_environment_verified"] is False
    assert next(f for f in profile["files"] if f["name"] == "gpu/model.safetensors")["bytes"] == 247974928
    source = (root / "src/voice_studio/gpu_backend.py").read_text()
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            assert not isinstance(node.func, ast.Attribute) or node.func.attr not in (
                "from_pretrained",
                "load",
            )
            assert not any(k.arg == "trust_remote_code" for k in node.keywords)


def test_explicit_direction_smoke_retry_cannot_overwrite_owner_edits(service):
    from test_credentials_gemini import FakeGemini, config

    from voice_studio.intelligence_schema import SMOKE_TEXT
    from voice_studio.voice_direction import local_directions

    w = Workspace(service)
    remote = RemoteExecution(w)
    client = GeminiTextProvider(remote.store, config(), FakeGemini())
    d = DirectionStudio(w, remote.store, client)
    binding = d.binding(SMOKE_TEXT, "mock-tone")
    first = d.create(binding, "gemini")  # Fake output is a Builder schema; records local fallback.
    assert first["provider"] == "local"
    changed = copy.deepcopy(first["directions"])
    changed["segments"][0]["confidence"] = 99
    d.edit(first["id"], 1, changed)
    before = len(client.transport.calls)
    client.transport.output = local_directions(binding["sources"])
    kept = d.create(binding, "gemini", retry_local_fallback=True)
    assert kept["revision"] == 2 and kept["directions"]["segments"][0]["confidence"] == 99
    assert len(client.transport.calls) == before
