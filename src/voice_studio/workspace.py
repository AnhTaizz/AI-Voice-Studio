"""Durable segment orchestration over the existing generation service."""

import hashlib
import json
import os
import re
import sqlite3
import time
import unicodedata
import uuid
import wave
from dataclasses import asdict
from pathlib import Path

from .artifacts import atomic_copy, atomic_text, write_json
from .assembly import DIRECTED, LEGACY, boundary_plan, policy_config
from .audio import inspect_wav
from .contracts import SynthesisRequest
from .library import default_parameters
from .model_manager import read_lock
from .resources import exclusive_lock, preflight, sha256
from .segment_qc import technical_qc


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def segment_text(text, limit=280):
    if not isinstance(limit, int) or not 40 <= limit <= 600:
        raise ValueError("Segment length must be 40..600")
    if not text.strip():
        raise ValueError("Script is empty")
    # Exact slices preserve every character, including whitespace. Decimal and abbreviation dots
    # stay inside a word; a last-resort word boundary handles very long sentences.
    parts = []
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            chunk = text[start:end]
            boundaries = [
                m.end()
                for m in re.finditer(r'\n\s*\n|[!?…][”"\)]*\s+|(?<!\b[A-Z])\.[”"\)]*\s+', chunk)
                if not re.search(
                    r'\b(?:TS|ThS|PGS|GS|TP|Q|Dr|Mr|Mrs)\.[”"\)]*\s*$', chunk[: m.end()], re.IGNORECASE
                )
            ]
            meaningful = [p for p in boundaries if p >= limit // 3]
            if meaningful:
                end = start + meaningful[-1]
            else:
                spaces = list(re.finditer(r"\s+", chunk))
                if not spaces:
                    raise ValueError("A single word exceeds engine input limit")
                end = start + spaces[-1].end()
        parts.append(text[start:end])
        start = end
    if parts and not parts[-1].strip():
        parts[-2:] = ["".join(parts[-2:])]
    return parts


class Workspace:
    def __init__(self, service):
        self.service = service
        self.settings = service.settings
        self.path = self.settings.assets / "state/production.sqlite3"
        with exclusive_lock(self.settings.assets / "locks/workspace-migration.lock"):
            if self.path.exists():
                with self.connect() as db:
                    version = db.execute("PRAGMA user_version").fetchone()[0]
                if version not in (0, 1, 2):
                    raise ValueError("Unknown workspace schema")
                if version < 2:
                    with (
                        self.connect() as src,
                        sqlite3.connect(str(self.path) + f".v{version}.backup") as dst,
                    ):
                        src.backup(dst)
            with self.connect() as db:
                db.executescript("""PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,payload TEXT NOT NULL,updated TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS dictionary(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS studio_drafts(id TEXT PRIMARY KEY,payload TEXT NOT NULL,revision INTEGER NOT NULL,updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS studio_tasks(id TEXT PRIMARY KEY,request_key TEXT UNIQUE NOT NULL,project_id TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL);
                PRAGMA user_version=2;""")
        for project in self.projects():
            if project["status"] == "running":
                try:
                    self.recover(project["id"])
                except RuntimeError:
                    pass

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def lock(self, key):
        if not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("Invalid production ID")
        return exclusive_lock(self.settings.assets / "locks/productions" / f"{key}.lock")

    def get(self, key):
        if not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("Invalid production ID")
        with self.connect() as db:
            row = db.execute("SELECT payload FROM projects WHERE id=?", (key,)).fetchone()
        if not row:
            raise KeyError("Production not found")
        return json.loads(row[0])

    def save(self, p):
        p["updated_at"] = time.time()
        with self.connect() as db:
            db.execute(
                "INSERT INTO projects(id,payload) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,updated=CURRENT_TIMESTAMP",
                (p["id"], json.dumps(p, ensure_ascii=False)),
            )

    def projects(self):
        with self.connect() as db:
            return [
                json.loads(r[0]) for r in db.execute("SELECT payload FROM projects ORDER BY updated DESC")
            ]

    def entries(self, table="dictionary"):
        if table not in ("dictionary", "profiles"):
            raise ValueError("Invalid table")
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute(f"SELECT payload FROM {table} ORDER BY id")]

    def dictionary(self, source, target, scope="global", scope_id="", enabled=True, key=None, delete=False):
        if scope not in ("global", "channel", "project"):
            raise ValueError("Invalid scope")
        if scope != "global" and not scope_id:
            raise ValueError("Scope ID required")
        if not source.strip():
            raise ValueError("Source required")
        key = key or uuid.uuid4().hex
        payload = dict(
            id=key,
            source=unicodedata.normalize("NFC", source),
            target=unicodedata.normalize("NFC", target),
            scope=scope,
            scope_id=scope_id,
            enabled=bool(enabled),
        )
        with self.connect() as db:
            if delete:
                db.execute("DELETE FROM dictionary WHERE id=?", (key,))
            else:
                db.execute(
                    "INSERT INTO dictionary VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                    (key, json.dumps(payload, ensure_ascii=False)),
                )
        return payload

    def spoken(self, text, channel="", project="", voice_id=""):
        applicable = {}
        rank = {"global": 0, "channel": 1, "project": 2}
        from .pronunciation import extended_rules

        entries = self.entries() + extended_rules(self, voice_id)
        for e in sorted(entries, key=lambda e: rank[e["scope"]]):
            if e["enabled"] and (
                e["scope"] == "global"
                or e["scope_id"] == ({"channel": channel, "project": project}.get(e["scope"]))
            ):
                applicable[e["source"]] = e["target"]
        text = unicodedata.normalize("NFC", text)
        if applicable:
            pattern = (
                r"(?<!\w)(?:"
                + "|".join(re.escape(s) for s in sorted(applicable, key=len, reverse=True))
                + r")(?!\w)"
            )
            text = re.sub(pattern, lambda m: applicable[m[0]], text)
        return text, fingerprint(applicable)

    def profile(self, name, voice_id, parameters=None, pause=0.2, key=None):
        snapshot = self.snapshot(voice_id, parameters)
        if not 0 <= pause <= 5:
            raise ValueError("Pause must be 0..5 seconds")
        data = dict(
            id=key or uuid.uuid4().hex,
            name=name,
            configuration=snapshot,
            pause=pause,
            preferred_voice_approval="PENDING_OWNER_REVIEW",
        )
        with self.connect() as db:
            db.execute(
                "INSERT INTO profiles VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                (data["id"], json.dumps(data, ensure_ascii=False)),
            )
        return data

    def snapshot(self, voice_id, parameters=None):
        voice = self.service.registry.voice(voice_id)
        if voice.reference.startswith("custom-reference:"):
            from .custom_voices import validate_custom_use

            validate_custom_use(self.service, voice)
        model = self.service.registry.model(voice.model_id)
        params = default_parameters(model) if parameters is None else parameters
        request = SynthesisRequest("Validate", voice_id, language=voice.language, parameters=params)
        request.validate(model, voice)
        try:
            options = read_lock(model.id).get("engine_options", {})
        except FileNotFoundError:
            options = {}
        return dict(
            voice=asdict(voice),
            model=asdict(model),
            parameters=request.resolved_parameters(model.engine),
            engine_options=options,
            provider="local",
            processing_version=1,
        )

    def create(
        self,
        name,
        text,
        voice_id,
        channel="",
        limit=280,
        parameters=None,
        profile_id=None,
        production_id=None,
        segmentation_policy="legacy-280-v1",
        protected_terms=(),
        pause=None,
    ):
        preflight(self.settings, 1024**2)
        if not name.strip() or len(text) > 1000000:
            raise ValueError("Name required; script limit 1M characters")
        config = self.snapshot(voice_id, parameters)
        requested_pause = pause
        pause = 0.2
        if profile_id:
            profile = next(p for p in self.entries("profiles") if p["id"] == profile_id)
            config = profile["configuration"]
            pause = profile["pause"]
        if requested_pause is not None:
            if type(requested_pause) not in (int, float) or not 0 <= requested_pause <= 5:
                raise ValueError("Pause must be 0..5 seconds")
            pause = float(requested_pause)
        key = production_id or uuid.uuid4().hex
        if not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("Invalid production ID")
        try:
            existing = self.get(key)
        except KeyError:
            existing = None
        if existing:
            if existing["original_script"] != text or fingerprint(existing["configuration"]) != fingerprint(
                config
            ):
                raise ValueError("Production ID belongs to another immutable request")
            return existing
        segments = []
        limit = min(limit, config["model"]["capabilities"]["max_input_chars"])
        if segmentation_policy == "legacy-280-v1":
            chunks = segment_text(text, limit)
        elif segmentation_policy == "sentence-names-v1":
            from .segmentation import semantic_segments

            chunks = semantic_segments(text, min(limit, 140), protected_terms)
        elif segmentation_policy == "narration-phrases-v2":
            from .segmentation import narration_segments

            chunks = narration_segments(text, min(limit, 140), protected_terms)
        elif segmentation_policy == "context-turns-v1":
            from .voice_direction import contextual_segments

            chunks = contextual_segments(text, min(limit, 140), protected_terms)
        else:
            raise ValueError("Unsupported segmentation policy")
        for index, original in enumerate(chunks):
            from .pronunciation import pronunciation_receipt

            spoken, revision = self.spoken(original, channel, key, config["voice"]["id"])
            if len(spoken) > config["model"]["capabilities"]["max_input_chars"]:
                raise ValueError("Dictionary expansion exceeds engine limit; shorten segment")
            segments.append(
                dict(
                    id=uuid.uuid4().hex,
                    position=index,
                    original=original,
                    spoken=spoken,
                    dictionary_fingerprint=revision,
                    status="pending",
                    review="UNREVIEWED",
                    job_id=None,
                    versions=[],
                    current=None,
                    error=None,
                    pronunciation_provenance=pronunciation_receipt(
                        self, original, channel, key, config["voice"]["id"]
                    ),
                )
            )
        p = dict(
            id=key,
            name=name,
            channel=channel,
            language=config["voice"]["language"],
            original_script=text,
            configuration=config,
            segments=segments,
            created_at=time.time(),
            updated_at=time.time(),
            exports=[],
            pause=pause,
            status="pending",
            cancel_requested=False,
            archived=False,
            segmentation_policy=segmentation_policy,
        )
        self.save(p)
        return p

    def edit(self, key, segment_id, text, expected_original=None):
        with self.lock(key):
            p = self.get(key)
            s = next(s for s in p["segments"] if s["id"] == segment_id)
            if expected_original is not None and s["original"] != expected_original:
                raise ValueError(
                    "Đoạn đã được sửa ở tab khác. Nội dung đang soạn vẫn được giữ để bạn kiểm tra."
                )
            spoken, revision = self.spoken(text, p["channel"], key, p["configuration"]["voice"]["id"])
            if (
                not spoken.strip()
                or len(spoken) > p["configuration"]["model"]["capabilities"]["max_input_chars"]
            ):
                raise ValueError("Invalid segment length")
            if s["original"] == text and s["spoken"] == spoken:
                return p
            s.update(
                original=text,
                spoken=spoken,
                dictionary_fingerprint=revision,
                status="pending",
                review="UNREVIEWED",
                job_id=None,
                error=None,
            )
            s.pop("direction", None)
            from .pronunciation import pronunciation_receipt

            s["pronunciation_provenance"] = pronunciation_receipt(
                self, text, p["channel"], key, p["configuration"]["voice"]["id"]
            )
            # current/version artifacts are retained; stale audio is never exported as current text.
            p["status"] = "pending"
            self.save(p)
            return p

    def valid(self, s):
        if s["status"] != "succeeded" or not s.get("current"):
            return False
        try:
            if s.get("direction"):
                if s["direction"]["original_text_hash"] != hashlib.sha256(s["original"].encode()).hexdigest():
                    return False
                if s["current"].get("direction_fingerprint") != s["direction"]["realization_fingerprint"]:
                    return False
            result = self.service._existing_result(self.service.registry.job(s["current"]["job_id"]))
            return bool(result and sha256(Path(result["audio"])) == s["current"]["sha256"])
        except (OSError, ValueError, KeyError):
            return False

    def cancel(self, key):
        self.get(key)
        # Separate flag permits cancellation while the production lease is held.
        atomic_text(self.settings.assets / "state/cancel" / key, "requested")
        return "STOP_REQUESTED — current segment finishes before safe stop"

    def archive(self, key):
        with self.lock(key):
            p = self.get(key)
            p["archived"] = True
            self.save(p)
            return p

    def reshape(self, key, segment_id, split_at=None, merge=False):
        with self.lock(key):
            p = self.get(key)
            index = next(i for i, s in enumerate(p["segments"]) if s["id"] == segment_id)
            old = p["segments"][index]
            text = old["original"]
            if merge:
                if index + 1 >= len(p["segments"]):
                    raise ValueError("No following segment")
                text += p["segments"][index + 1]["original"]
                chunks = [text]
                count = 2
            else:
                at = int(split_at)
                if not 0 < at < len(text) or (text[at - 1].isalnum() and text[at].isalnum()):
                    raise ValueError("Split at a word boundary")
                chunks = [text[:at], text[at:]]
                count = 1
            replacements = []
            for offset, chunk in enumerate(chunks):
                spoken, revision = self.spoken(chunk, p["channel"], key, p["configuration"]["voice"]["id"])
                if (
                    not spoken.strip()
                    or len(spoken) > p["configuration"]["model"]["capabilities"]["max_input_chars"]
                ):
                    raise ValueError("Invalid merged/split length")
                replacements.append(
                    dict(
                        id=uuid.uuid4().hex,
                        position=index + offset,
                        original=chunk,
                        spoken=spoken,
                        dictionary_fingerprint=revision,
                        status="pending",
                        review="UNREVIEWED",
                        job_id=None,
                        versions=[],
                        current=None,
                        error=None,
                    )
                )
            p.setdefault("retired_segments", []).extend(p["segments"][index : index + count])
            p["segments"][index : index + count] = replacements
            for i, s in enumerate(p["segments"]):
                s["position"] = i
            p["status"] = "pending"
            self.save(p)
            return p

    def recover(self, key):
        with self.lock(key):
            p = self.get(key)
            for s in p["segments"]:
                if s["job_id"]:
                    try:
                        job = self.service.registry.job(s["job_id"])
                    except KeyError:
                        s["status"] = "interrupted"
                        continue
                    result = self.service._existing_result(job)
                    if result:
                        self.commit_segment(s, result, job)
                    elif s["status"] in ("running", "succeeded"):
                        s["status"] = "interrupted"
            p["status"] = "succeeded" if all(self.valid(s) for s in p["segments"]) else "interrupted"
            self.save(p)
            return p

    def commit_segment(self, s, result, job):
        if s.get("direction"):
            if (
                job["request"]["text"] != s["spoken"]
                or job["request"]["parameters"] != s["direction"]["effective"]["parameters"]
            ):
                raise ValueError("Audio request differs from effective direction")
        quality = technical_qc(Path(result["audio"]))
        version = dict(
            job_id=result["job_id"],
            sha256=sha256(Path(result["audio"])),
            artifact=f"outputs/{result['job_id']}/narration.wav",
            duration=result["quality"]["duration_seconds"],
            quality=quality,
            metrics=result["metrics"],
            attempts=job["attempts"],
            spoken=s["spoken"],
            parameters=job["request"]["parameters"],
            dictionary_fingerprint=s["dictionary_fingerprint"],
            **(
                {
                    "direction_fingerprint": s["direction"]["realization_fingerprint"],
                    "direction": s["direction"],
                }
                if s.get("direction")
                else {}
            ),
        )
        if not any(v["job_id"] == version["job_id"] for v in s["versions"]):
            s["versions"].append(version)
        s.update(current=version, status="succeeded", error=None)

    def run(self, key, selected=None, regenerate=False):
        with self.lock(key):
            p = self.get(key)
            flag = self.settings.assets / "state/cancel" / key
            flag.unlink(missing_ok=True)
            p["status"] = "running"
            self.save(p)
            try:
                for s in p["segments"]:
                    if flag.exists():
                        p["status"] = "cancelled"
                        break
                    if selected is not None and s["id"] not in selected:
                        continue
                    if self.valid(s) and not regenerate:
                        continue
                    config = p["configuration"]
                    voice = self.service.registry.voice(config["voice"]["id"])
                    model = self.service.registry.model(voice.model_id)
                    if (
                        fingerprint(asdict(model)) != fingerprint(config["model"])
                        or voice.version != config["voice"]["version"]
                    ):
                        raise ValueError("Pinned identity changed")
                    request = SynthesisRequest(
                        s["spoken"],
                        voice.id,
                        language=p["language"],
                        provider=config["provider"],
                        parameters=s["direction"]["effective"]["parameters"]
                        if s.get("direction")
                        else config["parameters"],
                        execution=config.get("execution"),
                    )
                    if (
                        s.get("direction")
                        and s["direction"]["original_text_hash"]
                        != hashlib.sha256(s["original"].encode()).hexdigest()
                    ):
                        raise ValueError("Stale direction source; create/apply a new plan")
                    request.validate(model, voice)
                    if regenerate or not s["job_id"]:
                        s["job_id"] = uuid.uuid4().hex
                        s["review"] = "UNREVIEWED"
                    if regenerate:
                        s["bypass_cache"] = True
                    s["status"] = "running"
                    self.save(p)
                    try:
                        try:
                            job = self.service.registry.job(s["job_id"])
                        except KeyError:
                            job = None
                        if job is None:
                            result = self.service.generate(
                                request, use_cache=not s.get("bypass_cache", False), job_id=s["job_id"]
                            )
                        elif job["status"] == "pending":
                            result = self.service.generate(
                                request, use_cache=not s.get("bypass_cache", False), job_id=s["job_id"]
                            )
                        else:
                            result = self.service.retry(
                                s["job_id"], use_cache=not s.get("bypass_cache", False)
                            )
                        self.commit_segment(s, result, self.service.registry.job(s["job_id"]))
                    except Exception as exc:
                        s.update(status="failed", error=str(exc))
                        self.save(p)
                        raise
                    self.save(p)
                    yield self.get(key)
                else:
                    p["status"] = "succeeded" if all(self.valid(s) for s in p["segments"]) else "pending"
            except BaseException:
                p["status"] = "interrupted"
                self.save(p)
                raise
            finally:
                if flag.exists():
                    p["status"] = "cancelled"
                self.save(p)
            yield p

    def select_audio_version(
        self, key, segment_id, job_id, expected_audio_sha256, *, allow_new=False, source_hashes=None
    ):
        """Explicit audio-only replacement/rollback. Preserve all text, other segments and old exports."""
        with self.lock(key):
            p = self.get(key)
            segment = next(s for s in p["segments"] if s["id"] == segment_id)
            if not segment.get("current") or segment["current"]["sha256"] != expected_audio_sha256:
                raise ValueError("Current audio changed; reload before selecting a version")
            if not allow_new and job_id not in {v["job_id"] for v in segment["versions"]}:
                raise ValueError("Choose an existing version of this exact segment")
            if source_hashes and any(
                hashlib.sha256(segment[field].encode()).hexdigest() != checksum
                for field, checksum in source_hashes.items()
            ):
                raise ValueError("Source text changed after candidate preparation")
            job = self.service.registry.job(job_id)
            request, identity = job["request"], job["identity"]
            voice, model = p["configuration"]["voice"], p["configuration"]["model"]
            if (
                request["text"] != segment["spoken"]
                or request["voice_id"] != voice["id"]
                or request.get("provider", "local") != "local"
                or p["configuration"].get("execution")
                or identity.get("revision") != model["revision"]
                or identity.get("model") != model["id"]
                or identity.get("reference_version") != voice["version"]
            ):
                raise ValueError("Audio text/model/voice/reference differs from this segment snapshot")
            result = self.service._existing_result(job)
            if not result:
                raise ValueError("Selected audio must be valid and complete")
            previous = segment["current"]["job_id"]
            self.commit_segment(segment, result, job)
            segment.update(job_id=job_id, review="NEEDS_REVIEW", selected_parameters=request["parameters"])
            p["assembly_stale"] = True
            p["status"] = "succeeded" if all(self.valid(s) for s in p["segments"]) else "pending"
            p.setdefault("audio_selections", []).append(
                dict(
                    segment_id=segment_id,
                    previous_job_id=previous,
                    job_id=job_id,
                    audio_sha256=segment["current"]["sha256"],
                    created=time.time(),
                    source="explicit_owner_audio_selection",
                )
            )
            self.save(p)
            return p

    def review(self, key, segment_id, status):
        if status not in ("APPROVED", "REJECTED", "NEEDS_REVIEW", "UNREVIEWED"):
            raise ValueError("Invalid review")
        with self.lock(key):
            p = self.get(key)
            s = next(s for s in p["segments"] if s["id"] == segment_id)
            if not self.valid(s):
                raise ValueError("Generate valid current audio before review")
            s["review"] = status
            self.save(p)
            return p

    def export(self, key, pause=None, assembly_policy=LEGACY, subtitle_source="original"):
        policy = policy_config(assembly_policy)
        if subtitle_source not in ("original", "spoken"):
            raise ValueError("Subtitle source must be original or spoken")
        with self.lock(key):
            p = self.get(key)
            if not all(self.valid(s) for s in p["segments"]):
                raise ValueError("All required segments must be valid; export refused")
            pause = p["pause"] if pause is None else float(pause)
            if not 0 <= pause <= 5:
                raise ValueError("Pause 0..5 seconds required")
            expected = sum(
                Path(self.service._output(s["current"]["job_id"]) / "narration.wav").stat().st_size
                for s in p["segments"]
            )
            paths = [self.service._output(s["current"]["job_id"]) / "narration.wav" for s in p["segments"]]
            boundaries = [
                boundary_plan(
                    paths[i - 1],
                    paths[i],
                    p["segments"][i - 1]["original"],
                    pause,
                    assembly_policy,
                    p["segments"][i - 1].get("direction", {}).get("effective", {}).get("pause_target_seconds")
                    if assembly_policy == DIRECTED
                    else None,
                )
                for i in range(1, len(paths))
            ]
            preflight(self.settings, expected * 3 + sum(b["added_frames"] * 2 for b in boundaries) + 1024**2)
            root = self.settings.assets / "productions" / key / "exports"
            version = uuid.uuid4().hex
            temporary = root / (version + ".part")
            target = root / version
            temporary.mkdir(parents=True)
            timestamps = []
            frame = 0
            rate = None
            started = time.perf_counter()
            srt = []
            with wave.open(str(temporary / "narration.wav"), "wb") as output:
                for i, s in enumerate(p["segments"]):
                    path = self.service._output(s["current"]["job_id"]) / "narration.wav"
                    quality = inspect_wav(path)
                    if rate is None:
                        rate = quality["sample_rate"]
                        output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                    if quality["sample_rate"] != rate:
                        raise ValueError("Mixed sample rates require explicit processing; not supported")
                    if i:
                        gap = boundaries[i - 1]["added_frames"]
                        output.writeframes(b"\0\0" * gap)
                        frame += gap
                    start = frame / rate
                    with wave.open(str(path), "rb") as source:
                        frames = source.getnframes()
                        output.writeframes(source.readframes(frames))
                        frame += frames
                    item = dict(
                        id=s["id"],
                        position=i,
                        start=start,
                        end=frame / rate,
                        start_frame=round(start * rate),
                        end_frame=frame,
                        original=s["original"],
                        spoken=s["spoken"],
                        artifact=f"segments/{i:05d}.wav",
                        sha256=s["current"]["sha256"],
                        job_id=s["current"]["job_id"],
                        dictionary_fingerprint=s["dictionary_fingerprint"],
                        pronunciation_provenance=s.get("pronunciation_provenance", []),
                        parameters=s["current"].get(
                            "parameters", s["current"]["metrics"].get("applied_parameters", {})
                        ),
                        review=s["review"],
                        **({"direction": s["current"]["direction"]} if s["current"].get("direction") else {}),
                    )
                    timestamps.append(item)
                    atomic_copy(path, temporary / item["artifact"])
                    srt.append(
                        f"{i + 1}\n{srt_time(start)} --> {srt_time(frame / rate)}\n{s[subtitle_source].strip()}\n"
                    )
            with (temporary / "narration.wav").open("r+b") as stream:
                os.fsync(stream.fileno())
            quality = technical_qc(temporary / "narration.wav")
            atomic_text(temporary / "script.original.txt", p["original_script"])
            atomic_text(temporary / "script.edited.txt", "".join(s["original"] for s in p["segments"]))
            atomic_text(temporary / "script.spoken.txt", "".join(s["spoken"] for s in p["segments"]))
            atomic_text(temporary / "subtitles.srt", "\n".join(srt))
            write_json(
                temporary / "timestamps.json",
                dict(level="segment", alignment_performed=False, segments=timestamps),
            )
            write_json(temporary / "quality_report.json", quality)
            manifest = dict(
                production_id=key,
                export_version=version,
                configuration=p["configuration"],
                segments=timestamps,
                audio_sha256=sha256(temporary / "narration.wav"),
                quality=quality,
                review_status="APPROVED"
                if all(s["review"] == "APPROVED" for s in p["segments"])
                else "UNREVIEWED",
                commercial_rights_status="NOT_CLEARED_OWNER_RIGHTS_REVIEW_REQUIRED",
                pause=pause,
                assembly_policy=policy,
                assembly_boundaries=boundaries,
                subtitle_source=subtitle_source,
                assembly_fingerprint=fingerprint(
                    dict(
                        policy=policy,
                        pause=pause,
                        subtitle_source=subtitle_source,
                        **(
                            {"direction_plan": p["direction_plan"], "boundaries": boundaries}
                            if assembly_policy == DIRECTED
                            else {}
                        ),
                        segments=[
                            dict(
                                id=s["id"],
                                sha256=s["current"]["sha256"],
                                original=s["original"],
                                spoken=s["spoken"],
                            )
                            for s in p["segments"]
                        ],
                    )
                ),
                processing="native mono PCM16; no normalization/resampling",
                mp3="NOT_EXPORTED_ENCODER_NOT_CONFIGURED",
                assembly_seconds=time.perf_counter() - started,
            )
            write_json(temporary / "manifest.json", manifest)
            temporary.rename(target)
            p["exports"].append(
                dict(
                    version=version,
                    artifact=f"productions/{key}/exports/{version}",
                    duration=quality["duration_seconds"],
                    sha256=manifest["audio_sha256"],
                    assembly_policy=assembly_policy,
                    subtitle_source=subtitle_source,
                )
            )
            self.save(p)
            return dict(directory=str(target), audio=str(target / "narration.wav"), manifest=manifest)


def srt_time(seconds):
    ms = round(seconds * 1000)
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"
