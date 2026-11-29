"""Durable browser tasks; one local executor, no automatic retry after restart."""

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .comparison import compare_voices
from .resources import process_alive, process_identity
from .workspace import fingerprint


class Conflict(ValueError):
    pass


class StudioTasks:
    def __init__(self, workspace, handlers=None):
        self.w = workspace
        self.handlers = handlers or {}
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="studio")
        self.guard = threading.Lock()
        self.owner = process_identity()
        for task in self.list():
            if task["status"] in ("queued", "running", "stop_requested") and not process_alive(
                task.get("owner")
            ):
                task.update(
                    status="interrupted",
                    error="Ứng dụng đã dừng. Chọn Tiếp tục để tiếp tục công việc.",
                    ended=time.time(),
                )
                self.save(task)

    def list(self):
        with self.w.connect() as db:
            return [
                json.loads(r[0]) for r in db.execute("SELECT payload FROM studio_tasks ORDER BY rowid DESC")
            ]

    def get(self, key):
        with self.w.connect() as db:
            row = db.execute("SELECT payload FROM studio_tasks WHERE id=?", (key,)).fetchone()
        if not row:
            raise KeyError("Không tìm thấy tác vụ")
        return json.loads(row[0])

    def save(self, task):
        with self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT status FROM studio_tasks WHERE id=?", (task["id"],)).fetchone()
            if old and old[0] == "stop_requested" and task["status"] in ("running", "succeeded"):
                task["status"] = "stop_requested" if task["status"] == "running" else "cancelled"
            db.execute(
                "UPDATE studio_tasks SET status=?,project_id=?,payload=? WHERE id=?",
                (task["status"], task["project_id"], json.dumps(task, ensure_ascii=False), task["id"]),
            )

    def submit(self, payload, request_key, project_id=""):
        if not request_key or len(request_key) > 100:
            raise ValueError("Mã yêu cầu không hợp lệ")
        identity = fingerprint(dict(payload=payload, project_id=project_id))
        with self.guard, self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload FROM studio_tasks WHERE request_key=?", (request_key,)
            ).fetchone()
            if row:
                task = json.loads(row[0])
                if task["identity"] != identity:
                    raise Conflict("Yêu cầu này đã dùng cho nội dung khác.")
                return task
            if (
                project_id
                and db.execute(
                    "SELECT 1 FROM studio_tasks WHERE project_id=? AND status IN ('queued','running','stop_requested')",
                    (project_id,),
                ).fetchone()
            ):
                raise Conflict("Bản thu này đang được xử lý. Hãy chờ hoặc dừng tác vụ hiện tại.")
            task = dict(
                id=uuid.uuid4().hex,
                request_key=request_key,
                identity=identity,
                project_id=project_id or (uuid.uuid4().hex if payload["action"] == "create" else ""),
                status="queued",
                payload=payload,
                owner=self.owner,
                created=time.time(),
                updated=time.time(),
                error=None,
                result=None,
            )
            db.execute(
                "INSERT INTO studio_tasks VALUES(?,?,?,?,?)",
                (
                    task["id"],
                    request_key,
                    task["project_id"],
                    task["status"],
                    json.dumps(task, ensure_ascii=False),
                ),
            )
        self.executor.submit(self.execute, task["id"])
        return task

    def stop(self, key):
        with self.guard:
            task = self.get(key)
            if task["status"] == "queued":
                task["status"] = "cancelled"
            elif task["status"] == "running":
                task["status"] = "stop_requested"
                if task["project_id"] and task["payload"]["action"] not in self.handlers:
                    try:
                        self.w.cancel(task["project_id"])
                    except KeyError:
                        pass
            self.save(task)
        return task

    def execute(self, key):
        with self.guard:
            task = self.get(key)
            if task["status"] == "cancelled":
                return
            task.update(status="running", stage="generation", started=time.time())
            self.save(task)
        try:
            payload = task["payload"]
            action = payload["action"]
            pid = task["project_id"]
            if action in self.handlers:
                result = self.handlers[action](task, lambda: self.get(key)["status"] == "stop_requested")
                task = self.get(key)
                task["result"] = result
            elif action == "compare":
                result = {"results": [], "text": payload["text"]}
                for voice in payload["voice_ids"]:
                    if self.get(key)["status"] == "stop_requested":
                        break
                    one = compare_voices(self.w.service, [voice], payload["text"])
                    result["results"].extend(one["results"])
                    task = self.get(key)
                    task["result"] = result
                    self.save(task)
                task = self.get(key)
                if task["status"] == "stop_requested":
                    task.update(status="cancelled", ended=time.time())
                    self.save(task)
                    return
                result["status"] = (
                    "PASS" if all(r["status"] == "SUCCEEDED" for r in result["results"]) else "PARTIAL"
                )
                task["result"] = result
            else:
                if action == "create":
                    self.w.create(**payload["creation"], production_id=pid)
                if action != "export":
                    for p in self.w.run(pid, payload.get("segment_ids"), regenerate=action == "regenerate"):
                        task = self.get(key)
                        task["updated"] = time.time()
                        self.save(task)
                        if task["status"] == "stop_requested":
                            self.w.cancel(pid)
                    task = self.get(key)
                    if task["status"] == "stop_requested" or self.w.get(pid)["status"] == "cancelled":
                        task.update(status="cancelled", ended=time.time())
                        self.save(task)
                        return
                p = self.w.get(pid)
                if all(self.w.valid(s) for s in p["segments"]):
                    task.update(stage="assembly")
                    self.save(task)
                    result = self.w.export(
                        pid,
                        payload.get("pause", p["pause"]),
                        payload.get("assembly_policy", "legacy-fixed-v1"),
                        payload.get("subtitle_source", "original"),
                    )
                    task["result"] = dict(export_version=result["manifest"]["export_version"])
            task.update(status="succeeded", stage="complete", ended=time.time())
        except Exception as exc:
            task = self.get(key)
            task.update(status="failed", error=str(exc), ended=time.time())
        finally:
            self.save(task)

    def close(self):
        for task in self.list():
            if task.get("owner") == self.owner and task["status"] in ("queued", "running"):
                self.stop(task["id"])
        self.executor.shutdown(wait=True)
