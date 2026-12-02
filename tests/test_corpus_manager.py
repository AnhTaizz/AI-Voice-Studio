"""Real WAV/SQLite/ZIP corpus checks; nonhuman fixtures, never model downloads."""

import hashlib
import io
import json
import wave
import zipfile
from pathlib import Path

import pytest
from test_custom_voices import consent, prepared, tone

from voice_studio.corpus_manager import export_dataset, proposals, reviewed, signal_summary, verify_export


def approve(studio, key, clip):
    return studio.update_clip(
        key, clip["id"], dict(version=clip.get("version", 1), quality_status="OWNER_APPROVED")
    )


def test_dedup_raw_normalized_cross_speaker_and_non_destructive_source(service, tmp_path):
    studio, key, audio, source = prepared(service, tmp_path)
    revision = studio.get(key)["revision"]
    duplicate = studio.import_audio(key, "renamed.wav", source)
    assert duplicate["duplicate"] and duplicate["id"] == audio["id"]
    assert studio.get(key)["revision"] == revision and source.exists()
    # A harmless extra RIFF chunk changes raw bytes but not normalized PCM.
    alternate = tmp_path / "metadata.wav"
    alternate.write_bytes(source.read_bytes() + b"JUNK\x04\x00\x00\x00test")
    normalized = studio.import_audio(key, "metadata.wav", alternate)
    assert normalized["duplicate"] and normalized["duplicate_basis"] == "normalized_sha256"
    assert len(studio.get(key)["audio"]) == 1
    other = studio.create(consent())
    with pytest.raises(ValueError, match="another speaker"):
        studio.import_audio(other["id"], "other.wav", source)
    assert source.read_bytes() == tone()


def test_energy_silence_suggestions_manual_ranges_and_qc_signals(service, tmp_path):
    studio, key, _, source = prepared(service, tmp_path)
    with wave.open(io.BytesIO(tone(2)), "rb") as audio:
        data = audio.readframes(audio.getnframes())
    path = tmp_path / "gaps.wav"
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        out.writeframes(data + b"\x00\x00" * 28800 + data)
    row = studio.import_audio(key, "gaps.wav", path)
    suggestion = studio.propose_segments(key, row["id"], {})
    assert len(suggestion["ranges"]) == 2 and not suggestion["asr_performed"]
    assert suggestion["ranges"][0]["end"] < suggestion["ranges"][1]["start"]
    created = studio.create_segments(
        key,
        dict(audio_id=row["id"], ranges=[dict(start=r["start"], end=r["end"]) for r in suggestion["ranges"]]),
    )
    assert len(created["created"]) == 2 and all(
        c["quality_status"] == "OWNER_REVIEW_REQUIRED" for c in created["created"]
    )
    repeated = studio.create_segments(
        key,
        dict(audio_id=row["id"], ranges=[dict(start=r["start"], end=r["end"]) for r in suggestion["ranges"]]),
    )
    assert not repeated["created"] and len(repeated["duplicates"]) == 2
    assert signal_summary(path)["noise_is_heuristic"]
    forced = proposals(path, dict(min_seconds=0.2, max_seconds=1))
    assert any(r["forced_cut"] for r in forced["ranges"])
    with pytest.raises(ValueError, match="Invalid segmentation"):
        proposals(path, dict(threshold_dbfs=float("nan")))
    with pytest.raises(ValueError, match="declared speaker"):
        studio.clip(key, dict(audio_id=row["id"], start=0, end=2, speaker_id="someone-else"))


def test_reviewed_snapshot_recut_unique_duration_portable_round_trip_and_tamper(service, tmp_path):
    studio, key, audio, _ = prepared(service, tmp_path)
    clips = [
        approve(
            studio,
            key,
            studio.clip(
                key,
                dict(
                    audio_id=audio["id"],
                    start=a,
                    end=b,
                    transcript="Manual " + str(a),
                    language="ja",
                    style="narration",
                ),
            ),
        )
        for a, b in [(0, 3), (1, 4)]
    ]
    stats = studio.statistics(studio.get(key))
    assert stats["approved_unique_seconds"] == 4 and stats["approved_clip_seconds"] == 6
    subset = studio.freeze(key, reviewed_only=True, clip_ids=[clips[0]["id"]])
    assert len(subset["clips"]) == 1
    with pytest.raises(ValueError, match="active"):
        studio.freeze(key, reviewed_only=True, clip_ids=["missing-clip"])
    snapshot = studio.freeze(key, reviewed_only=True)
    version = snapshot["dataset_version"]
    old = studio.dataset_path(key, version).read_bytes()
    assert (
        snapshot["version"] == 2 and snapshot["engine_independent"] and "base_model_revision" not in snapshot
    )
    receipt = export_dataset(studio, key, version)
    folder = studio.dataset_path(key, version).parent / "portable"
    before = (folder / "dataset.zip").stat().st_mtime_ns
    assert (
        export_dataset(studio, key, version) == receipt
        and (folder / "dataset.zip").stat().st_mtime_ns == before
    )
    with zipfile.ZipFile(folder / "dataset.zip") as package:
        manifest = json.loads(package.read("manifest.json"))
        rows = [json.loads(line) for line in package.read("metadata.jsonl").decode().splitlines()]
        assert (
            rows == manifest["clips"]
            and not manifest["training_authorized"]
            and manifest["split_policy"]["groups"] == 1
        )
        assert all(c["split"] == "train" for c in rows)
        for row in rows:
            assert hashlib.sha256(package.read(row["file"])).hexdigest() == row["audio_sha256"]
    fresh = studio.recut(key, clips[0]["id"], dict(version=clips[0]["version"], start=0.25, end=2.75))
    assert not reviewed(fresh) and fresh["supersedes"] == clips[0]["id"]
    assert studio.dataset_path(key, version).read_bytes() == old
    assert studio.statistics(studio.get(key))["approved_unique_seconds"] == 3
    assert Path(service.settings.assets / clips[0]["path"]).exists()
    with pytest.raises(ValueError, match="superseded"):
        studio.recut(key, clips[0]["id"], dict(version=clips[0]["version"], start=0, end=2))
    (folder / "manifest.json").write_text("{}")
    with pytest.raises((KeyError, ValueError)):
        verify_export(studio, key, version)


def test_unreviewed_export_refused_and_source_splits_never_overlap(service, tmp_path):
    studio, key, audio, _ = prepared(service, tmp_path)
    clip = studio.clip(key, dict(audio_id=audio["id"], start=0, end=3, transcript="First"))
    pending = studio.freeze(key)
    with pytest.raises(ValueError, match="explicitly reviewed"):
        export_dataset(studio, key, pending["dataset_version"])
    approve(studio, key, clip)
    for n in (1, 2):
        # Distinct generated signal and recording; no real speaker or rights claim.
        data = bytearray(tone())
        data[44:] = bytes(x // (n + 1) for x in data[44:])
        path = tmp_path / f"tone-{n}.wav"
        path.write_bytes(data)
        audio = studio.import_audio(key, path.name, path)
        approve(
            studio,
            key,
            studio.clip(key, dict(audio_id=audio["id"], start=0, end=3, transcript="Other " + str(n))),
        )
    snap = studio.freeze(key, reviewed_only=True)
    export_dataset(studio, key, snap["dataset_version"])
    folder = studio.dataset_path(key, snap["dataset_version"]).parent / "portable"
    manifest = json.loads((folder / "manifest.json").read_text())
    assert {c["split"] for c in manifest["clips"]} == {"train", "validation", "test"}
    assert len({c["source_sha256"] for c in manifest["clips"]}) == 3
    assert manifest["training_contract"]["model_revision"] is None
