"""Consented single-speaker corpus and reference versions in the existing voice registry."""

import copy
import hashlib
import json
import math
import re
import shutil
import sqlite3
import subprocess
import time
import uuid
import wave
from pathlib import Path

import psutil

from .artifacts import atomic_copy, write_json
from .audio import inspect_wav
from .contracts import SynthesisRequest, Voice
from .dotenv import reject_credentials
from .model_manager import read_lock, register_model
from .resources import exclusive_lock, preflight, sha256

BASE_MODEL = "vieneu-turbo-fp32"
CUSTOM_MODEL = "vieneu-turbo-reference-v1"
MAX_UPLOAD = 64 * 1024**2
MAX_SECONDS = 600
FORMATS = {".wav": "wav", ".mp3": "mp3", ".flac": "flac", ".ogg": "ogg", ".m4a": "mov", ".aac": "aac"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def identity(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value):
        raise ValueError("Invalid voice/artifact identifier")
    return value


def text(value, limit=2000):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("Text exceeds limit")
    reject_credentials(value)
    return value.strip()


def language_tag(value):
    value = text(value, 35).lower()
    if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", value):
        raise ValueError("Use a language tag such as vi, en or ja; und for unspecified")
    return value


def media_tool(name):
    path = shutil.which(name)
    if not path:
        raise ValueError("BLOCKED_BACKEND: FFmpeg/ffprobe is required for audio import")
    return path


def media(command):
    # No shell, remote protocols, inherited credentials or unbounded execution/output.
    env = {
        k: v
        for k, v in __import__("os").environ.items()
        if k in ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP")
    }
    result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120)
    if result.returncode:
        raise ValueError("Audio decode failed; unsupported or corrupt media")
    if len(result.stdout) > 256 * 1024:
        raise ValueError("Unexpected media metadata size")
    return result.stdout


def normalize(source, destination, start=None, duration=None, demux=None):
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        media_tool("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "2",
        "-protocol_whitelist",
        "file,pipe",
    ]
    if demux:
        command += ["-f", demux]
    command += ["-i", str(source)]
    if start is not None:
        command += ["-ss", str(start), "-t", str(duration)]
    if start is None:
        command += ["-t", str(MAX_SECONDS + 1)]
    command += [
        "-map",
        "0:a:0",
        "-vn",
        "-ac",
        "1",
        "-ar",
        "48000",
        "-c:a",
        "pcm_s16le",
        "-map_metadata",
        "-1",
        "-f",
        "wav",
        "-n",
        str(destination),
    ]
    media(command)
    quality = inspect_wav(destination)
    with wave.open(str(destination), "rb") as audio:
        from array import array

        samples = array("h", audio.readframes(audio.getnframes()))
    quality["silence_fraction"] = sum(abs(v) <= 32 for v in samples) / len(samples)
    quality["normalization"] = "resample/downmix/PCM16 only; no loudness gain or denoising"
    return quality


class VoiceCorpus:
    def __init__(self, service):
        self.service, self.registry, self.settings = service, service.registry, service.settings
        self.root = self.settings.assets / "voices"
        with exclusive_lock(self.settings.assets / "locks/custom-voice-schema.lock"):
            with self.registry.connect() as db:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE name='voice_assets'").fetchone():
                    backup = Path(str(self.registry.path) + ".custom-v1.backup")
                    if not backup.exists():
                        with sqlite3.connect(backup) as dst:
                            db.backup(dst)
                    db.execute("CREATE TABLE voice_assets(id TEXT PRIMARY KEY,payload TEXT NOT NULL)")

    def folder(self, key):
        root = self.root.resolve()
        path = (root / identity(key)).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Voice storage escapes assets")
        return path

    def profiles(self):
        with self.registry.connect() as db:
            return [
                json.loads(r[0]) for r in db.execute("SELECT payload FROM voice_assets ORDER BY rowid DESC")
            ]

    def get(self, key):
        with self.registry.connect() as db:
            row = db.execute("SELECT payload FROM voice_assets WHERE id=?", (identity(key),)).fetchone()
        if not row:
            raise KeyError("Voice profile missing")
        return json.loads(row[0])

    def save(self, profile):
        reject_credentials(json.dumps(profile, ensure_ascii=False))
        folder = self.folder(profile["id"])
        preflight(self.settings, len(json.dumps(profile).encode()) * 4 + 4096)
        if len(json.dumps(profile).encode()) > 4 * 1024**2:
            raise ValueError("Voice metadata exceeds bounded storage")
        profile["revision"] += 1
        profile["updated"] = time.time()
        version = folder / f"metadata.v{profile['revision']:06d}.json"
        while version.exists():
            profile["revision"] += 1
            version = folder / f"metadata.v{profile['revision']:06d}.json"
        write_json(version, profile)
        with self.registry.connect() as db:
            db.execute(
                "INSERT INTO voice_assets VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                (profile["id"], json.dumps(profile, ensure_ascii=False)),
            )
        write_json(folder / "metadata.json", profile)
        return profile

    def create(self, body):
        rights = body.get("rights", {})
        if not isinstance(rights, dict):
            raise ValueError("Rights must be an explicit declaration")
        if set(rights) - {"source", "evidence", "speaker", "store", "clone", "commercial", "training"}:
            raise ValueError("Unknown rights field")
        corpus_only = body.get("corpus_only", False)
        if type(corpus_only) is not bool:
            raise ValueError("corpus_only must be explicit")
        if rights.get("store") is not True or (not corpus_only and rights.get("clone") is not True):
            raise ValueError(
                "Explicit storage and cloning permission are required, or choose corpus-only without cloning"
            )
        if corpus_only and rights.get("clone"):
            raise ValueError("Corpus-only cannot imply cloning permission")
        if any(type(rights.get(k, False)) is not bool for k in ("store", "clone", "commercial", "training")):
            raise ValueError("Rights declarations must be explicit booleans")
        for k in ("source", "evidence", "speaker"):
            if not text(rights.get(k, "")):
                raise ValueError("Source, speaker identity and consent evidence are required")
        name = text(body.get("name", ""), 100)
        if not name:
            raise ValueError("Voice name is required")
        register_model(self.registry, read_lock(BASE_MODEL))
        key = "cv-" + uuid.uuid4().hex
        profile = dict(
            id=key,
            kind="custom_reference",
            corpus_only=corpus_only,
            language=language_tag(body.get("language", "vi")),
            compatible_engines=["vieneu-turbo"],
            name=name,
            description=text(body.get("description", "")),
            gender=text(body.get("gender", "unknown"), 40),
            region=text(body.get("region", ""), 80),
            style=text(body.get("style", ""), 150),
            tags=[],
            group="",
            archived=False,
            model_id=CUSTOM_MODEL,
            base_model_id=BASE_MODEL,
            model_revision=read_lock(BASE_MODEL)["revision"],
            revision=0,
            created=time.time(),
            rights={
                **rights,
                "status": "OWNER_DECLARED",
                "commercial_status": "PENDING",
                "training_status": "PENDING",
            },
            review_status="BLOCKED_INPUT",
            production_approved=False,
            audio=[],
            clips=[],
            references=[],
            datasets=[],
            approvals=[],
        )
        for name in ("raw_audio", "references", "corpus", "datasets", "adapters", "evaluations"):
            (self.folder(key) / name).mkdir(parents=True, exist_ok=True)
        write_json(self.folder(key) / "rights.json", profile["rights"])
        return self.save(profile)

    def metadata(self, key, body):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            try:
                profile = self.get(key)
            except KeyError:
                voice = self.registry.voice(key)
                profile = dict(
                    id=key,
                    kind="builtin",
                    name=voice.name,
                    description="",
                    gender="unknown",
                    region="",
                    style=voice.style,
                    tags=[],
                    group="",
                    archived=False,
                    model_id=voice.model_id,
                    revision=0,
                    created=time.time(),
                )
            if body.get("revision") != profile["revision"]:
                raise ValueError("Voice changed; reload before saving")
            if set(body) - {
                "revision",
                "name",
                "description",
                "gender",
                "region",
                "style",
                "tags",
                "group",
                "archived",
                "language",
            }:
                raise ValueError("Identity/reference/rights cannot be changed as display metadata")
            for key in ("name", "description", "gender", "region", "style", "group"):
                if key in body:
                    profile[key] = text(body[key], 2000 if key == "description" else 100)
            if not profile["name"]:
                raise ValueError("Voice name is required")
            if "language" in body:
                profile["language"] = language_tag(body["language"])
            if "tags" in body:
                if not isinstance(body["tags"], list) or len(body["tags"]) > 20:
                    raise ValueError("At most 20 tags")
                profile["tags"] = list(dict.fromkeys(text(v, 80) for v in body["tags"] if v.strip()))
            if "archived" in body:
                if type(body["archived"]) is not bool:
                    raise ValueError("Archived must be boolean")
                profile["archived"] = body["archived"]
            return self.save(profile)

    def import_audio(self, key, filename, source):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile = self.get(key)
            self.require_rights(profile)
            suffix = Path(filename).suffix.lower()
            if suffix not in FORMATS or not 0 < source.stat().st_size <= MAX_UPLOAD:
                raise ValueError("Use WAV/MP3/FLAC/OGG/M4A/AAC, at most 64 MiB")
            checksum = sha256(source)
            for other in self.profiles():
                for existing in other.get("audio", []):
                    if existing["source_sha256"] == checksum:
                        if other["id"] != key:
                            raise ValueError(
                                "Duplicate audio belongs to another speaker profile; no automatic reassignment"
                            )
                        self.audio_path(profile, existing, raw=True)
                        return dict(**existing, duplicate=True, duplicate_basis="source_sha256")
            preflight(self.settings, MAX_UPLOAD + MAX_SECONDS * 48000 * 2 + 4 * 1024**2)
            if psutil.virtual_memory().available < 256 * 1024**2:
                raise MemoryError("Insufficient available RAM for audio normalization")
            data = json.loads(
                media(
                    [
                        media_tool("ffprobe"),
                        "-v",
                        "error",
                        "-protocol_whitelist",
                        "file,pipe",
                        "-f",
                        FORMATS[suffix],
                        "-show_format",
                        "-show_streams",
                        "-of",
                        "json",
                        str(source),
                    ]
                )
            )
            streams = [v for v in data.get("streams", []) if v.get("codec_type") == "audio"]
            duration = float(data.get("format", {}).get("duration", 0))
            if len(streams) != 1 or not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
                raise ValueError("One audio stream and duration 0..600 seconds are required")
            audio_id = "a-" + uuid.uuid4().hex
            raw = self.folder(key) / "raw_audio" / (audio_id + suffix)
            normalized = raw.with_suffix(".normalized.wav")
            atomic_copy(source, raw)
            quality = normalize(raw, normalized, demux=FORMATS[suffix])
            from .corpus_manager import signal_summary

            quality.update(signal_summary(normalized))
            normalized_sha = sha256(normalized)
            for other in self.profiles():
                for existing in other.get("audio", []):
                    if existing["normalized_sha256"] == normalized_sha:
                        self.audio_path(other, existing)
                        for duplicate_path in (raw, normalized):
                            if not duplicate_path.resolve().is_relative_to(self.folder(key)):
                                raise ValueError("Duplicate cleanup escapes own profile")
                            duplicate_path.unlink()
                        if other["id"] != key:
                            raise ValueError("Duplicate normalized audio belongs to another speaker profile")
                        return dict(**existing, duplicate=True, duplicate_basis="normalized_sha256")
            if quality["duration_seconds"] > MAX_SECONDS:
                raise ValueError("Decoded duration exceeds limit")
            row = dict(
                id=audio_id,
                original_filename=text(Path(filename).name, 200),
                raw_path=raw.relative_to(self.settings.assets).as_posix(),
                source_sha256=checksum,
                speaker_id=profile["rights"]["speaker"],
                language=profile.get("language", "und"),
                normalized_path=normalized.relative_to(self.settings.assets).as_posix(),
                normalized_sha256=normalized_sha,
                source_sample_rate=int(streams[0]["sample_rate"]),
                source_channels=streams[0]["channels"],
                quality=quality,
                rights_status=profile["rights"]["status"],
                created=time.time(),
            )
            profile["audio"].append(row)
            profile["review_status"] = "REFERENCE_REQUIRED"
            self.save(profile)
            return row

    def require_rights(self, profile, cloning=False):
        if (
            profile.get("archived")
            or (cloning and profile["rights"].get("clone") is not True)
            or profile["rights"].get("store") is not True
        ):
            raise ValueError("Voice is archived or lacks cloning/storage consent")

    def audio_path(self, profile, row, raw=False):
        field = "raw_path" if raw else "normalized_path"
        checksum = "source_sha256" if raw else "normalized_sha256"
        path = (self.settings.assets / row[field]).resolve()
        if not path.is_relative_to(self.folder(profile["id"])) or sha256(path) != row[checksum]:
            raise ValueError("Source audio identity/checksum changed")
        return path

    def clip(self, key, body, reference=False):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            return self._clip(self.get(key), body, reference)

    def _clip(self, profile, body, reference=False, supersedes=None):
        key = profile["id"]
        self.require_rights(profile, cloning=reference)
        if body.get("speaker_id", profile["rights"]["speaker"]) != profile["rights"]["speaker"]:
            raise ValueError("A clip must retain the declared speaker; use a separate speaker profile")
        source = next((v for v in profile["audio"] if v["id"] == body.get("audio_id")), None)
        if not source:
            raise ValueError("Select audio from this speaker's corpus")
        start, end = body.get("start"), body.get("end")
        if (
            any(type(v) not in (float, int) or not math.isfinite(v) for v in (start, end))
            or not 0 <= start < end <= source["quality"]["duration_seconds"]
        ):
            raise ValueError("Invalid clip boundaries")
        if reference and not 3 <= end - start <= 8:
            raise ValueError("Turbo reference must be 3..8 seconds; no silent truncation")
        if not reference and end - start > 120:
            raise ValueError("Corpus clip must be at most 120 seconds")
        kind = "references" if reference else "clips"
        key_id = f"r{len(profile[kind]) + 1:04d}" if reference else "c-" + uuid.uuid4().hex
        folder = self.folder(key) / ("references" if reference else "corpus") / key_id
        while reference and folder.exists():
            key_id = f"r{int(key_id[1:]) + 1:04d}"
            folder = self.folder(key) / "references" / key_id
        folder.mkdir(parents=True, exist_ok=False)
        target = folder / "audio.wav"
        preflight(self.settings, int((end - start) * 48000 * 2) + 65536)
        quality = normalize(self.audio_path(profile, source), target, start=start, duration=end - start)
        from .corpus_manager import signal_summary

        quality.update(signal_summary(target))
        if reference and (quality["findings"] or quality["silence_fraction"] > 0.5):
            raise ValueError("Reference QC rejected: choose a clean, unclipped speaking segment")
        row = dict(
            id=key_id,
            voice_id=key,
            speaker_id=profile["rights"]["speaker"],
            supersedes=supersedes,
            source_audio_id=source["id"],
            source_audio_sha256=source["source_sha256"],
            start=start,
            end=end,
            transcript=text(body.get("transcript", ""), 8000),
            language=language_tag(body.get("language", profile.get("language", "vi"))),
            compatible_engines=["vieneu-turbo"] if reference else [],
            style=text(body.get("style", ""), 150),
            duration=quality["duration_seconds"],
            sample_rate=48000,
            quality=quality,
            quality_status="OWNER_REVIEW_REQUIRED",
            rights_status=profile["rights"]["status"],
            dataset_version=None,
            created=time.time(),
            path=target.relative_to(self.settings.assets).as_posix(),
            audio_sha256=sha256(target),
            model_revision=profile["model_revision"] if reference else None,
            reference_version=key_id if reference else None,
        )
        write_json(folder / "metadata.json", row)
        profile[kind].append(row)
        if reference:
            profile["review_status"] = "ENROLLMENT_REQUIRED"
        self.save(profile)
        return row

    def propose_segments(self, key, audio_id, body):
        from .corpus_manager import proposals

        profile = self.get(key)
        self.require_rights(profile)
        row = next((a for a in profile["audio"] if a["id"] == audio_id), None)
        if not row:
            raise KeyError("Source audio missing")
        if psutil.virtual_memory().available < 256 * 1024**2:
            raise MemoryError("Insufficient available RAM for corpus signals")
        return proposals(self.audio_path(profile, row), body)

    def create_segments(self, key, body):
        ranges = body.get("ranges")
        if not isinstance(ranges, list) or not 1 <= len(ranges) <= 100:
            raise ValueError("Select 1..100 reviewed segmentation ranges")
        created, duplicates = [], []
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile = self.get(key)
            self.require_rights(profile)
            for bounds in ranges:
                if not isinstance(bounds, dict) or set(bounds) - {
                    "start",
                    "end",
                    "transcript",
                    "style",
                    "language",
                }:
                    raise ValueError("Unknown segment fields")
                duplicate = next(
                    (
                        c
                        for c in profile["clips"]
                        if not c.get("superseded_by")
                        and c["source_audio_id"] == body["audio_id"]
                        and c["start"] == bounds.get("start")
                        and c["end"] == bounds.get("end")
                    ),
                    None,
                )
                if duplicate:
                    duplicates.append(duplicate["id"])
                else:
                    created.append(self._clip(profile, dict(bounds, audio_id=body["audio_id"])))
        return dict(created=created, duplicates=duplicates, automatic_approval=False)

    def recut(self, key, cid, body):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile = self.get(key)
            self.require_rights(profile)
            old = next((c for c in profile["clips"] if c["id"] == cid), None)
            if not old or old.get("superseded_by") or old.get("version", 1) != body.get("version"):
                raise ValueError("Clip changed or was superseded; reload before adjusting boundaries")
            new = self._clip(
                profile,
                dict(
                    audio_id=old["source_audio_id"],
                    start=body.get("start"),
                    end=body.get("end"),
                    transcript=old["transcript"],
                    language=old.get("language", "und"),
                    style=old.get("style", ""),
                ),
                supersedes=cid,
            )
            old["superseded_by"] = new["id"]
            old["version"] = old.get("version", 1) + 1
            write_json(self.folder(key) / "corpus" / cid / f"metadata.v{old['version']:06d}.json", old)
            self.save(profile)
            return new

    def reference(self, key, ref):
        profile = self.get(key)
        row = next((v for v in profile["references"] if v["id"] == ref), None)
        if not row:
            raise KeyError("Reference version missing")
        path = (self.settings.assets / row["path"]).resolve()
        if not path.is_relative_to(self.folder(key)) or sha256(path) != row["audio_sha256"]:
            raise ValueError("Reference checksum changed")
        return profile, row, path

    def enroll(self, key, ref):
        from .custom_voice_backend import enroll_reference

        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile, row, path = self.reference(key, ref)
            self.require_rights(profile, cloning=True)
            if row.get("language", "vi") not in read_lock(CUSTOM_MODEL)["capabilities"]["languages"]:
                raise ValueError(
                    "Current Turbo adapter language is unsupported; retain this language in corpus for a compatible future engine"
                )
            codes = enroll_reference(self.service, path, row)
            register_model(self.registry, read_lock(CUSTOM_MODEL))
            entry = key + "-" + ref
            voice = Voice(
                entry,
                profile["name"],
                key,
                row["style"],
                CUSTOM_MODEL,
                row["model_revision"],
                "custom-reference:" + row["path"].rsplit("/", 1)[0] + "/enrollment.json:" + codes["sha256"],
                row["audio_sha256"],
            )
            try:
                existing = self.registry.voice(entry)
                if (existing.reference, existing.version, existing.speaker_identity) != (
                    voice.reference,
                    voice.version,
                    voice.speaker_identity,
                ):
                    raise ValueError("Registered custom voice identity changed")
            except KeyError:
                self.registry.add_voice(voice)
            if not profile.get("approvals"):
                profile["review_status"] = "PREVIEW_REQUIRED"
            self.save(profile)
            return dict(voice_id=entry, reference_version=ref, cache_reused=codes["cache_reused"])

    def preview(self, key, ref, content):
        content = text(content, 600)
        if not content:
            raise ValueError("Preview text is required")
        self.enroll(key, ref)
        request = SynthesisRequest(content, key + "-" + ref)
        result = self.service.generate(request, allow_unapproved_custom=True)
        return self._record_preview(key, ref, content, result)

    def _record_preview(self, key, ref, content, result):
        profile, row, _ = self.reference(key, ref)
        receipt = dict(
            reference_version=ref,
            audio_sha256=sha256(Path(result["audio"])),
            job_id=result["job_id"],
            text=content,
            reference_sha256=row["audio_sha256"],
            created=time.time(),
            owner_approved=False,
            metrics=result["metrics"],
        )
        write_json(self.folder(key) / "evaluations" / (result["job_id"] + ".json"), receipt)
        with exclusive_lock(self.settings.assets / "locks/voices" / (key + ".lock")):
            profile = self.get(key)
            profile["review_status"] = "LISTENING_PENDING"
            self.save(profile)
        return dict(
            **receipt,
            audio_url=f"/api/v1/custom-voices/{key}/previews/{result['job_id']}/audio",
        )

    def preview_many(self, key, ref, contents):
        from .custom_voice_backend import render_preview_batch

        if not isinstance(contents, list) or not 1 <= len(contents) <= 4:
            raise ValueError("Preview batch requires 1..4 texts")
        contents = [text(t, 600) for t in contents]
        self.enroll(key, ref)
        result = render_preview_batch(self.service, self.registry.voice(key + "-" + ref), contents)
        return dict(
            items=[self._record_preview(key, ref, item["text"], item["result"]) for item in result["items"]],
            status=result["status"],
            failed=result["failed"],
            model_loads=result["model_loads"],
        )

    def approve(self, key, ref, body):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile, row, _ = self.reference(key, ref)
            self.require_rights(profile, cloning=True)
            if body.get("listening_approved") is not True:
                raise ValueError("Explicit Owner listening approval is required")
            job_id = identity(body.get("job_id"))
            receipt = json.loads(
                (self.folder(key) / "evaluations" / (job_id + ".json")).read_text(encoding="utf-8")
            )
            job = self.registry.job(job_id)
            result = self.service._existing_result(job)
            if (
                not result
                or job["request"]["voice_id"] != key + "-" + ref
                or receipt["reference_sha256"] != row["audio_sha256"]
                or receipt["reference_version"] != ref
                or receipt["audio_sha256"] != sha256(Path(result["audio"]))
            ):
                raise ValueError("A valid matching preview is required before registration")
            profile["approvals"].append(
                dict(
                    reference_version=ref,
                    job_id=job_id,
                    audio_sha256=receipt["audio_sha256"],
                    created=time.time(),
                    source="explicit_owner_listening",
                )
            )
            profile["production_approved"] = True
            profile.setdefault("active_reference", ref)
            profile["review_status"] = "OWNER_LISTENING_APPROVED"
            return self.save(profile)

    def update_clip(self, key, cid, body):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile = self.get(key)
            self.require_rights(profile)
            row = next((v for v in profile["clips"] if v["id"] == cid), None)
            if not row or body.get("version") != row.get("version", 1):
                raise ValueError("Clip changed; reload before editing transcript")
            if set(body) - {"version", "transcript", "style", "language", "quality_status"}:
                raise ValueError("Source audio/clip bounds cannot be overwritten")
            requested_status = body.get("quality_status")
            if requested_status is not None and requested_status not in (
                "OWNER_APPROVED",
                "OWNER_REJECTED",
                "OWNER_REVIEW_REQUIRED",
            ):
                raise ValueError("Unknown corpus review state")
            if any(k in body and body[k] != row.get(k) for k in ("transcript", "style", "language")):
                row["quality_status"] = "OWNER_REVIEW_REQUIRED"
            row["language"] = language_tag(body.get("language", row.get("language", "und")))
            row["version"] = row.get("version", 1) + 1
            prior_text = row["transcript"]
            row["transcript"] = text(body.get("transcript", row["transcript"]), 8000)
            if "transcript" in body and row["transcript"] != prior_text:
                row["transcript_origin"] = dict(kind="manual", created=time.time())
                if row.get("asr"):
                    row["alignment_status"] = "MANUAL_TEXT_CHANGED_ALIGNMENT_REVIEW_REQUIRED"
            row["style"] = text(body.get("style", row["style"]), 150)
            if requested_status is None and row["quality_status"] == "OWNER_APPROVED" and row.get("review"):
                row["review"] = {**row["review"], "version": row["version"]}
            if requested_status is not None:
                if requested_status == "OWNER_APPROVED" and not row["transcript"]:
                    raise ValueError("Confirm the manual transcript before approving a corpus clip")
                if sha256(self.settings.assets / row["path"]) != row["audio_sha256"]:
                    raise ValueError("Corpus clip checksum changed")
                row["quality_status"] = requested_status
                row["review"] = dict(
                    source="explicit_owner_corpus_review",
                    created=time.time(),
                    audio_sha256=row["audio_sha256"],
                    transcript_sha256=hashlib.sha256(row["transcript"].encode()).hexdigest(),
                    version=row["version"],
                )
            path = self.folder(key) / "corpus" / identity(cid) / f"metadata.v{row['version']:06d}.json"
            if path.exists():
                raise ValueError("Clip metadata version already exists")
            write_json(path, row)
            self.save(profile)
            return row

    def statistics(self, profile):
        audio = profile.get("audio", [])
        from .corpus_manager import approved_duration, reviewed

        clips = [c for c in profile.get("clips", []) if not c.get("superseded_by")]
        refs = profile.get("references", [])
        transcribed = sum(bool(c.get("transcript", "").strip()) for c in clips)
        approved = sum(reviewed(c) for c in clips)

        def qc_ok(q):
            return not q.get("findings") and q.get("silence_fraction", 0) <= 0.5

        usable = sum(qc_ok(r["quality"]) for r in refs)
        enrolled = 0
        for ref in refs:
            path = self.folder(profile["id"]) / "references" / ref["id"] / "enrollment.json"
            if path.is_file() and path.stat().st_size <= 256 * 1024:
                from .custom_voice_backend import validate_codes

                try:
                    value = json.loads(path.read_text(encoding="utf-8"))
                    validate_codes(value)
                    valid = value.get("sha256") == digest({k: v for k, v in value.items() if k != "sha256"})
                    enrolled += bool(valid and value["subject"]["reference_sha256"] == ref["audio_sha256"])
                except (ValueError, KeyError, TypeError, OSError):
                    pass
        readiness = (
            "EMPTY"
            if not clips
            else "NEEDS_TRANSCRIPTS"
            if transcribed != len(clips)
            else "NEEDS_CLIP_REVIEW"
            if approved != len(clips)
            else "CORPUS_REVIEWED_TRAINING_PENDING"
        )
        return dict(
            audio_seconds=sum(a["quality"]["duration_seconds"] for a in audio),
            qc_audio_seconds=sum(a["quality"]["duration_seconds"] for a in audio if qc_ok(a["quality"])),
            clips=len(clips),
            historical_clips=len(profile.get("clips", [])) - len(clips),
            approved_clip_seconds=sum(c["duration"] for c in clips if reviewed(c)),
            approved_unique_seconds=approved_duration(clips),
            transcribed_clips=transcribed,
            approved_clips=approved,
            references=len(refs),
            usable_references=usable,
            enrolled_references=enrolled,
            approved_references=len({a["reference_version"] for a in profile.get("approvals", [])}),
            languages=sorted({c.get("language", "und") for c in clips}),
            dataset_readiness=readiness,
            training_ready=False,
        )

    def set_default(self, key, ref, revision):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile, _, _ = self.reference(key, ref)
            if profile["revision"] != revision:
                raise ValueError("Voice changed; reload before choosing default reference")
            voice = self.registry.voice(key + "-" + ref)
            validate_custom_use(self.service, voice)
            profile["active_reference"] = ref
            return self.save(profile)

    def dataset_path(self, key, version):
        if version not in self.get(key).get("datasets", []):
            raise KeyError("Dataset version missing")
        path = self.folder(key) / "datasets" / identity(version)[:24] / "manifest.json"
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        content = copy.deepcopy(snapshot)
        content.pop("dataset_version", None)
        for clip in content["clips"]:
            clip["dataset_version"] = None
        if (
            snapshot.get("dataset_version") != version
            or snapshot.get("voice_id") != key
            or digest(content) != version
        ):
            raise ValueError("Dataset manifest checksum/identity changed")
        for clip in snapshot["clips"]:
            audio = (self.settings.assets / clip["path"]).resolve()
            if not audio.is_relative_to(self.folder(key)) or sha256(audio) != clip["audio_sha256"]:
                raise ValueError("Dataset clip checksum/identity changed")
        return path

    def freeze(self, key, reviewed_only=False, clip_ids=None):
        with exclusive_lock(self.settings.assets / "locks/voices" / (identity(key) + ".lock")):
            profile = self.get(key)
            self.require_rights(profile)
            from .corpus_manager import reviewed

            clips = [
                c
                for c in profile["clips"]
                if not c.get("superseded_by") and (not reviewed_only or reviewed(c))
            ]
            if clip_ids is not None:
                if (
                    not isinstance(clip_ids, list)
                    or not 1 <= len(clip_ids) <= 1000
                    or any(not isinstance(v, str) for v in clip_ids)
                    or len(set(clip_ids)) != len(clip_ids)
                ):
                    raise ValueError("Select 1..1000 distinct clip IDs for a snapshot")
                clips = [c for c in clips if c["id"] in clip_ids]
                if {c["id"] for c in clips} != set(clip_ids):
                    raise ValueError("Selected clips must be active and meet this snapshot review policy")
            if not clips or any(not c["transcript"] for c in clips):
                raise ValueError("Every corpus clip needs a manual transcript")
            for row in clips:
                if (
                    row["voice_id"] != key
                    or sha256(self.settings.assets / row["path"]) != row["audio_sha256"]
                ):
                    raise ValueError("Mixed speaker or corrupt corpus refused")
            snapshot = dict(
                version=1,
                voice_id=key,
                base_model_revision=profile["model_revision"],
                clips=copy.deepcopy(clips),
                rights=profile["rights"],
                purpose="corpus_inventory",
                training_authorized=False,
            )
            if reviewed_only:
                snapshot.update(
                    version=2, engine_independent=True, purpose="reviewed_corpus", reviewed_only=True
                )
                snapshot.pop("base_model_revision", None)
            version = digest(snapshot)
            for row in snapshot["clips"]:
                row["dataset_version"] = version
            snapshot["dataset_version"] = version
            folder = self.folder(key) / "datasets" / version[:24]
            path = folder / "manifest.json"
            if path.exists():
                if json.loads(path.read_text(encoding="utf-8")) != snapshot:
                    raise ValueError("Dataset version conflict")
            else:
                write_json(path, snapshot)
            if version not in profile["datasets"]:
                profile["datasets"].append(version)
                self.save(profile)
            return snapshot


def validate_custom_use(service, voice, preview=False):
    if not voice.reference.startswith("custom-reference:"):
        return
    corpus = VoiceCorpus(service)
    profile = corpus.get(voice.speaker_identity)
    corpus.require_rights(profile, cloning=True)
    ref = voice.id.rsplit("-", 1)[-1]
    _, row, _ = corpus.reference(profile["id"], ref)
    if voice.version != row["audio_sha256"]:
        raise ValueError("Custom voice/reference identity mismatch")
    from .custom_voice_backend import load_voice_reference

    load_voice_reference(service.settings, voice)
    if not preview and not any(v["reference_version"] == ref for v in profile["approvals"]):
        raise ValueError("Custom reference is not Owner listening-approved; generate a preview first")


def profile_for(registry, key):
    with registry.connect() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='voice_assets'").fetchone():
            return {}
        row = db.execute("SELECT payload FROM voice_assets WHERE id=?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}
