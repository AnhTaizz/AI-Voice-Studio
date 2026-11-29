import time
import uuid

import pytest
from fastapi.testclient import TestClient

from voice_studio.web_api import create_app
from voice_studio.workspace import Workspace


@pytest.fixture
def web(service):
    app = create_app(service)
    with TestClient(app, headers={"X-Studio-Client": "web"}) as client:
        yield client, app


def wait(client, key):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        result = client.get("/api/v1/tasks/" + key).json()
        if result["status"] not in ("queued", "running", "stop_requested"):
            return result
        time.sleep(0.05)
    raise AssertionError("Task did not finish")


def test_draft_cas_preserves_text_and_refuses_other_tab(web):
    client, _ = web
    key = uuid.uuid4().hex
    data = dict(text="  Tiếng Việt.\n", name="", voice_id="mock-tone")
    first = client.put("/api/v1/drafts/" + key, json={"revision": 0, "data": data}).json()
    assert first["revision"] == 1 and first["data"]["text"] == data["text"]
    assert client.put("/api/v1/drafts/" + key, json={"revision": 0, "data": data}).json()["revision"] == 1
    bad = client.put("/api/v1/drafts/" + key, json={"revision": 0, "data": {**data, "text": "Other"}})
    assert bad.status_code == 409 and client.get("/api/v1/drafts/" + key).json()["data"] == data


def test_one_click_render_idempotency_export_and_incremental(web, service):
    client, app = web
    key = uuid.uuid4().hex
    client.put(
        "/api/v1/drafts/" + key,
        json={
            "revision": 0,
            "data": dict(text="Một đoạn đầu. " * 25, name="", voice_id="mock-tone", pause=0.25),
        },
    )
    body = dict(draft_id=key, revision=1, request_key="same-click")
    task = client.post("/api/v1/renders", json=body).json()
    duplicate = client.post("/api/v1/renders", json=body).json()
    assert duplicate["id"] == task["id"]
    done = wait(client, task["id"])
    assert done["status"] == "succeeded", done
    p = client.get("/api/v1/projects/" + task["project_id"]).json()
    assert (
        p["completed"] == p["total"]
        and p["exports"]
        and all(s["review"] == "UNREVIEWED" for s in p["segments"])
    )
    old = [s["current"]["job_id"] for s in p["segments"]]
    exported = client.get(p["exports"][-1]["download_url"])
    assert exported.status_code == 200 and exported.content.startswith(b"PK")
    sid = p["segments"][0]["id"]
    client.put(
        f"/api/v1/projects/{p['id']}/segments/{sid}",
        json={"text": "Nội dung mới.", "expected_original": p["segments"][0]["original"]},
    )
    rerender = client.post(f"/api/v1/projects/{p['id']}/render", json={"request_key": "incremental"}).json()
    assert wait(client, rerender["id"])["status"] == "succeeded"
    updated = client.get("/api/v1/projects/" + p["id"]).json()
    assert [s["current"]["job_id"] for s in updated["segments"][1:]] == old[1:]
    assert len(updated["exports"]) == 2
    assert client.get(updated["exports"][-1]["audio_url"]).status_code == 200


def test_edit_conflict_long_text_and_retired_audio(web):
    client, _ = web
    p = client.post("/api/v1/projects", json=dict(name="", text="Bản gốc.", voice_id="mock-tone")).json()
    sid = p["segments"][0]["id"]
    url = f"/api/v1/projects/{p['id']}/segments/{sid}"
    assert client.put(url, json={"text": "Mới.", "expected_original": "Sai."}).status_code == 400
    assert (
        client.put(url, json={"text": "Một câu dài. " * 80, "expected_original": "Bản gốc."}).status_code
        == 200
    )
    updated = client.get("/api/v1/projects/" + p["id"]).json()
    assert len(updated["segments"]) > 1
    assert client.delete(url).status_code == 200
    assert client.patch("/api/v1/projects/" + p["id"], json={"name": "Tên mới"}).json()["name"] == "Tên mới"


def test_corrupt_audio_not_completed_or_playable(web, service):
    client, app = web
    w = app.state.workspace
    p = w.create("Corrupt", "Xin chào", "mock-tone")
    list(w.run(p["id"]))
    p = w.get(p["id"])
    audio = service._output(p["segments"][0]["current"]["job_id"]) / "narration.wav"
    audio.write_bytes(b"bad")
    result = client.get("/api/v1/projects/" + p["id"]).json()
    assert result["status"] == "interrupted" and result["completed"] == 0
    assert client.get("/api/v1/audio/" + p["segments"][0]["current"]["job_id"]).status_code == 404


def test_origin_validation_and_safe_paths(web):
    client, _ = web
    assert (
        client.post("/api/v1/projects", json={}, headers={"Origin": "https://other.example"}).status_code
        == 403
    )
    assert client.get("/api/v1/audio/not-an-id").status_code == 400


def test_workspace_v1_migration_preserves_projects(service):
    w = Workspace(service)
    p = w.create("Giữ lại", "Bản gốc", "mock-tone")
    with w.connect() as db:
        db.execute("PRAGMA user_version=1")
    newer = Workspace(service)
    assert newer.get(p["id"])["original_script"] == "Bản gốc"
    assert newer.path.with_name(newer.path.name + ".v1.backup").is_file()
    with service.registry.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3


def test_safe_stop_keeps_completed_segment_and_resume_skips_it(web, service, monkeypatch):
    import threading

    client, app = web
    entered, release = threading.Event(), threading.Event()
    original = service.generate

    def slow(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "generate", slow)
    p = app.state.workspace.create("Stop", "A sentence. " * 65, "mock-tone")
    task = client.post(f"/api/v1/projects/{p['id']}/render", json={"request_key": "stop-render"}).json()
    try:
        assert entered.wait(10)
        assert client.patch(f"/api/v1/projects/{p['id']}", json={"name": "busy"}).status_code == 409
        assert client.post(f"/api/v1/tasks/{task['id']}/stop").json()["status"] == "stop_requested"
    finally:
        release.set()
    assert wait(client, task["id"])["status"] == "cancelled"
    stopped = client.get(f"/api/v1/projects/{p['id']}").json()
    first = stopped["segments"][0]["current"]["job_id"]
    assert stopped["completed"] == 1
    resumed = client.post(f"/api/v1/tasks/{task['id']}/resume", json={"request_key": "resume-render"}).json()
    assert wait(client, resumed["id"])["status"] == "succeeded"
    done = client.get(f"/api/v1/projects/{p['id']}").json()
    assert done["completed"] == done["total"] and done["segments"][0]["current"]["job_id"] == first


def test_dead_owner_interrupted_without_automatic_retry(service):
    from voice_studio.web_tasks import StudioTasks

    w = Workspace(service)
    tasks = StudioTasks(w)
    key = uuid.uuid4().hex
    payload = dict(
        id=key,
        request_key="dead",
        project_id="",
        status="running",
        owner={"pid": 2147483647, "created": 0},
        payload={"action": "compare"},
        error=None,
        result=None,
    )
    import json

    with w.connect() as db:
        db.execute(
            "INSERT INTO studio_tasks VALUES(?,?,?,?,?)", (key, "dead", "", "running", json.dumps(payload))
        )
    tasks.close()
    reopened = StudioTasks(w)
    try:
        assert reopened.get(key)["status"] == "interrupted"
        assert reopened.get(key)["result"] is None
    finally:
        reopened.close()


def test_export_rejects_corruption_even_when_zip_already_exists(web, service):
    client, app = web
    w = app.state.workspace
    p = w.create("Export", "Original audio", "mock-tone")
    list(w.run(p["id"]))
    bundle = w.export(p["id"])
    url = f"/api/v1/projects/{p['id']}/exports/{bundle['manifest']['export_version']}/bundle.zip"
    assert client.get(url).status_code == 200
    from pathlib import Path

    Path(bundle["audio"]).write_bytes(b"broken")
    assert client.get(url).status_code == 400


def test_comparison_csv_preserves_voice_name_and_engine(web):
    import csv
    import io

    client, _ = web
    task = client.post(
        "/api/v1/comparisons",
        json={"voice_ids": ["mock-tone"], "text": "Same sample", "request_key": "csv-proof"},
    ).json()
    assert wait(client, task["id"])["status"] == "succeeded"
    response = client.get(f"/api/v1/tasks/{task['id']}/comparison.csv")
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows[0]["name"] == "Mock tone (test only, no speech)" and rows[0]["engine"] == "mock"
