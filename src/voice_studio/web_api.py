"""Local HTTP presentation adapter. Domain artifacts stay outside the source tree."""

import csv
import io
import json
import os
import re
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

import psutil
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .library import VoiceLibrary
from .production import ProductionService
from .resources import preflight, sha256
from .ui_inputs import prepare_creation
from .web_tasks import Conflict, StudioTasks
from .workspace import Workspace, segment_text


def safe_id(value):
    if not re.fullmatch("[a-f0-9]{32}", value):
        raise ValueError("Định danh không hợp lệ")
    return value


def public_error(exc):
    text = str(exc)
    if "Insufficient available RAM" in text:
        return "Máy chưa đủ RAM trống cho giọng này. Hãy đóng bớt ứng dụng rồi chọn Tiếp tục."
    if "Another local generation" in text:
        return "Máy đang xử lý một bản thu khác. Hãy chờ rồi thử lại."
    if "Unsupported parameters" in text:
        return "Giọng này không hỗ trợ thiết lập vừa chọn."
    if "Retry limit" in text:
        return "Đã đủ 3 lần thử. Hãy xem lỗi hoặc chọn Tạo lại đoạn để tạo phiên bản mới."
    if "All required segments" in text:
        return "Cần tạo xong tất cả các đoạn trước khi tải toàn bài."
    return text


def create_app(service=None, frontend=None, legacy=False):
    service = service or ProductionService(Settings.from_env())
    w = Workspace(service)
    library = VoiceLibrary(service)
    tasks = StudioTasks(w)
    cache = {"at": 0, "voices": []}
    verified = {}

    @asynccontextmanager
    async def lifespan(app):
        yield
        tasks.close()

    app = FastAPI(title="AI Voice Studio", lifespan=lifespan)
    app.state.workspace = w
    app.state.tasks = tasks

    @app.middleware("http")
    async def local_requests(request, call_next):
        if (
            request.method in ("POST", "PUT", "PATCH", "DELETE")
            and request.url.path.startswith("/api/")
            and "application/json" in request.headers.get("content-type", "")
        ):
            from .dotenv import reject_credentials

            try:
                payload = await request.body()
                if payload:
                    reject_credentials(json.dumps(json.loads(payload), ensure_ascii=False))
            except (ValueError, UnicodeError):
                return JSONResponse(
                    {"message": "JSON không hợp lệ hoặc chứa credential; yêu cầu đã bị từ chối."},
                    status_code=400,
                )
        path = request.scope["path"]
        if legacy and (path in ("/config", "/info") or path.startswith("/gradio_api/")):
            request.scope["path"] = "/legacy" + path
            request.scope["raw_path"] = request.scope["path"].encode()
        if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if request.headers.get("x-studio-client") != "web" or (
                origin and origin != str(request.base_url).rstrip("/")
            ):
                return JSONResponse({"message": "Yêu cầu phải đến từ ứng dụng local."}, status_code=403)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse(
            {"message": public_error(exc)}, status_code=409 if isinstance(exc, Conflict) else 400
        )

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({"message": "Không tìm thấy nội dung này."}, status_code=404)

    @app.exception_handler(RuntimeError)
    async def busy(request, exc):
        return JSONResponse({"message": public_error(exc)}, status_code=409)

    @app.exception_handler(OSError)
    async def storage(request, exc):
        return JSONResponse({"message": public_error(exc)}, status_code=400)

    def project(key):
        p = w.get(safe_id(key))
        config = p["configuration"]
        for s in p["segments"]:
            s["audio_url"] = (
                f"/api/v1/audio/{s['current']['job_id']}"
                if s.get("current") and s["status"] == "succeeded"
                else None
            )
            s["versions"] = [{**v, "audio_url": f"/api/v1/audio/{v['job_id']}"} for v in s["versions"]]
            if s["audio_url"]:
                path = service._output(s["current"]["job_id"]) / "narration.wav"
                signature = (
                    (str(path), path.stat().st_mtime_ns, path.stat().st_size)
                    if path.is_file()
                    else (str(path), 0, 0)
                )
                if signature not in verified:
                    verified[signature] = w.valid(s)
                if not verified[signature]:
                    s.update(status="interrupted", audio_url=None)
        p["voice_id"] = config["voice"]["id"]
        p["voice_name"] = config["voice"]["name"]
        p["engine"] = config["model"]["engine"]
        p["completed"] = sum(s["status"] == "succeeded" for s in p["segments"])
        p["total"] = len(p["segments"])
        if p["status"] == "succeeded" and p["completed"] != p["total"]:
            p["status"] = "interrupted"
        p["cancel_requested"] = (service.settings.assets / "state/cancel" / key).exists()
        p["exports"] = [
            {
                **e,
                "audio_url": f"/api/v1/projects/{key}/exports/{e['version']}/narration.wav",
                "download_url": f"/api/v1/projects/{key}/exports/{e['version']}/bundle.zip",
            }
            for e in p["exports"]
        ]
        return p

    def idle(key):
        safe_id(key)
        with w.connect() as db:
            if db.execute(
                "SELECT 1 FROM studio_tasks WHERE project_id=? AND status IN ('queued','running','stop_requested')",
                (key,),
            ).fetchone():
                raise Conflict("Bản thu đang được tạo. Hãy dừng sau đoạn hiện tại để chỉnh sửa.")

    def task_dto(task):
        return {
            **{k: v for k, v in task.items() if k not in ("payload", "identity", "owner", "request_key")},
            "payload": {
                "action": task["payload"]["action"],
                "draft_id": task["payload"].get("draft_id"),
                "revision": task["payload"].get("revision"),
                "run_id": task["payload"].get("run_id"),
                "voice_id": task["payload"].get("voice_id"),
            },
            "error": public_error(task["error"]) if task["error"] else None,
        }

    @app.get("/api/v1/voices")
    def voices():
        if time.time() - cache["at"] > 30:
            rows = library.rows()
            for r in rows:
                m = service.registry.model(service.registry.voice(r["id"]).model_id)
                r.update(
                    capabilities=asdict(m.capabilities),
                    preview_url=f"/api/v1/voices/{r['id']}/preview",
                    rights="unverified" if m.engine == "piper" else "owner_review",
                    rights_label="Quyền giọng chưa xác minh" if m.engine == "piper" else "Chờ nghe duyệt",
                )
            cache.update(at=time.time(), voices=rows)
        return cache["voices"]

    @app.get("/api/v1/voices/{key}")
    def voice_details(key):
        return library.details(key)

    @app.get("/api/v1/voices/{key}/preview")
    def voice_preview(key):
        preview = library.existing_preview(key)
        if not preview:
            raise KeyError("Preview unavailable")
        return FileResponse(preview["audio"], media_type="audio/wav")

    @app.put("/api/v1/voices/{key}/favorite")
    def favorite(key, body: dict):
        service.registry.set_favorite(key, bool(body["favorite"]))
        cache["at"] = 0
        return {"saved": True}

    @app.post("/api/v1/voices/{key}/reviews")
    def review_voice(key, body: dict):
        result = library.save_review(key, body["scores"], body.get("comment", ""), body.get("tags", []))
        cache["at"] = 0
        return result

    @app.get("/api/v1/drafts/{key}")
    def get_draft(key):
        safe_id(key)
        with w.connect() as db:
            row = db.execute("SELECT payload,revision FROM studio_drafts WHERE id=?", (key,)).fetchone()
        if not row:
            raise KeyError(key)
        return dict(id=key, data=json.loads(row[0]), revision=row[1])

    @app.put("/api/v1/drafts/{key}")
    def save_draft(key, body: dict):
        safe_id(key)
        data = body["data"]
        revision = body.get("revision", 0)
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("text", ""), str)
            or len(data.get("text", "")) > 1000000
        ):
            raise ValueError("Kịch bản tối đa 1 triệu ký tự.")
        preflight(service.settings, 4 * 1024**2)
        with w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload,revision FROM studio_drafts WHERE id=?", (key,)).fetchone()
            if row and json.loads(row[0]) == data:
                return dict(id=key, revision=row[1], data=data)
            if (row[1] if row else 0) != revision:
                raise Conflict("Bản nháp đã được sửa ở tab khác. Hãy giữ bản này thành bản nháp mới.")
            revision += 1
            db.execute(
                "INSERT INTO studio_drafts VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,revision=excluded.revision,updated=excluded.updated",
                (key, json.dumps(data, ensure_ascii=False), revision, time.time()),
            )
        return dict(id=key, revision=revision, data=data)

    @app.get("/api/v1/drafts")
    def drafts():
        with w.connect() as db:
            return [
                dict(id=r[0], data=json.loads(r[1]), revision=r[2], updated=r[3])
                for r in db.execute("SELECT * FROM studio_drafts ORDER BY updated DESC")
            ]

    @app.get("/api/v1/projects")
    def projects():
        return [
            dict(
                id=p["id"],
                name=p["name"],
                channel=p["channel"],
                updated=p["updated_at"],
                status=p["status"],
                archived=p["archived"],
                voice=p["configuration"]["voice"]["name"],
                engine=p["configuration"]["model"]["engine"],
                completed=sum(s["status"] == "succeeded" for s in p["segments"]),
                total=len(p["segments"]),
                duration=p["exports"][-1]["duration"] if p["exports"] else None,
            )
            for p in w.projects()
        ]

    @app.get("/api/v1/projects/{key}")
    def get_project(key):
        return project(key)

    @app.post("/api/v1/projects")
    def create_project(body: dict):
        name, text, params = prepare_creation(
            body.get("name", ""),
            body.get("text", ""),
            json.dumps(body["parameters"]) if body.get("parameters") is not None else "",
        )
        p = w.create(
            name,
            text,
            body["voice_id"],
            body.get("channel", ""),
            parameters=params,
            profile_id=None,
            pause=body.get("pause"),
        )
        return project(p["id"])

    @app.patch("/api/v1/projects/{key}")
    def update_project(key, body: dict):
        idle(key)
        with w.lock(safe_id(key)):
            p = w.get(key)
            if "name" in body:
                p["name"] = str(body["name"]).strip() or p["name"]
            if "pause" in body:
                if not 0 <= float(body["pause"]) <= 5:
                    raise ValueError("Khoảng nghỉ từ 0 đến 5 giây.")
                p["pause"] = float(body["pause"])
                p["assembly_stale"] = True
            if "voice_id" in body or "parameters" in body:
                config = w.snapshot(
                    body.get("voice_id", p["configuration"]["voice"]["id"]), body.get("parameters")
                )
                old_identity = {
                    **p["configuration"],
                    "voice": {k: v for k, v in p["configuration"]["voice"].items() if k != "favorite"},
                }
                new_identity = {
                    **config,
                    "voice": {k: v for k, v in config["voice"].items() if k != "favorite"},
                }
                if json.dumps(new_identity, sort_keys=True) != json.dumps(old_identity, sort_keys=True):
                    p.setdefault("configuration_history", []).append(p["configuration"])
                    p["configuration"] = config
                    p["language"] = config["voice"]["language"]
                    for s in p["segments"]:
                        s.update(status="pending", job_id=None, review="UNREVIEWED")
                    p["status"] = "pending"
            if "archived" in body:
                p["archived"] = bool(body["archived"])
            w.save(p)
        return project(key)

    @app.post("/api/v1/projects/{key}/duplicate")
    def duplicate(key):
        p = w.get(safe_id(key))
        config = p["configuration"]
        new = w.create(
            p["name"] + " — bản sao",
            "".join(s["original"] for s in p["segments"]),
            config["voice"]["id"],
            p["channel"],
            parameters=config["parameters"],
        )
        return project(new["id"])

    @app.put("/api/v1/projects/{key}/segments/{sid}")
    def edit_segment(key, sid, body: dict):
        idle(key)
        text = body["text"]
        p = w.get(safe_id(key))
        cap = p["configuration"]["model"]["capabilities"]["max_input_chars"]
        if len(text) <= cap:
            w.edit(key, sid, text, expected_original=body.get("expected_original"))
        else:
            chunks = segment_text(text, min(280, cap))
            with w.lock(key):
                p = w.get(key)
                index = next(i for i, s in enumerate(p["segments"]) if s["id"] == sid)
                old = p["segments"][index]
                if "expected_original" in body and old["original"] != body["expected_original"]:
                    raise Conflict("Đoạn đã được sửa ở tab khác. Nội dung đang soạn vẫn được giữ.")
                replacements = []
                for i, chunk in enumerate(chunks):
                    spoken, revision = w.spoken(chunk, p["channel"], key, p["configuration"]["voice"]["id"])
                    if len(spoken) > cap:
                        raise ValueError("Cách đọc quá dài. Hãy rút gọn hoặc chia nhỏ đoạn.")
                    s = {
                        **old,
                        "id": sid if i == 0 else uuid.uuid4().hex,
                        "original": chunk,
                        "spoken": spoken,
                        "dictionary_fingerprint": revision,
                        "status": "pending",
                        "job_id": None,
                        "review": "UNREVIEWED",
                    }
                    if i:
                        s.update(versions=[], current=None)
                    replacements.append(s)
                p["segments"][index : index + 1] = replacements
                for i, s in enumerate(p["segments"]):
                    s["position"] = i
                p["status"] = "pending"
                w.save(p)
        return project(key)

    @app.post("/api/v1/projects/{key}/segments")
    def add_segment(key, body: dict):
        idle(key)
        with w.lock(key):
            p = w.get(key)
            cap = p["configuration"]["model"]["capabilities"]["max_input_chars"]
            for chunk in segment_text(body["text"], min(280, cap)):
                spoken, revision = w.spoken(chunk, p["channel"], key, p["configuration"]["voice"]["id"])
                if len(spoken) > cap:
                    raise ValueError("Nội dung đọc quá dài sau khi áp dụng từ điển.")
                p["segments"].append(
                    dict(
                        id=uuid.uuid4().hex,
                        position=len(p["segments"]),
                        original=chunk,
                        spoken=spoken,
                        dictionary_fingerprint=revision,
                        status="pending",
                        review="UNREVIEWED",
                        job_id=None,
                        current=None,
                        versions=[],
                        error=None,
                    )
                )
            p["status"] = "pending"
            w.save(p)
        return project(key)

    @app.delete("/api/v1/projects/{key}/segments/{sid}")
    def remove_segment(key, sid):
        idle(key)
        with w.lock(key):
            p = w.get(key)
            if len(p["segments"]) < 2:
                raise ValueError("Bản thu cần có ít nhất một đoạn.")
            segment = next(s for s in p["segments"] if s["id"] == sid)
            p.setdefault("retired_segments", []).append(segment)
            p["segments"].remove(segment)
            for i, s in enumerate(p["segments"]):
                s["position"] = i
            p["status"] = "pending"
            w.save(p)
        return project(key)

    @app.post("/api/v1/projects/{key}/segments/{sid}/reshape")
    def reshape(key, sid, body: dict):
        idle(key)
        w.reshape(safe_id(key), sid, body.get("split_at"), body.get("merge", False))
        return project(key)

    @app.post("/api/v1/projects/{key}/segments/{sid}/review")
    def segment_review(key, sid, body: dict):
        w.review(safe_id(key), sid, body["status"])
        return project(key)

    @app.post("/api/v1/projects/{key}/recover")
    def recover(key):
        service.recover_jobs()
        w.recover(safe_id(key))
        return project(key)

    @app.post("/api/v1/renders", status_code=202)
    def render(body: dict):
        draft = get_draft(body["draft_id"])
        if draft["revision"] != body["revision"]:
            raise Conflict("Bản nháp đã thay đổi. Hãy lưu lại rồi tạo giọng.")
        data = draft["data"]
        name, text, params = prepare_creation(
            data.get("name", ""),
            data.get("text", ""),
            json.dumps(data["parameters"]) if data.get("parameters") is not None else "",
        )
        voice_id = data["voice_id"]
        w.snapshot(voice_id, params)
        return tasks.submit(
            dict(
                action="create",
                draft_id=body["draft_id"],
                revision=body["revision"],
                creation=dict(
                    name=name,
                    text=text,
                    voice_id=voice_id,
                    channel=data.get("channel", ""),
                    parameters=params,
                    profile_id=None,
                    pause=data.get("pause", 0.2),
                ),
                pause=data.get("pause", 0.2),
            ),
            body["request_key"],
        )

    @app.post("/api/v1/projects/{key}/render", status_code=202)
    def render_project(key, body: dict):
        from .assembly import policy_config

        policy_config(body.get("assembly_policy", "legacy-fixed-v1"))
        if body.get("subtitle_source", "original") not in ("original", "spoken"):
            raise ValueError("Subtitle source không hợp lệ")
        p = w.get(safe_id(key))
        action = body.get("action", "generate")
        if action not in ("generate", "regenerate", "export"):
            raise ValueError("Thao tác không hợp lệ")
        selected = body.get("segment_ids")
        if selected and any(s not in {x["id"] for x in p["segments"]} for s in selected):
            raise ValueError("Không tìm thấy đoạn")
        return tasks.submit(
            dict(
                action=action,
                segment_ids=selected,
                pause=body.get("pause", p["pause"]),
                assembly_policy=body.get("assembly_policy", "legacy-fixed-v1"),
                subtitle_source=body.get("subtitle_source", "original"),
            ),
            body["request_key"],
            key,
        )

    @app.post("/api/v1/comparisons", status_code=202)
    def comparison(body: dict):
        ids = body["voice_ids"]
        text = body["text"]
        if not 1 <= len(ids) <= 5 or len(set(ids)) != len(ids):
            raise ValueError("Chọn từ 1 đến 5 giọng khác nhau.")
        for key in ids:
            library._preview_request(key, text)
        return tasks.submit(dict(action="compare", voice_ids=ids, text=text), body["request_key"])

    @app.get("/api/v1/tasks")
    def task_list():
        return [task_dto(t) for t in tasks.list()[:200]]

    @app.get("/api/v1/tasks/{key}")
    def get_task(key):
        task = tasks.get(safe_id(key))
        return task_dto(task)

    @app.post("/api/v1/tasks/{key}/stop")
    def stop_task(key):
        return task_dto(tasks.stop(safe_id(key)))

    @app.get("/api/v1/tasks/{key}/comparison.{format}")
    def comparison_export(key, format):
        task = tasks.get(safe_id(key))
        if task["payload"]["action"] != "compare" or not task.get("result"):
            raise KeyError("Comparison unavailable")
        data = task["result"]
        if format == "json":
            content = json.dumps(data, ensure_ascii=False, indent=2)
            media = "application/json"
        elif format == "csv":
            stream = io.StringIO(newline="")
            columns = ["voice_id", "name", "engine", "status", "audio_seconds", "rtf", "job_id", "error"]
            writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for row in data["results"]:
                writer.writerow(
                    {
                        k: "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v
                        for k, v in row.items()
                    }
                )
            content = "\ufeff" + stream.getvalue()
            media = "text/csv"
        else:
            raise KeyError(format)
        return Response(
            content,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="comparison-{key[:8]}.{format}"'},
        )

    @app.post("/api/v1/tasks/{key}/resume", status_code=202)
    def resume_task(key, body: dict):
        task = tasks.get(safe_id(key))
        if task["status"] not in ("failed", "interrupted", "cancelled"):
            raise Conflict("Tác vụ này không cần tiếp tục.")
        payload = task["payload"]
        if task["project_id"] and payload["action"] not in tasks.handlers:
            try:
                p = w.get(task["project_id"])
                payload = dict(action="generate", pause=p["pause"])
            except KeyError:
                pass
        return task_dto(tasks.submit(payload, body["request_key"], task["project_id"]))

    @app.get("/api/v1/audio/{key}")
    def audio(key):
        job = service.registry.job(safe_id(key))
        result = service._existing_result(job)
        if not result:
            raise KeyError("Audio invalid")
        return FileResponse(result["audio"], media_type="audio/wav")

    @app.get("/api/v1/projects/{key}/exports/{version}/{name}")
    def export_file(key, version, name):
        p = w.get(safe_id(key))
        safe_id(version)
        if version not in {e["version"] for e in p["exports"]}:
            raise KeyError("Export unavailable")
        directory = service.settings.assets / "productions" / key / "exports" / version
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if sha256(directory / "narration.wav") != manifest["audio_sha256"]:
            raise ValueError("Audio đã thay đổi hoặc bị hỏng. Hãy xuất lại bản thu.")
        if name == "subtitles.spoken.srt":
            from .workspace import srt_time

            text = "\n".join(
                f"{i + 1}\n{srt_time(s['start'])} --> {srt_time(s['end'])}\n{s['spoken'].strip()}\n"
                for i, s in enumerate(manifest["segments"])
            )
            return Response(
                text,
                media_type="text/plain; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{key[:8]}-subtitles.spoken.srt"'},
            )
        if name == "bundle.zip":
            for segment in manifest["segments"]:
                if sha256(directory / segment["artifact"]) != segment["sha256"]:
                    raise ValueError("Audio của một đoạn đã bị hỏng. Hãy xuất lại bản thu.")
            path = directory / "bundle.zip"
            if not path.exists():
                preflight(
                    service.settings, sum(f.stat().st_size for f in directory.rglob("*") if f.is_file())
                )
                temp = directory / (uuid.uuid4().hex + ".zip.part")
                with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                    for f in directory.rglob("*"):
                        if f.is_file() and f.suffix not in (".part", ".zip"):
                            bundle.write(f, f.relative_to(directory))
                temp.replace(path)
        else:
            if name not in (
                "narration.wav",
                "subtitles.srt",
                "timestamps.json",
                "manifest.json",
                "quality_report.json",
                "script.original.txt",
                "script.spoken.txt",
                "script.edited.txt",
            ):
                raise KeyError(name)
            path = directory / name
        return FileResponse(
            path, filename=key[:8] + "-" + name, media_type="audio/wav" if name.endswith(".wav") else None
        )

    @app.get("/api/v1/dictionary")
    def dictionary():
        return w.entries()

    @app.post("/api/v1/dictionary")
    def save_dictionary(body: dict):
        return w.dictionary(**body)

    @app.post("/api/v1/pronunciation-preview")
    def preview_dictionary(body: dict):
        voice_id = body.get("voice_id", "")
        if body.get("project"):
            voice_id = w.get(safe_id(body["project"]))["configuration"]["voice"]["id"]
        spoken, revision = w.spoken(
            body.get("text", ""), body.get("channel", ""), body.get("project", ""), voice_id
        )
        return dict(spoken=spoken, fingerprint=revision)

    @app.get("/api/v1/profiles")
    def profiles():
        return w.entries("profiles")

    @app.post("/api/v1/profiles")
    def save_profile(body: dict):
        if not body.get("name", "").strip():
            raise ValueError("Hãy nhập tên kênh.")
        if any(p["name"] == body["name"] and p["id"] != body.get("key") for p in w.entries("profiles")):
            raise ValueError("Tên kênh đã có. Hãy chọn cấu hình đó để chỉnh sửa.")
        return w.profile(**body)

    @app.get("/api/v1/resources")
    def resources():
        return dict(
            assets=str(service.settings.assets),
            storage=preflight(service.settings, 0),
            ram_total=psutil.virtual_memory().total,
            ram_available=psutil.virtual_memory().available,
            providers=list(service.providers),
        )

    from .quality_api import register_quality_routes

    register_quality_routes(app, w, tasks, idle, safe_id, public_error)
    from .compute_api import register_compute_routes

    register_compute_routes(app, w, safe_id, idle)
    from .custom_voice_api import register_custom_voice_routes

    register_custom_voice_routes(app, service, tasks, cache)

    if legacy:
        import gradio as gr

        from .ui import build_app

        app = gr.mount_gradio_app(
            app,
            build_app(service),
            path="/legacy",
            allowed_paths=[
                str(service.settings.assets / "outputs"),
                str(service.settings.assets / "evidence"),
                str(service.settings.assets / "productions"),
            ],
        )
    frontend = Path(frontend or Path(__file__).parents[2] / "frontend/dist")
    if frontend.is_dir():
        app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

        @app.get("/{path:path}")
        def spa(path: str):
            if path.startswith("api/"):
                return JSONResponse({"message": "Không tìm thấy API"}, status_code=404)
            return FileResponse(frontend / "index.html")

    return app


def launch():
    import uvicorn

    if not (Path(__file__).parents[2] / "frontend/dist/index.html").is_file():
        raise ValueError(
            "Chưa có bản frontend đã build. Chạy scripts/Setup-Web.ps1 một lần trước khi mở giao diện."
        )
    uvicorn.run(create_app(legacy=True), host="127.0.0.1", port=int(os.getenv("AVS_PORT", "7860")))
