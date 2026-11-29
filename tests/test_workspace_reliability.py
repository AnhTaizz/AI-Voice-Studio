import pytest

from voice_studio.resources import preflight
from voice_studio.workspace import Workspace


def test_production_lease_prevents_duplicate_clicks(service):
    w = Workspace(service)
    p = w.create("lease", "Một đoạn. " * 30, "mock-tone", limit=80)
    running = w.run(p["id"])
    next(running)
    with pytest.raises(RuntimeError):
        list(w.run(p["id"]))
    running.close()
    count = len(service.registry.jobs())
    reopened = Workspace(service)
    list(reopened.run(p["id"]))
    assert reopened.get(p["id"])["status"] == "succeeded"
    completed = len(service.registry.jobs())
    list(reopened.run(p["id"]))
    assert len(service.registry.jobs()) == completed and completed > count


def test_restart_before_job_creation_is_interrupted_and_resumable(service):
    w = Workspace(service)
    p = w.create("Crash window", "Xin chào", "mock-tone")
    p["segments"][0].update(job_id="a" * 32, status="running")
    p["status"] = "running"
    w.save(p)
    reopened = Workspace(service)
    assert reopened.get(p["id"])["segments"][0]["status"] == "interrupted"
    list(reopened.run(p["id"]))
    assert reopened.get(p["id"])["status"] == "succeeded"


def test_workspace_migration_backup_unknown_schema_and_registry_unchanged(service):
    w = Workspace(service)
    with w.connect() as db:
        db.execute("PRAGMA user_version=0")
    Workspace(service)
    assert w.path.with_name(w.path.name + ".v0.backup").is_file()
    with service.registry.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
    with w.connect() as db:
        db.execute("PRAGMA user_version=999")
    with pytest.raises(ValueError):
        Workspace(service)


def test_phase3_growth_guard_is_enforced(settings):
    import json

    settings.prepare()
    (settings.assets / "state/phase3-budget.json").write_text(
        json.dumps({"baseline_assets_bytes": 0, "additional_limit_bytes": 1})
    )
    with pytest.raises(OSError, match="Phase 3"):
        preflight(settings, 1)


def test_technical_qc_silence_warning_and_invalid_audio(tmp_path):
    import wave

    from voice_studio.segment_qc import technical_qc

    path = tmp_path / "silent.wav"
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        stream.writeframes(b"\0\0" * 48000)
    quality = technical_qc(path)
    assert quality["technical_status"] == "WARNING" and quality["longest_quiet_seconds"] == 2
    assert "extended_quiet_interval" in quality["findings"] and quality["content_verified"] is False
    path.write_bytes(b"bad")
    with pytest.raises((ValueError, wave.Error, EOFError)):
        technical_qc(path)
