"""Owner reviews, provenance and verified previews; never invent listening scores."""

import json
import math
import uuid
from dataclasses import asdict
from pathlib import Path

from .contracts import SynthesisRequest
from .engine_catalog import EngineCatalog
from .production import ARTIFACT_ERRORS, cache_identity
from .resources import exclusive_lock

RATING_FIELDS = ("naturalness", "pleasantness", "expressiveness", "prosody", "pronunciation")
PREVIEW_TEXT = "Buổi sáng, ánh nắng nhẹ chiếu qua khung cửa. Cô gái mở cuốn sổ nhỏ và viết về chuyến đi sắp tới. Mỗi trang giấy là một lời hẹn với những điều chưa biết."


def default_parameters(model):
    parameters = {"seed": 0} if model.engine in ("mock", "vieneu-nano") else {}
    if model.capabilities.speed_control:
        parameters["speed"] = 1.0
    return parameters


class VoiceLibrary:
    def __init__(self, service):
        self.service = service
        self.registry = service.registry
        self.settings = service.settings

    def rows(self, query="", engine="", language="", gender="", status="", favorites=False, sort="name"):
        states = {}
        rows = []
        for voice in self.registry.voices(favorites=favorites):
            if voice.model_id == "mock-v1":
                continue
            model = self.registry.model(voice.model_id)
            metadata = self.registry.discovery(voice.id)
            from .custom_voices import profile_for

            profile = profile_for(
                self.registry,
                voice.speaker_identity if voice.reference.startswith("custom-reference:") else voice.id,
            )
            if profile.get("archived"):
                continue
            if voice.reference.startswith("custom-reference:") and not any(
                a["reference_version"] == voice.id.rsplit("-", 1)[-1] for a in profile.get("approvals", [])
            ):
                continue
            display_name = profile.get("name", voice.name)
            reviews = self.registry.reviews(voice.id)
            latest = reviews[0] if reviews else None
            tags = latest["tags"] if latest else []
            if model.id not in states:
                states[model.id] = self.health(model)
            health = states[model.id]
            actual_gender = profile.get("gender") or metadata.get("gender") or "unknown"
            if (
                (engine and model.engine != engine)
                or (language and voice.language != language)
                or (gender and actual_gender != gender)
                or (status and health["status"] != status)
                or query.casefold()
                not in f"{display_name} {profile.get('description', '')} {profile.get('region', '')} {' '.join(profile.get('tags', tags))}".casefold()
            ):
                continue
            rows.append(
                {
                    "id": voice.id,
                    "name": display_name,
                    "engine": model.engine,
                    "language": voice.language,
                    "kind": profile.get("kind", "builtin"),
                    "profile_id": profile.get("id", voice.id),
                    "region": profile.get("region", ""),
                    "default_reference": profile.get("active_reference") == voice.id.rsplit("-", 1)[-1]
                    if voice.reference.startswith("custom-reference:")
                    else False,
                    "reference_version": voice.id.rsplit("-", 1)[-1]
                    if voice.reference.startswith("custom-reference:")
                    else None,
                    "gender": actual_gender,
                    "engine_status": health.get("engine_status", "UNAVAILABLE"),
                    "model_status": health["status"],
                    "favorite": voice.favorite,
                    "owner_rating": latest["mean"] if latest else None,
                    "tags": profile.get("tags", tags),
                    "owner_review_status": "REVIEWED" if latest else "UNRATED",
                    "voice_quality_approval": "PENDING_OWNER_APPROVAL",
                }
            )
        rows.sort(
            key=(lambda r: (r["owner_rating"] is None, -(r["owner_rating"] or 0), r["name"]))
            if sort == "rating"
            else lambda r: (r["name"].casefold(), r["engine"])
        )
        return rows

    def health(self, model):
        return EngineCatalog(self.service).status(model)

    def details(self, voice_id):
        voice = self.registry.voice(voice_id)
        model = self.registry.model(voice.model_id)
        return {
            "voice": asdict(voice),
            "model": asdict(model),
            "model_health": self.health(model),
            "upstream_metadata": self.registry.discovery(voice_id),
            "owner_reviews": self.registry.reviews(voice_id),
            "commercial_rights_review": "OWNER_RIGHTS_REVIEW_REQUIRED",
            "experiment_permission": "See source/weights/voice-rights fields; no commercial clearance inferred",
            "review_policy": "Owner scores are append-only; upstream descriptions are not listening ratings",
        }

    def save_review(self, voice_id, scores, comment="", tags=(), job_id=None):
        if set(scores) != set(RATING_FIELDS):
            raise ValueError("Enter all five owner ratings explicitly")
        for value in scores.values():
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value != int(value)
                or not 1 <= value <= 5
            ):
                raise ValueError("Owner ratings must be integers 1..5")
        if len(comment) > 4000 or len(tags) > 20 or any(not isinstance(t, str) or len(t) > 80 for t in tags):
            raise ValueError("Comment/tags exceed limits")
        voice = self.registry.voice(voice_id)
        if job_id:
            job = self.registry.job(job_id)
            if job["request"]["voice_id"] != voice_id or not self.service._existing_result(job):
                raise ValueError("Review job does not belong to this voice or has invalid audio")
        payload = {
            "scores": {k: int(v) for k, v in scores.items()},
            "mean": sum(scores.values()) / 5,
            "comment": comment,
            "tags": list(dict.fromkeys(t.strip() for t in tags if t.strip())),
            "voice_version": voice.version,
            "model_revision": voice.model_revision,
            "reviewer": "owner",
            "job_id": job_id,
            "commercial_rights_approval": False,
        }
        key = uuid.uuid4().hex
        self.registry.add_review(key, voice_id, payload)
        return {"id": key, **payload}

    def _preview_request(self, voice_id, text):
        voice = self.registry.voice(voice_id)
        model = self.registry.model(voice.model_id)
        request = SynthesisRequest(
            text, voice_id, language=voice.language, parameters=default_parameters(model)
        )
        request.validate(model, voice)
        return request, cache_identity(request, model, voice)

    def existing_preview(self, voice_id, text=PREVIEW_TEXT):
        request, fingerprint = self._preview_request(voice_id, text)
        recorded = self.registry.preview(fingerprint)
        try:
            candidates = [self.registry.job(recorded)] if recorded else []
        except KeyError:
            candidates = []
        candidates += reversed(self.registry.jobs())
        seen = set()
        for job in candidates:
            if job["id"] in seen:
                continue
            seen.add(job["id"])
            if job["status"] != "succeeded" or job["request"]["voice_id"] != voice_id:
                continue
            try:
                old = SynthesisRequest(**job["request"])
                voice = self.registry.voice(voice_id)
                if cache_identity(old, self.registry.model(voice.model_id), voice) != fingerprint:
                    continue
                result = self.service._existing_result(job)
                if result:
                    self.registry.record_preview(voice_id, fingerprint, job["id"])
                    return {
                        **result,
                        "preview_reused": True,
                        "applied_parameters": request.resolved_parameters(
                            self.registry.model(voice.model_id).engine
                        ),
                    }
            except ARTIFACT_ERRORS:
                continue
        return None

    def preview(self, voice_id, text=PREVIEW_TEXT):
        request, fingerprint = self._preview_request(voice_id, text)
        with exclusive_lock(self.settings.assets / "locks/previews" / (fingerprint + ".lock")):
            existing = self.existing_preview(voice_id, text)
            if existing:
                return existing
            result = self.service.generate(request)
            self.registry.record_preview(voice_id, fingerprint, result["job_id"])
            return {
                **result,
                "preview_reused": False,
                "applied_parameters": request.resolved_parameters(
                    self.registry.model(self.registry.voice(voice_id).model_id).engine
                ),
            }

    def export_reviews(self, target):
        data = [{"voice": asdict(v), "reviews": self.registry.reviews(v.id)} for v in self.registry.voices()]
        Path(target).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
