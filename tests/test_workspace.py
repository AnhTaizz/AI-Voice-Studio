import json
from pathlib import Path

import pytest

from voice_studio.resources import sha256
from voice_studio.workspace import Workspace, segment_text, srt_time


def test_unicode_segmentation_preserves_all_characters():
    text = "Sakura gặp Mahiru. TS. An có 3.14 kg gạo... “GPU ở đâu?”\n\n" + ("Một câu tiếng Việt. " * 30)
    chunks = segment_text(text, 100)
    assert "".join(chunks) == text and all(len(c) <= 100 for c in chunks)
    with pytest.raises(ValueError):
        segment_text("x" * 700, 100)


def test_dictionary_precedence_boundaries_nonrecursive_and_persistence(service):
    w = Workspace(service)
    a = w.dictionary("GPU", "global")
    w.dictionary("GPU", "channel", "channel", "romcom")
    w.dictionary("GPU", "Mahiru", "project", "project")
    w.dictionary("Mahiru", "changed")
    assert w.spoken("GPU GPUs Mahiru", "romcom", "project")[0] == "Mahiru GPUs changed"
    assert Workspace(service).spoken("GPU", "romcom")[0] == "channel"
    w.dictionary("GPU", "off", key=a["id"], enabled=False)
    assert w.spoken("GPU")[0] == "GPU"


def test_incremental_export_history_and_immutable_original(service):
    w = Workspace(service)
    p = w.create("test", "Một đoạn. " * 35, "mock-tone", limit=80)
    list(w.run(p["id"]))
    p = w.get(p["id"])
    assert all(w.valid(s) for s in p["segments"])
    assert all(s["review"] == "UNREVIEWED" for s in p["segments"])
    old = [
        (
            s["id"],
            s["current"]["sha256"],
            Path(service._output(s["current"]["job_id"]) / "narration.wav").stat().st_mtime_ns,
        )
        for s in p["segments"]
    ]
    export = w.export(p["id"], 0.25)
    assert Path(export["audio"]).is_file()
    times = json.loads((Path(export["directory"]) / "timestamps.json").read_text())["segments"]
    assert times[0]["start"] == 0 and times[1]["start"] == 0.75
    assert (Path(export["directory"]) / "subtitles.srt").is_file()
    first = p["segments"][0]
    w.edit(p["id"], first["id"], "Nội dung mới. ")
    with pytest.raises(ValueError):
        w.export(p["id"])
    list(w.run(p["id"]))
    updated = w.get(p["id"])
    for s, (_, digest, mtime) in zip(updated["segments"][1:], old[1:]):
        path = service._output(s["current"]["job_id"]) / "narration.wav"
        assert sha256(path) == digest and path.stat().st_mtime_ns == mtime
    assert updated["original_script"] == p["original_script"] and len(updated["exports"]) == 1
    assert len(w.export(p["id"])["manifest"]["segments"]) == len(p["segments"])


def test_cancel_at_boundary_and_resume_does_not_duplicate(service):
    w = Workspace(service)
    p = w.create("cancel", "Kiểm tra. " * 35, "mock-tone", limit=80)
    iterator = w.run(p["id"])
    first = next(iterator)
    w.cancel(p["id"])
    list(iterator)
    assert w.get(p["id"])["status"] == "cancelled"
    original = first["segments"][0]["current"]["job_id"]
    list(Workspace(service).run(p["id"]))
    finished = w.get(p["id"])
    assert finished["status"] == "succeeded"
    assert finished["segments"][0]["current"]["job_id"] == original
    count = len(service.registry.jobs())
    list(w.run(p["id"]))
    assert len(service.registry.jobs()) == count


def test_failed_regeneration_keeps_old_audio_and_three_attempt_limit(service):
    w = Workspace(service)
    p = w.create("retry", "Xin chào", "mock-tone")
    list(w.run(p["id"]))
    p = w.get(p["id"])
    segment = p["segments"][0]
    old = segment["current"]

    def fail(*a, **kw):
        raise RuntimeError("fixture engine death")

    service.engines["mock"].synthesize = fail
    with pytest.raises(RuntimeError):
        list(w.run(p["id"], [segment["id"]], regenerate=True))
    failed = w.get(p["id"])["segments"][0]
    assert failed["current"] == old and (service._output(old["job_id"]) / "narration.wav").is_file()
    for _ in range(2):
        with pytest.raises(RuntimeError):
            list(w.run(p["id"]))
    with pytest.raises(RuntimeError, match="Retry limit"):
        list(w.run(p["id"]))


def test_profile_snapshot_split_merge_archive_and_path_validation(service):
    w = Workspace(service)
    profile = w.profile("Profile", "mock-tone")
    p = w.create("Profile test", "Một đoạn đầu. Một đoạn cuối.", "mock-tone", profile_id=profile["id"])
    w.profile("Changed", "mock-tone", {"seed": 42}, key=profile["id"])
    assert w.get(p["id"])["configuration"]["parameters"] == {"seed": 0}
    p = w.reshape(p["id"], p["segments"][0]["id"], split_at=13)
    assert len(p["segments"]) == 2
    p = w.reshape(p["id"], p["segments"][0]["id"], merge=True)
    assert len(p["segments"]) == 1
    assert w.archive(p["id"])["archived"]
    with pytest.raises(ValueError):
        w.cancel("../bad")
    assert srt_time(3600.001) == "01:00:00,001"


def test_receipt_recovery_and_corrupt_audio_refuses_export(service):
    w = Workspace(service)
    p = w.create("Recovery", "Xin chào", "mock-tone")
    list(w.run(p["id"]))
    p = w.get(p["id"])
    p["segments"][0]["status"] = "running"
    w.save(p)
    assert w.recover(p["id"])["status"] == "succeeded"
    s = p["segments"][0]
    path = service._output(s["current"]["job_id"]) / "narration.wav"
    path.write_bytes(b"bad")
    with pytest.raises(ValueError):
        w.export(p["id"])
    assert w.recover(p["id"])["segments"][0]["status"] == "interrupted"
