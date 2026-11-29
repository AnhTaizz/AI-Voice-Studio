"""Metadata and Owner approval extend, rather than replace, the legacy dictionary."""

import json
import re
import time
import uuid

from .quality_store import QualityStore
from .text_intelligence import bounded_text, text_hash


def extended_rules(workspace, voice_id):
    with workspace.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='studio_quality_state'").fetchone():
            return []
        entries = [
            json.loads(row[0])
            for row in db.execute("SELECT payload FROM studio_quality_state WHERE key LIKE 'pronunciation:%'")
        ]
    voice = workspace.service.registry.voice(voice_id) if voice_id else None
    model = workspace.service.registry.model(voice.model_id) if voice else None
    result = []
    for entry in entries:
        if entry["review_status"] != "APPROVED" or not entry.get("enabled", True):
            continue
        compatibility = entry["compatibility"]
        actual = (
            dict(
                voice_id=voice.id,
                voice_version=voice.version,
                model_id=model.id,
                model_revision=model.revision,
                engine=model.engine,
            )
            if voice
            else {}
        )
        if any(value and actual.get(key) != value for key, value in compatibility.items()):
            continue
        result.append(
            dict(
                id=entry["id"],
                source=entry["original_term"],
                target=entry["approved_pronunciation"],
                scope="channel" if entry["scope"] == "series" else entry["scope"],
                scope_id=entry["scope_id"],
                enabled=True,
                version=entry["version"],
                provenance=entry["provenance"],
                review_status=entry["review_status"],
                compatibility=compatibility,
            )
        )
    return result


def pronunciation_receipt(workspace, text, channel, project, voice_id):
    rank = {"global": 0, "channel": 1, "project": 2}
    chosen = {}
    for entry in sorted(
        workspace.entries() + extended_rules(workspace, voice_id), key=lambda e: rank[e["scope"]]
    ):
        if entry["enabled"] and (
            entry["scope"] == "global"
            or entry["scope_id"] == {"channel": channel, "project": project}.get(entry["scope"])
        ):
            chosen[entry["source"]] = entry
    return [
        entry for term, entry in chosen.items() if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text)
    ]


class PronunciationLab:
    def __init__(self, workspace, store=None):
        self.w = workspace
        self.store = store or QualityStore(workspace)

    def save(self, body):
        allowed = {
            "id",
            "version",
            "original_term",
            "language",
            "native_reading",
            "candidates",
            "compatibility",
            "scope",
            "scope_id",
            "provenance",
        }
        if not isinstance(body, dict) or set(body) - allowed:
            raise ValueError("Metadata pronunciation không đúng schema")
        term = bounded_text(body.get("original_term"), 120)
        if term != term.strip() or any(c in term for c in "\r\n<>[]{}"):
            raise ValueError("Tên cần văn bản thuần, không có khoảng trắng ở mép")
        options = body.get("candidates", [])
        if not isinstance(options, list) or not 1 <= len(options) <= 5:
            raise ValueError("Cần 1–5 cách đọc ứng viên")
        normalized = []
        for option in options:
            item = option if isinstance(option, dict) else dict(input=option, provenance="owner-input")
            reading = bounded_text(item.get("input"), 120)
            if any(c in reading for c in "\r\n<>[]{}"):
                raise ValueError("Cách đọc cần văn bản thuần")
            normalized.append(
                dict(
                    input=reading,
                    provenance=str(item.get("provenance", "owner-input"))[:500],
                    review_status="UNREVIEWED",
                )
            )
        language = body.get("language", "und")
        if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2,3}(?:-[A-Z]{2})?", language):
            raise ValueError("Language không hợp lệ")
        native = body.get("native_reading")
        if native is not None:
            bounded_text(native, 200)
        scope = body.get("scope", "project")
        scope_id = str(body.get("scope_id", ""))
        if scope not in ("global", "series", "project") or (scope != "global" and not scope_id):
            raise ValueError("Chọn scope và dự án/series hợp lệ")
        if len(scope_id) > 120:
            raise ValueError("Scope quá dài")
        if scope == "project":
            self.w.get(scope_id)
        if scope == "global":
            scope_id = ""
        compatibility = body.get("compatibility", {})
        if not isinstance(compatibility, dict) or set(compatibility) - {
            "voice_id",
            "voice_version",
            "engine",
            "model_id",
            "model_revision",
        }:
            raise ValueError("Compatibility không hợp lệ")
        if compatibility.get("voice_id"):
            voice = self.w.service.registry.voice(compatibility["voice_id"])
            model = self.w.service.registry.model(voice.model_id)
            actual = dict(
                voice_id=voice.id,
                voice_version=voice.version,
                model_id=model.id,
                model_revision=model.revision,
                engine=model.engine,
            )
            if any(value and actual.get(key) != value for key, value in compatibility.items()):
                raise ValueError("Giọng/model/revision không khớp")
            compatibility = actual
        elif compatibility.get("model_id"):
            model = self.w.service.registry.model(compatibility["model_id"])
            if (
                compatibility.get("engine", model.engine) != model.engine
                or compatibility.get("model_revision", model.revision) != model.revision
            ):
                raise ValueError("Model/engine/revision không khớp")
            compatibility = {**compatibility, "engine": model.engine, "model_revision": model.revision}
        elif compatibility and set(compatibility) != {"engine"}:
            raise ValueError("Cần chọn voice/model trước khi khóa revision")
        elif compatibility and compatibility["engine"] not in {
            "vieneu",
            "vieneu-turbo",
            "piper",
            "mock-tone",
        }:
            raise ValueError("Engine không hợp lệ")
        key = body.get("id") or uuid.uuid4().hex
        if not re.fullmatch(r"[a-f0-9]{32}", key):
            raise ValueError("Entry ID không hợp lệ")
        try:
            old = self.store.get("pronunciation", key)
        except KeyError:
            old = None
        if old and body.get("version") != old["version"]:
            raise ValueError("Cách đọc đã được sửa ở tab khác; hãy tải lại trước khi lưu")
        preserve = (
            old
            and all(
                old[field] == value
                for field, value in dict(
                    original_term=term, scope=scope, scope_id=scope_id, compatibility=compatibility
                ).items()
            )
            and old.get("approved_pronunciation") in [c["input"] for c in normalized]
        )
        payload = dict(
            id=key,
            version=(old["version"] if old else 0) + 1,
            original_term=term,
            language=language,
            native_reading=native,
            candidates=list({item["input"]: item for item in normalized}.values()),
            compatibility=compatibility,
            scope=scope,
            scope_id=scope_id,
            review_status=old["review_status"] if preserve else "UNREVIEWED",
            approved_pronunciation=old.get("approved_pronunciation") if preserve else None,
            provenance=str(body.get("provenance", "owner/local"))[:1000],
            enabled=True,
            updated=time.time(),
            history=(old.get("history", []) + [{k: v for k, v in old.items() if k != "history"}])
            if old
            else [],
        )
        with self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for row in db.execute(
                "SELECT key,payload FROM studio_quality_state WHERE key LIKE 'pronunciation:%'"
            ):
                other = json.loads(row[1])
                if row[0] != "pronunciation:" + key and all(
                    other[field] == payload[field]
                    for field in ("original_term", "scope", "scope_id", "compatibility")
                ):
                    raise ValueError("Mục từ cùng scope/giọng đã tồn tại; hãy sửa mục đã lưu")
            current = db.execute(
                "SELECT payload FROM studio_quality_state WHERE key=?", ("pronunciation:" + key,)
            ).fetchone()
            version = json.loads(current[0])["version"] if current else None
            if version != (old["version"] if old else None):
                raise ValueError("Cách đọc vừa được sửa ở tab khác; hãy tải lại")
            encoded = json.dumps(payload, ensure_ascii=False)
            if len(encoded.encode()) > 1024**2:
                raise ValueError("Lịch sử pronunciation vượt giới hạn lưu trữ")
            db.execute(
                "INSERT INTO studio_quality_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload",
                ("pronunciation:" + key, encoded),
            )
        return payload

    def approve(self, key, reading, version):
        with self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload FROM studio_quality_state WHERE key=?", ("pronunciation:" + key,)
            ).fetchone()
            if not row:
                raise KeyError(key)
            item = json.loads(row[0])
            if version != item["version"]:
                raise ValueError("Cách đọc đã thay đổi; hãy nghe/kiểm tra lại phiên bản mới")
            if reading not in [c["input"] for c in item["candidates"]]:
                raise ValueError("Chọn cách đọc có trong danh sách")
            item["history"].append({k: v for k, v in item.items() if k != "history"})
            item.update(
                version=item["version"] + 1,
                review_status="APPROVED",
                approved_pronunciation=reading,
                reviewed_by="explicit_owner_action",
                updated=time.time(),
            )
            db.execute(
                "UPDATE studio_quality_state SET payload=? WHERE key=?",
                (json.dumps(item, ensure_ascii=False), "pronunciation:" + key),
            )
        return item

    def preview_reapply(self, project_id):
        p = self.w.get(project_id)
        proposed = []
        for s in p["segments"]:
            spoken, revision = self.w.spoken(
                s["original"], p["channel"], p["id"], p["configuration"]["voice"]["id"]
            )
            if spoken != s["spoken"]:
                if (
                    not spoken.strip()
                    or len(spoken) > p["configuration"]["model"]["capabilities"]["max_input_chars"]
                ):
                    raise ValueError("Cách đọc mới vượt giới hạn engine; hãy rút ngắn hoặc chia đoạn trước")
                proposed.append(
                    dict(
                        segment_id=s["id"],
                        position=s["position"],
                        original=s["original"],
                        before=s["spoken"],
                        after=spoken,
                        revision=revision,
                    )
                )
        token = text_hash(json.dumps(dict(project=p, changes=proposed), ensure_ascii=False, sort_keys=True))
        return dict(
            project_id=project_id,
            token=token,
            changes=proposed,
            unchanged=len(p["segments"]) - len(proposed),
            persisted=False,
        )

    def reapply(self, project_id, token):
        with self.w.lock(project_id):
            preview = self.preview_reapply(project_id)
            if token != preview["token"]:
                raise ValueError("Dự án/từ điển đã thay đổi; hãy xem diff mới trước khi áp dụng")
            p = self.w.get(project_id)
            by_id = {item["segment_id"]: item for item in preview["changes"]}
            for segment in p["segments"]:
                if segment["id"] not in by_id:
                    continue
                change = by_id[segment["id"]]
                segment.update(
                    spoken=change["after"],
                    dictionary_fingerprint=change["revision"],
                    status="pending",
                    review="UNREVIEWED",
                    job_id=None,
                    error=None,
                )
                segment["pronunciation_provenance"] = pronunciation_receipt(
                    self.w, segment["original"], p["channel"], p["id"], p["configuration"]["voice"]["id"]
                )
            if by_id:
                p["status"] = "pending"
                self.w.save(p)
            return dict(
                project_id=project_id,
                affected=list(by_id),
                unchanged=preview["unchanged"],
                preserved_audio=True,
            )
