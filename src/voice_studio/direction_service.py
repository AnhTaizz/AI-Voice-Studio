"""Durable, reviewable plans and append-only listening feedback; no implicit synthesis."""

import copy
import json
import time
import uuid

from .dotenv import reject_credentials
from .pronunciation import pronunciation_receipt
from .resources import exclusive_lock
from .text_intelligence import bounded_text, text_hash
from .voice_direction import (
    DIRECTION_SCHEMA,
    VERSION,
    contextual_segments,
    local_directions,
    normalize_punctuation,
    realize,
    source_segments,
    validate_directions,
)
from .web_tasks import Conflict
from .workspace import fingerprint


class DirectionStudio:
    def __init__(self, workspace, store, gemini):
        self.w, self.store, self.gemini = workspace, store, gemini

    def binding(self, text=None, voice_id=None, project_id=None, chunks=None, ids=None):
        channel = ""
        parameters = None
        if project_id:
            project = self.w.get(project_id)
            chunks = [s["original"] for s in project["segments"]]
            ids = [s["id"] for s in project["segments"]]
            text = "".join(chunks)
            voice_id = project["configuration"]["voice"]["id"]
            channel = project["channel"]
            parameters = project["configuration"]["parameters"]
        bounded_text(text, 4000)
        reject_credentials(text)
        configuration = self.w.snapshot(voice_id, parameters)
        configuration["voice"].pop("favorite", None)
        chunks = chunks or contextual_segments(text)
        if "".join(chunks) != text or len(chunks) > 80:
            raise ValueError("Tối đa 80 segment; chunks phải giữ nguyên nguồn")
        sources = source_segments(chunks, ids)
        references = [
            pronunciation_receipt(self.w, s["original"], channel, project_id or "", voice_id) for s in sources
        ]
        return dict(
            text=text,
            sources=sources,
            configuration=configuration,
            project_id=project_id,
            references=references,
            fingerprint=fingerprint(
                dict(
                    version=VERSION,
                    sources=sources,
                    configuration=configuration,
                    references=references,
                    project_id=project_id,
                )
            ),
        )

    def _render(self, plan, directions):
        b = plan["binding"]
        validate_directions(directions, b["sources"])
        engine = b["configuration"]["model"]["engine"]
        plan["directions"] = copy.deepcopy(directions)
        plan["segments"] = [
            realize(d, s, engine, b["configuration"]["parameters"], refs)
            for d, s, refs in zip(directions["segments"], b["sources"], b["references"])
        ]
        plan["content_fingerprint"] = fingerprint(dict(binding=b, directions=directions))
        return plan

    def get(self, key):
        plan = self.store.get("direction", key)
        reject_credentials(json.dumps(plan, ensure_ascii=False))
        expected = fingerprint(dict(binding=plan["binding"], directions=plan["directions"]))
        if plan.get("version") != VERSION or plan.get("content_fingerprint") != expected:
            raise ValueError("Direction cache bị hỏng; giữ bản ghi và tạo kế hoạch Local mới")
        rendered = self._render(copy.deepcopy(plan), plan["directions"])
        if rendered["segments"] != plan["segments"]:
            raise ValueError("Direction realization đã đổi; cần kế hoạch mới")
        return plan

    def create(self, binding, mode="local", supplied=None, *, retry_local_fallback=False):
        reject_credentials(json.dumps(binding, ensure_ascii=False))
        if mode not in ("local", "gemini", "manual"):
            raise ValueError("Chọn Local, Gemini hoặc Manual JSON")
        reject_credentials(json.dumps(supplied, ensure_ascii=False))
        model = self.gemini.effective_config().model if mode == "gemini" else None
        identity = dict(
            version=VERSION, binding=binding["fingerprint"], mode=mode, model=model, supplied=supplied
        )
        key = fingerprint(identity)[:32]
        with exclusive_lock(self.w.settings.assets / "locks/direction" / (key + ".lock")):
            previous = None
            try:
                cached = self.get(key)
                if not (
                    retry_local_fallback
                    and mode == "gemini"
                    and cached["provider"] == "local"
                    and cached["revision"] == 1
                ):
                    return {**cached, "cache_hit": True}
                previous = cached
            except KeyError:
                pass
            provider, warning, usage = mode, None, None
            if mode == "gemini":
                try:
                    directions, usage = self.gemini.structured_direction(
                        binding["text"], binding["sources"], DIRECTION_SCHEMA, validate_directions
                    )
                except ValueError as error:
                    if previous is not None:
                        return {**previous, "cache_hit": True, "warning": str(error)}
                    provider, warning = "local", str(error)
                    directions = local_directions(binding["sources"])
            elif mode == "manual":
                directions = validate_directions(supplied, binding["sources"])
            else:
                directions = local_directions(binding["sources"])
            plan = dict(
                id=key,
                version=VERSION,
                schema_version=1,
                revision=1,
                created=time.time(),
                original_text_hash=text_hash(binding["text"]),
                binding=copy.deepcopy(binding),
                requested_provider=mode,
                provider=provider,
                model=model,
                cache_hit=False,
                warning=warning,
                usage=usage,
                provenance="model proposal"
                if provider == "gemini"
                else "manual proposal"
                if provider == "manual"
                else "local context heuristic; unverified",
                voice_quality_approval="PENDING_OWNER_REVIEW",
            )
            self._render(plan, directions)
            if previous is not None:
                self.store.put("direction_history", key + ":1", previous)
                plan["revision"] = previous["revision"] + 1
            self.store.put("direction", key, plan)
            return plan

    def fresh(self, plan):
        b = plan["binding"]
        current = self.binding(
            b["text"],
            b["configuration"]["voice"]["id"],
            b["project_id"],
            [s["original"] for s in b["sources"]],
            [s["segment_id"] for s in b["sources"]],
        )
        if current["fingerprint"] != b["fingerprint"]:
            raise Conflict("Nguồn, từ điển hoặc cấu hình đã đổi; tạo kế hoạch mới")

    def edit(self, key, revision, directions):
        reject_credentials(json.dumps(directions, ensure_ascii=False))
        with exclusive_lock(self.w.settings.assets / "locks/direction" / (key + ".lock")):
            plan = self.get(key)
            self.fresh(plan)
            if type(revision) is not int or plan["revision"] != revision:
                raise Conflict("Kế hoạch đã được sửa ở tab khác; tải lại trước khi lưu")
            previous = dict(revision=plan["revision"], directions=plan["directions"], created=time.time())
            self._render(plan, directions)
            plan.update(revision=revision + 1, updated=time.time(), provenance="explicit_owner_edit")
            self.store.put("direction_history", key + ":" + str(revision), previous)
            return self.store.put("direction", key, plan)

    def apply_to_project(self, key, project_id):
        """Explicit opt-in, usually a cloned study. Preserve prior audio and approved dictionaries."""
        plan = self.get(key)
        self.fresh(plan)
        with self.w.lock(project_id):
            project = self.w.get(project_id)
            configuration = copy.deepcopy(project["configuration"])
            configuration["voice"].pop("favorite", None)
            if fingerprint(configuration) != fingerprint(plan["binding"]["configuration"]):
                raise ValueError("Cấu hình project không khớp kế hoạch")
            if [s["original"] for s in project["segments"]] != [s["original"] for s in plan["segments"]]:
                raise ValueError("Segmentation không khớp kế hoạch")
            for segment, direction in zip(project["segments"], plan["segments"]):
                spoken, revision = self.w.spoken(
                    segment["original"],
                    project["channel"],
                    project_id,
                    project["configuration"]["voice"]["id"],
                )
                spoken = normalize_punctuation(spoken)
                receipt = dict(plan_id=key, plan_revision=plan["revision"], **copy.deepcopy(direction))
                changed = (
                    segment.get("direction", {}).get("realization_fingerprint")
                    != direction["realization_fingerprint"]
                )
                if changed or spoken != segment["spoken"]:
                    segment.update(status="pending", job_id=None, review="UNREVIEWED", error=None)
                segment.update(direction=receipt, spoken=spoken, dictionary_fingerprint=revision)
            project["direction_plan"] = dict(id=key, revision=plan["revision"])
            project["status"] = (
                "pending" if not all(self.w.valid(s) for s in project["segments"]) else "succeeded"
            )
            self.w.save(project)
            return project

    def feedback(self, plan_id, body):
        plan = self.get(plan_id)
        if not isinstance(body.get("comment", ""), str) or len(body.get("comment", "")) > 2000:
            raise ValueError("Nhận xét tối đa 2000 ký tự")
        reject_credentials(json.dumps(body, ensure_ascii=False))
        issues = body.get("issues", [])
        allowed = {"stress", "pace", "pause", "emotion", "pronunciation", "omission", "repetition", "other"}
        if not isinstance(issues, list) or not issues or any(i not in allowed for i in issues):
            raise ValueError("Chọn ít nhất một loại lỗi nghe")
        project = self.w.get(body["project_id"])
        segment = next((s for s in project["segments"] if s["id"] == body["segment_id"]), None)
        if not segment or not self.w.valid(segment):
            raise ValueError("Cần audio hợp lệ cho segment nhận xét")
        linked = segment["current"].get("direction", {})
        if linked.get("plan_id") != plan_id or linked.get("plan_revision") != plan["revision"]:
            raise Conflict("Audio không gắn với revision của kế hoạch này")
        current = segment["current"]
        if body.get("audio_sha256") != current["sha256"]:
            raise Conflict("Audio đã đổi; nghe lại trước khi lưu feedback")
        at = body.get("at_seconds", 0)
        if type(at) not in (int, float) or not 0 <= at <= current["duration"]:
            raise ValueError("Mốc lỗi nằm ngoài audio")
        key = uuid.uuid4().hex
        record = dict(
            id=key,
            created=time.time(),
            source="explicit_owner_feedback",
            plan_id=plan_id,
            plan_revision=plan["revision"],
            project_id=project["id"],
            segment_id=segment["id"],
            original_text_hash=text_hash(segment["original"]),
            job_id=current["job_id"],
            audio_sha256=current["sha256"],
            issues=sorted(set(issues)),
            at_seconds=at,
            comment=body.get("comment", ""),
            intended=linked["intended"],
            effective=linked["effective"],
            configuration=copy.deepcopy(project["configuration"]),
            approval="NOT_A_VOICE_QUALITY_APPROVAL",
        )
        return self.store.put("direction_feedback", key, record)
