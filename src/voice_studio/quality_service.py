"""Durable controlled studies on cloned projects. Never grade voices or rewrite Owner data."""

import copy
import json
import re
import time
import uuid
from pathlib import Path

from .acoustics import acoustic_profile
from .artifacts import write_json
from .assembly import ADAPTIVE, DIRECTED, LEGACY
from .quality_settings import EXPERIMENT_VERSION
from .quality_store import QualityStore
from .resources import exclusive_lock, preflight, sha256
from .text_intelligence import STARTER_NAMES, bounded_text, text_hash
from .workspace import fingerprint


def substitute(text, mapping):
    if not mapping:
        return text
    pattern = (
        r"(?<!\w)(?:"
        + "|".join(re.escape(key) for key in sorted(mapping, key=len, reverse=True))
        + r")(?!\w)"
    )
    return re.sub(pattern, lambda m: mapping[m[0]], text)


def generation_template(configuration):
    result = copy.deepcopy(configuration)
    result["voice"].pop("favorite", None)
    result.pop("parameters", None)  # Sampling variants declare their own versioned parameters.
    return fingerprint(result)


class QualityStudio:
    def __init__(self, workspace, store=None):
        self.w = workspace
        self.store = store or QualityStore(workspace)

    def corpus(self):
        return (
            (Path(__file__).parents[2] / "examples/quality-sprint-01.vi.txt")
            .read_text(encoding="utf-8")
            .strip()
        )

    def storytelling_corpus(self):
        return json.loads(
            (Path(__file__).parents[2] / "examples/storytelling-prosody.vi.json").read_text(encoding="utf-8")
        )

    def baseline(self):
        root = self.w.settings.assets / "evidence/quality-sprint-01"
        try:
            before = json.loads((root / "before.json").read_text(encoding="utf-8"))
            manifest = json.loads((root / "baseline/export/manifest.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        return dict(
            **before["baseline"],
            duration=manifest["quality"]["duration_seconds"],
            audio_url="/api/v1/quality/baseline/audio",
            review_status="PENDING_OWNER_REVIEW",
        )

    def prepare(self, body, request_key, kind="benchmark", project_id=None):
        if not isinstance(request_key, str) or not 1 <= len(request_key) <= 100:
            raise ValueError("Request key không hợp lệ")
        if kind not in ("benchmark", "assembly_ab", "sampling", "storytelling", "custom_reference"):
            raise ValueError("Study kind không hợp lệ")
        run_id = text_hash("quality-run:" + request_key)[:32]
        identity = fingerprint(dict(body=body, kind=kind, project_id=project_id))
        if kind == "assembly_ab":
            p = self.w.get(project_id)
            if not all(self.w.valid(s) for s in p["segments"]):
                raise ValueError("Cần audio hợp lệ ở tất cả các đoạn trước khi nghe A/B")
            voice_id = p["configuration"]["voice"]["id"]
            text = "".join(s["original"] for s in p["segments"])
            pause = p["pause"]
            # A persisted workspace pause may differ from the last export (legacy API behavior).
            # Recover the actual export setting only when its segment identities still match.
            if p["exports"]:
                latest = self.w.settings.assets / p["exports"][-1]["artifact"] / "manifest.json"
                previous = json.loads(latest.read_text(encoding="utf-8"))
                fields = ("id", "original", "spoken")
                same = len(previous["segments"]) == len(p["segments"]) and all(
                    all(a[field] == b[field] for field in fields) and a["sha256"] == b["current"]["sha256"]
                    for a, b in zip(previous["segments"], p["segments"])
                )
                if same:
                    pause = previous["pause"]
            variants = [
                dict(label="A", description="Legacy fixed pause", assembly_policy=LEGACY, reuse_source=True),
                dict(
                    label="B",
                    description="Adaptive measured pause",
                    assembly_policy=ADAPTIVE,
                    reuse_source=True,
                ),
            ]
        else:
            text = bounded_text(body.get("text") or self.corpus(), 280 if kind == "sampling" else 2500)
            voice_id = body.get("voice_id", "turbo-ngoc-huyen")
            config = self.w.snapshot(voice_id, body.get("parameters"))
            pause = body.get("pause", 0.35)
            if type(pause) not in (int, float) or not 0 <= pause <= 5:
                raise ValueError("Khoảng nghỉ cần từ 0–5 giây")
            variants = [
                dict(
                    label="A",
                    description="Baseline configuration",
                    segmentation="legacy-280-v1",
                    limit=280,
                    assembly_policy=LEGACY,
                    dictionary=False,
                ),
                dict(
                    label="B",
                    description="Adaptive pause; identical raw audio to A",
                    reuse_label="A",
                    assembly_policy=ADAPTIVE,
                ),
                dict(
                    label="C",
                    description="Unverified pronunciation hypotheses only",
                    segmentation="legacy-280-v1",
                    limit=280,
                    assembly_policy=LEGACY,
                    dictionary=True,
                ),
                dict(
                    label="D",
                    description="Sentence/name-aware segmentation only",
                    segmentation="sentence-names-v1",
                    limit=120,
                    assembly_policy=LEGACY,
                    dictionary=False,
                ),
                dict(
                    label="E",
                    description="Combined candidate; not an approved winner",
                    segmentation="sentence-names-v1",
                    limit=120,
                    assembly_policy=ADAPTIVE,
                    dictionary=True,
                ),
            ]
            if kind == "sampling":
                if config["model"]["engine"] != "vieneu-turbo":
                    raise ValueError("Sampling study chỉ dành cho Turbo đã cài")
                variants = []
                for label, setting in [
                    ("default", {}),
                    ("temperature-0.70", {"temperature": 0.70}),
                    ("repetition-1.10", {"repetition_penalty": 1.10}),
                    ("default-repeat", {}),
                ]:
                    variants.append(
                        dict(
                            label=label,
                            description="One-factor trial; no listening ranking",
                            segmentation="legacy-280-v1",
                            limit=280,
                            assembly_policy=LEGACY,
                            dictionary=False,
                            parameters={"experiment": {"version": EXPERIMENT_VERSION, **setting}},
                        )
                    )
            if kind == "storytelling":
                variants = [
                    dict(
                        label="A",
                        description="Ngọc Huyền baseline configuration",
                        segmentation="legacy-280-v1",
                        limit=280,
                        assembly_policy=LEGACY,
                    ),
                    dict(
                        label="B",
                        description="Adaptive pause; identical A raw PCM",
                        reuse_label="A",
                        assembly_policy=ADAPTIVE,
                    ),
                    dict(
                        label="C",
                        description="Context/turn segmentation only",
                        segmentation="context-turns-v1",
                        limit=120,
                        assembly_policy=LEGACY,
                    ),
                    dict(
                        label="D",
                        description="Supported direction controls; no verified emotion",
                        segmentation="legacy-280-v1",
                        limit=280,
                        assembly_policy=DIRECTED,
                        direction=True,
                    ),
                    dict(
                        label="E",
                        description="Context segmentation + supported direction",
                        segmentation="context-turns-v1",
                        limit=120,
                        assembly_policy=DIRECTED,
                        direction=True,
                    ),
                ]
        if kind == "custom_reference":
            from .custom_voices import BASE_MODEL

            ids = body.get("voice_ids", [])
            if not isinstance(ids, list) or not 2 <= len(ids) <= 3 or len(set(ids)) != len(ids):
                raise ValueError("Choose a preset plus one or two reference versions")
            voices = [self.w.service.registry.voice(key) for key in ids]
            if voices[0].model_id != BASE_MODEL or any(
                not v.reference.startswith("custom-reference:") for v in voices[1:]
            ):
                raise ValueError("Custom study requires Turbo preset A and custom reference B/C")
            if len({v.speaker_identity for v in voices[1:]}) != 1:
                raise ValueError("B/C must be reference versions of the same speaker")
            variants = [
                dict(
                    label=label,
                    description=f"Pinned voice/reference {key}",
                    voice_id=key,
                    configuration=self.w.snapshot(key),
                    segmentation="legacy-280-v1",
                    limit=280,
                    assembly_policy=LEGACY,
                    dictionary=False,
                )
                for label, key in zip("ABC", ids)
            ]
        self.w.snapshot(voice_id, body.get("parameters"))
        # Freeze eligible baseline dictionary rules once. Existing legacy rows are never changed.
        from .pronunciation import extended_rules

        channel = body.get("channel", "")
        mapping = {}
        for entry in sorted(
            self.w.entries() + extended_rules(self.w, voice_id),
            key=lambda e: {"global": 0, "channel": 1, "project": 2}[e["scope"]],
        ):
            if entry["enabled"] and (
                entry["scope"] == "global" or entry["scope"] == "channel" and entry["scope_id"] == channel
            ):
                mapping[entry["source"]] = entry["target"]
        run = dict(
            id=run_id,
            identity=identity,
            kind=kind,
            status="pending",
            created=time.time(),
            voice_id=voice_id,
            text=text,
            text_sha256=text_hash(text),
            pause=pause,
            channel=channel,
            parameters=body.get("parameters"),
            configuration=copy.deepcopy(p["configuration"] if kind == "assembly_ab" else config),
            source_project_id=project_id,
            baseline_dictionary=mapping,
            experimental_dictionary={name: options[1] for name, options in STARTER_NAMES.items()},
            pronunciation_review="UNVERIFIED_EXPERIMENT_ONLY",
            variants=variants,
            owner_review=None,
            voice_quality_approval="PENDING_OWNER_REVIEW",
            deterministic=False,
        )
        if kind == "assembly_ab":
            run["source_snapshot"] = p
        for variant in variants:
            variant.update(status="pending", project_id=None, export=None)
        preflight(self.w.settings, 128 * 1024**2)
        with self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload FROM studio_quality_state WHERE key=?", ("run:" + run_id,)
            ).fetchone()
            if row:
                existing = json.loads(row[0])
                if existing["identity"] != identity:
                    raise ValueError("Request key đã dùng cho study khác")
                return existing
            db.execute(
                "INSERT INTO studio_quality_state VALUES(?,?)",
                ("run:" + run_id, json.dumps(run, ensure_ascii=False)),
            )
        return run

    def save(self, run):
        run["updated"] = time.time()
        preflight(self.w.settings, 1024**2)
        with self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload FROM studio_quality_state WHERE key=?", ("run:" + run["id"],)
            ).fetchone()
            review = json.loads(row[0]).get("owner_review") if row else None
            if review and review["created"] > (run.get("owner_review") or {}).get("created", 0):
                run["owner_review"] = review
            encoded = json.dumps(run, ensure_ascii=False)
            if len(encoded.encode()) > 4 * 1024**2:
                raise ValueError("Quality record exceeds bounded storage")
            db.execute(
                "INSERT INTO studio_quality_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload",
                ("run:" + run["id"], encoded),
            )
        write_json(self.w.settings.assets / "evidence/quality-sprint-01/runs" / run["id"] / "run.json", run)

    def clone(self, source_id, new_id, name, snapshot=None):
        try:
            return self.w.get(new_id)
        except KeyError:
            pass
        with self.w.lock(source_id):
            source = snapshot or self.w.get(source_id)
            if not all(self.w.valid(s) for s in source["segments"]):
                raise ValueError("Nguồn A/B đã thay đổi; tạo diff hoặc study mới")
            cloned = copy.deepcopy(source)
        cloned.update(
            id=new_id,
            name=name,
            exports=[],
            archived=False,
            source_project_id=source_id,
            created_at=time.time(),
            updated_at=time.time(),
        )
        self.w.save(cloned)
        return cloned

    def metrics(self, project, export, reused):
        result = acoustic_profile(Path(export["audio"]))
        metrics = []
        for segment in project["segments"]:
            one = segment["current"]["metrics"]
            if one.get("cache_hit"):
                one = one.get("source_generation_metrics", one)
            metrics.append(one)
        result.update(
            audio_seconds=result["quality"]["duration_seconds"],
            inference_seconds=0 if reused else sum(m.get("inference_seconds", 0) for m in metrics),
            load_seconds=0 if reused else sum(m.get("load_seconds", 0) for m in metrics),
            peak_worker_rss_bytes=max((m.get("peak_worker_rss_bytes") or 0 for m in metrics), default=0),
            raw_audio_reused=reused,
            source_generation_metrics=metrics if reused else None,
            source_segment_count=len(project["segments"]),
            internal_chunk_count=sum(
                len(t["chunks"]) for m in metrics for t in (m.get("internal_trace") or [])
            ),
            assembly_seconds=export["manifest"]["assembly_seconds"],
        )
        result["rtf"] = None if reused else result["inference_seconds"] / result["audio_seconds"]
        return result

    def execute(self, task, should_stop):
        run_id = task["payload"]["run_id"]
        with exclusive_lock(self.w.settings.assets / "locks/quality" / (run_id + ".lock")):
            return self._execute(task, should_stop)

    def _execute(self, task, should_stop):
        run = self.store.get("run", task["payload"]["run_id"])
        if run.get("execution"):
            raise ValueError(
                "Manual GPU cohort: run the prepared notebook and import results; no local fallback"
            )
        if "configuration" not in run:
            first = next((v["project_id"] for v in run["variants"] if v["project_id"]), None)
            run["configuration"] = (
                self.w.get(first)["configuration"]
                if first
                else self.w.snapshot(run["voice_id"], run["parameters"])
            )
        run["status"] = "running"
        run["error"] = None
        self.save(run)
        try:
            for variant in run["variants"]:
                if should_stop():
                    run["status"] = "cancelled"
                    self.save(run)
                    return dict(run_id=run["id"])
                if variant["status"] == "succeeded":
                    path = self.w.settings.assets / variant["export"]["artifact"] / "narration.wav"
                    if path.is_file() and sha256(path) == variant["export"]["sha256"]:
                        continue
                    raise ValueError("Artifact study đã thay đổi; không tự ghi đè hoặc tự sinh lại")
                reused = bool(variant.get("reuse_source") or variant.get("reuse_label"))
                if not variant["project_id"]:
                    variant["project_id"] = uuid.uuid4().hex
                    self.save(run)
                pid = variant["project_id"]
                if reused:
                    source = (
                        run["source_project_id"]
                        if variant.get("reuse_source")
                        else next(
                            v["project_id"] for v in run["variants"] if v["label"] == variant["reuse_label"]
                        )
                    )
                    project = self.clone(
                        source,
                        pid,
                        f"Quality {run['id'][:6]} · {variant['label']}",
                        run.get("source_snapshot") if variant.get("reuse_source") else None,
                    )
                else:
                    actual = self.w.snapshot(
                        variant.get("voice_id", run["voice_id"]), variant.get("parameters", run["parameters"])
                    )
                    if generation_template(actual) != generation_template(
                        variant.get("configuration", run["configuration"])
                    ):
                        raise ValueError(
                            "Pinned study model/voice/runtime configuration changed; start a new study"
                        )
                    project = self.w.create(
                        f"Quality {run['id'][:6]} · {variant['label']}",
                        run["text"],
                        variant.get("voice_id", run["voice_id"]),
                        run["channel"],
                        limit=variant["limit"],
                        parameters=variant.get("parameters", run["parameters"]),
                        production_id=pid,
                        segmentation_policy=variant["segmentation"],
                        protected_terms=tuple(STARTER_NAMES),
                        pause=run["pause"],
                    )
                    mapping = {
                        **run["baseline_dictionary"],
                        **(run["experimental_dictionary"] if variant.get("dictionary") else {}),
                    }
                    for segment in project["segments"]:
                        spoken = substitute(segment["original"], mapping)
                        if segment.get("current") and self.w.valid(segment) and segment["spoken"] != spoken:
                            raise ValueError("Experimental project was edited; keep it and start a new study")
                        if (
                            not spoken.strip()
                            or len(spoken)
                            > project["configuration"]["model"]["capabilities"]["max_input_chars"]
                        ):
                            raise ValueError("Pronunciation expansion exceeds safe engine limit")
                        segment.update(
                            spoken=spoken,
                            dictionary_fingerprint=fingerprint(mapping),
                            bypass_cache=True,
                            pronunciation_provenance=[
                                dict(
                                    kind="frozen-study-dictionary",
                                    version=run["id"],
                                    mapping=mapping,
                                    review_status=run["pronunciation_review"],
                                )
                            ],
                        )
                    self.w.save(project)
                    if variant.get("direction"):
                        from .voice_direction import normalize_punctuation

                        plan = self.director.create(self.director.binding(project_id=pid), "local")
                        project = self.director.apply_to_project(plan["id"], pid)
                        if any(
                            s["spoken"] != normalize_punctuation(substitute(s["original"], mapping))
                            for s in project["segments"]
                        ):
                            raise ValueError(
                                "Dictionary changed during storytelling study; start a new study"
                            )
                        variant["direction_plan_id"] = plan["id"]
                        variant["direction_revision"] = plan["revision"]
                    variant["status"] = "running"
                    self.save(run)
                    for progress in self.w.run(pid):
                        variant["completed_segments"] = sum(
                            s["status"] == "succeeded" for s in progress["segments"]
                        )
                        self.save(run)
                        if should_stop():
                            self.w.cancel(pid)
                    project = self.w.get(pid)
                    if should_stop():
                        run["status"] = "cancelled"
                        self.save(run)
                        return dict(run_id=run["id"])
                # Existing export from a crash window is reconciled instead of duplicated.
                candidates = [
                    e
                    for e in project["exports"]
                    if e.get("assembly_policy") == variant["assembly_policy"]
                    and e.get("subtitle_source") == "original"
                ]
                if candidates:
                    saved = candidates[-1]
                    directory = self.w.settings.assets / saved["artifact"]
                    if sha256(directory / "narration.wav") != saved["sha256"]:
                        raise ValueError("Existing study export is corrupt")
                    exported = dict(
                        audio=str(directory / "narration.wav"),
                        manifest=json.loads((directory / "manifest.json").read_text(encoding="utf-8")),
                    )
                else:
                    exported = self.w.export(pid, run["pause"], variant["assembly_policy"], "original")
                current = self.w.get(pid)
                variant.update(
                    status="succeeded",
                    export=current["exports"][-1],
                    metrics=self.metrics(current, exported, reused),
                    error=None,
                )
                self.save(run)
            run["status"] = "succeeded"
            self.save(run)
            return dict(run_id=run["id"])
        except Exception as exc:
            run.update(status="blocked" if isinstance(exc, MemoryError) else "failed", error=str(exc))
            for variant in run["variants"]:
                if variant["status"] == "running":
                    variant.update(status="failed", error=str(exc))
            self.save(run)
            raise

    def dto(self, run):
        result = copy.deepcopy(run)
        result.pop("identity", None)
        result.pop("source_snapshot", None)
        for variant in result["variants"]:
            if variant.get("repair_audio"):
                variant["audio_url"] = f"/api/v1/quality/runs/{run['id']}/repair-audio/{variant['label']}"
            if variant.get("export"):
                item = variant["export"]
                variant["audio_url"] = (
                    f"/api/v1/projects/{variant['project_id']}/exports/{item['version']}/narration.wav"
                )
                variant["download_url"] = (
                    f"/api/v1/projects/{variant['project_id']}/exports/{item['version']}/bundle.zip"
                )
        return result

    def review(self, key, label, comment):
        if not isinstance(comment, str) or len(comment) > 2000:
            raise ValueError("Nhận xét tối đa 2000 ký tự")
        with self.w.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload FROM studio_quality_state WHERE key=?", ("run:" + key,)
            ).fetchone()
            if not row:
                raise KeyError(key)
            run = json.loads(row[0])
            if label not in [v["label"] for v in run["variants"] if v["status"] == "succeeded"]:
                raise ValueError("Chọn một bản đã tạo xong")
            run["owner_review"] = dict(
                preferred_variant=label,
                comment=comment,
                source="explicit_owner_selection",
                created=time.time(),
            )
            run["updated"] = time.time()
            db.execute(
                "UPDATE studio_quality_state SET payload=? WHERE key=?",
                (json.dumps(run, ensure_ascii=False), "run:" + key),
            )
        write_json(self.w.settings.assets / "evidence/quality-sprint-01/runs" / key / "run.json", run)
        return self.dto(run)
