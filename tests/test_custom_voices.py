"""Real media/SQLite contract tests; synthetic tone and mocked enrollment are NOT voice cloning."""

import hashlib
import io
import json
import math
import shutil
import wave
from array import array
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from voice_studio.artifacts import write_json
from voice_studio.contracts import SynthesisRequest
from voice_studio.custom_voice_backend import load_voice_reference, validate_codes
from voice_studio.custom_voices import CUSTOM_MODEL, VoiceCorpus, digest
from voice_studio.production import cache_identity
from voice_studio.resources import sha256
from voice_studio.web_api import create_app
from voice_studio.workspace import Workspace

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg"), reason="Requires existing local FFmpeg, no download"
)


def tone(seconds=4):
    data = io.BytesIO()
    with wave.open(data, "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        w.writeframes(
            array(
                "h",
                (int(5000 * math.sin(i * 0.03 + i * i * 0.00000001)) for i in range(int(48000 * seconds))),
            ).tobytes()
        )
    return data.getvalue()


def consent():
    return dict(
        name="Technical fixture",
        rights=dict(
            source="Generated test tone; no human speech",
            speaker="synthetic-fixture",
            evidence="Technical fixture only; no cloning/training or listening claim",
            store=True,
            clone=True,
            commercial=False,
            training=False,
        ),
    )


def prepared(service, tmp_path):
    studio = VoiceCorpus(service)
    profile = studio.create(consent())
    source = tmp_path / "input.wav"
    source.write_bytes(tone())
    row = studio.import_audio(profile["id"], "tone.wav", source)
    return studio, profile["id"], row, source


def test_raw_qc_corpus_versions_and_immutable_single_speaker_dataset(service, tmp_path):
    studio, key, audio, source = prepared(service, tmp_path)
    assert (service.settings.assets / audio["raw_path"]).read_bytes() == source.read_bytes()
    assert audio["source_sha256"] == sha256(source)
    assert audio["quality"]["sample_rate"] == 48000 and audio["quality"]["silence_fraction"] < 0.1
    clip = studio.clip(
        key,
        dict(
            audio_id=audio["id"],
            start=0.2,
            end=3.7,
            transcript="Manual fixture transcript",
            style="narration",
        ),
    )
    first = studio.freeze(key)
    manifest = studio.folder(key) / "datasets" / first["dataset_version"][:24] / "manifest.json"
    original = manifest.read_bytes()
    updated = studio.update_clip(
        key, clip["id"], dict(version=1, transcript="Edited manual transcript", style="thought")
    )
    assert updated["version"] == 2
    assert manifest.read_bytes() == original
    second = studio.freeze(key)
    assert first["dataset_version"] != second["dataset_version"]
    assert second["training_authorized"] is False
    assert first["clips"][0]["transcript"] == "Manual fixture transcript"
    assert studio.dataset_path(key, first["dataset_version"]).read_bytes() == original
    damaged = json.loads(original)
    damaged["clips"][0]["transcript"] = "Tampered content"
    manifest.write_text(json.dumps(damaged), encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        studio.dataset_path(key, first["dataset_version"])
    manifest.write_bytes(original)

    ref1 = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3, transcript="", style="soft"), True)
    ref2 = studio.clip(key, dict(audio_id=audio["id"], start=1, end=4, transcript="", style="neutral"), True)
    assert ref1["reference_version"] != ref2["reference_version"]
    assert studio.reference(key, ref1["id"])[1] == ref1
    other = studio.create(consent())
    with pytest.raises(ValueError, match="this speaker"):
        studio.clip(other["id"], dict(audio_id=audio["id"], start=0, end=3), True)


@pytest.mark.parametrize("change", ["rights", "path", "bounds", "short", "nan", "corrupt"])
def test_media_rights_and_boundary_gates_fail_closed(service, tmp_path, change):
    studio, key, audio, source = prepared(service, tmp_path)
    if change == "rights":
        body = consent()
        body["rights"]["clone"] = False
        with pytest.raises(ValueError, match="permission"):
            studio.create(body)
    elif change == "path":
        with pytest.raises(ValueError, match="identifier"):
            studio.folder("../outside")
    elif change == "corrupt":
        source.write_bytes(b"not an audio file")
        with pytest.raises(ValueError, match="decode"):
            studio.import_audio(key, "bad.mp3", source)
    else:
        start, end = {"bounds": (-1, 3), "short": (0, 2), "nan": (0, float("nan"))}[change]
        with pytest.raises(ValueError):
            studio.clip(key, dict(audio_id=audio["id"], start=start, end=end), True)


@pytest.fixture
def fake_backend(monkeypatch):
    from voice_studio import custom_voice_backend

    calls = []

    def enroll(service, path, row):
        target = path.with_name("enrollment.json")
        reused = target.exists()
        if reused:
            value = json.loads(target.read_text())
        else:
            calls.append(row["reference_version"])
            value = dict(
                subject=dict(
                    reference_sha256=row["audio_sha256"],
                    reference_version=row["reference_version"],
                    voice_id=row["voice_id"],
                    model_revision=row["model_revision"],
                ),
                speaker_emb=[0.1] * 192,
                codes=[[1] * 16] * 40,
                fixture="MOCK_TONE_NOT_A_REAL_VOICE",
            )
            value["sha256"] = digest(value)
            write_json(target, value)
        return dict(**value, cache_reused=reused)

    monkeypatch.setattr(custom_voice_backend, "enroll_reference", enroll)
    monkeypatch.setattr(
        "voice_studio.compute.psutil.virtual_memory", lambda: SimpleNamespace(available=8 * 1024**3)
    )

    class Engine:
        id = "vieneu-turbo"

        def synthesize(self, request, model, voice, target):
            if voice.reference.startswith("custom-reference:"):
                load_voice_reference(self.settings, voice)
            target.write_bytes(tone(0.15))
            return dict(
                engine=self.id,
                inference_seconds=0.01,
                load_seconds=0,
                peak_worker_rss_bytes=1024,
                fixture="MOCK_NOT_SPEECH",
            )

    return Engine, calls


def test_reference_cache_preview_approval_production_identity_and_archival(service, tmp_path, fake_backend):
    studio, key, audio, _ = prepared(service, tmp_path)
    Engine, calls = fake_backend
    engine = Engine()
    engine.settings = service.settings
    service.engines[engine.id] = engine
    refs = [
        studio.clip(key, dict(audio_id=audio["id"], start=i, end=i + 3, style="fixture"), True)
        for i in (0, 1)
    ]
    for ref in refs:
        studio.enroll(key, ref["id"])
    assert len(calls) == 2
    studio.enroll(key, refs[0]["id"])
    assert len(calls) == 2
    v1, v2 = [service.registry.voice(key + "-" + r["id"]) for r in refs]
    request = SynthesisRequest("Fixture", v1.id)
    model = service.registry.model(CUSTOM_MODEL)
    assert cache_identity(request, model, v1) != cache_identity(SynthesisRequest("Fixture", v2.id), model, v2)
    with pytest.raises(ValueError, match="listening-approved"):
        Workspace(service).snapshot(v1.id)
    preview = studio.preview(key, refs[0]["id"], "Fixture")
    assert len(calls) == 2 and studio.get(key)["production_approved"] is False
    approved = studio.approve(key, refs[0]["id"], dict(listening_approved=True, job_id=preview["job_id"]))
    assert approved["rights"]["commercial_status"] == "PENDING"
    project = Workspace(service).create("Fixture project", "Fixture", v1.id)
    assert project["configuration"]["voice"]["reference"] == v1.reference
    result = service.generate(request)
    assert result["metrics"]["cache_hit"] is True
    # Display rename does not change an immutable registered identity or force re-encoding.
    current = studio.get(key)
    studio.metadata(key, dict(revision=current["revision"], name="New display name"))
    studio.enroll(key, refs[0]["id"])
    assert service.registry.voice(v1.id) == v1 and len(calls) == 2
    current = studio.get(key)
    studio.metadata(key, dict(revision=current["revision"], archived=True))
    with pytest.raises(ValueError, match="archived"):
        service.generate(request)
    assert service._existing_result(service.registry.job(preview["job_id"]))


def test_builtin_metadata_keeps_core_identity_and_cache(service):
    studio = VoiceCorpus(service)
    before = service.registry.voice("nano-minh-quan")
    request = SynthesisRequest("Fixture", before.id)
    model = service.registry.model(before.model_id)
    original = cache_identity(request, model, before)
    studio.metadata(before.id, dict(revision=0, name="Owner display name", tags=["favorite"], archived=True))
    assert service.registry.voice(before.id) == before
    assert cache_identity(request, model, before) == original


def test_api_real_upload_readback_reference_and_missing_backend(service, tmp_path):
    with TestClient(create_app(service)) as client:
        headers = {"X-Studio-Client": "web"}
        created = client.post("/api/v1/custom-voices", headers=headers, json=consent())
        assert created.status_code == 201, created.text
        key = created.json()["id"]
        uploaded = client.post(
            f"/api/v1/custom-voices/{key}/audio?filename=fixture.wav", headers=headers, content=tone()
        )
        assert uploaded.status_code == 201, uploaded.text
        audio = uploaded.json()
        raw = client.get(f"/api/v1/custom-voices/{key}/audio/{audio['id']}?raw=true")
        assert hashlib.sha256(raw.content).hexdigest() == audio["source_sha256"]
        ref = client.post(
            f"/api/v1/custom-voices/{key}/references",
            headers=headers,
            json=dict(audio_id=audio["id"], start=0, end=3, transcript="Fixture"),
        )
        assert ref.status_code == 201, ref.text
        assert (
            client.get(f"/api/v1/custom-voices/{key}/references/{ref.json()['id']}/audio").status_code == 200
        )
        assert client.get(f"/api/v1/custom-voices/{key}").json()["references"][0]["id"] == ref.json()["id"]
        assert client.get("/api/v1/custom-voices/config").json()["enrollment"]["status"] == "BLOCKED_BACKEND"
        with pytest.raises(ValueError):
            validate_codes(dict(speaker_emb=[0] * 192, codes=[[True] * 16]))


def test_real_mp3_import_preserves_raw_and_reference_qc_rejects_silence(service, tmp_path):
    import subprocess

    studio = VoiceCorpus(service)
    key = studio.create(consent())["id"]
    wav = tmp_path / "source.wav"
    wav.write_bytes(tone())
    mp3 = tmp_path / "source.mp3"
    subprocess.run(
        [
            shutil.which("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(wav),
            "-c:a",
            "libmp3lame",
            "-n",
            str(mp3),
        ],
        check=True,
        timeout=30,
    )
    row = studio.import_audio(key, "recording.mp3", mp3)
    assert (service.settings.assets / row["raw_path"]).read_bytes() == mp3.read_bytes()
    assert row["quality"]["sample_rate"] == 48000
    silent = tmp_path / "silence.wav"
    with wave.open(str(silent), "wb") as dst:
        dst.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        dst.writeframes(b"\0" * 48000 * 4 * 2)
    silence = studio.import_audio(key, "silence.wav", silent)
    with pytest.raises(ValueError, match="QC rejected"):
        studio.clip(key, dict(audio_id=silence["id"], start=0, end=3), True)
    assert not studio.get(key)["references"]
    assert (service.settings.assets / silence["raw_path"]).read_bytes() == silent.read_bytes()


def test_quality_lab_custom_abc_uses_same_text_and_two_versions_of_one_speaker(
    service, tmp_path, fake_backend
):
    from voice_studio.quality_service import QualityStudio

    studio, key, audio, _ = prepared(service, tmp_path)
    Engine, _calls = fake_backend
    engine = Engine()
    engine.settings = service.settings
    service.engines[engine.id] = engine
    for offset in (0, 1):
        ref = studio.clip(key, dict(audio_id=audio["id"], start=offset, end=offset + 3), True)
        result = studio.preview(key, ref["id"], "Technical fixture")
        studio.approve(key, ref["id"], dict(job_id=result["job_id"], listening_approved=True))
    voice_ids = ["turbo-ngoc-huyen", key + "-r0001", key + "-r0002"]
    quality = QualityStudio(Workspace(service))
    run = quality.prepare(
        dict(voice_id=voice_ids[0], voice_ids=voice_ids, text="Technical fixture comparison."),
        "fixture-custom-abc",
        "custom_reference",
    )
    assert [v["label"] for v in run["variants"]] == ["A", "B", "C"]
    result = quality.execute(dict(payload=dict(run_id=run["id"])), lambda: False)
    completed = quality.store.get("run", result["run_id"])
    assert completed["status"] == "succeeded"
    assert completed["owner_review"] is None
    assert completed["voice_quality_approval"] == "PENDING_OWNER_REVIEW"
    for variant, voice_id in zip(completed["variants"], voice_ids):
        project = quality.w.get(variant["project_id"])
        assert project["configuration"]["voice"]["id"] == voice_id
        assert project["original_script"] == run["text"]
    corrupt = studio.folder(key) / "references/r0001/enrollment.json"
    cached = json.loads(corrupt.read_text())
    cached["codes"][0][0] = 2
    write_json(corrupt, cached)
    with pytest.raises(ValueError, match="checksum"):
        service.generate(SynthesisRequest("Technical fixture", key + "-r0001"))
