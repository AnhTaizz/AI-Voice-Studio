"""Advisory speech comparison and checksum-bound listening marks on existing Quality Lab artifacts."""

import json
import math
import re
import time
import unicodedata
import uuid
import wave
from array import array
from difflib import SequenceMatcher
from pathlib import Path

from .acoustics import acoustic_profile
from .assembly import boundary_plan
from .dotenv import reject_credentials
from .resources import preflight, sha256
from .text_intelligence import text_hash

ISSUES = {
    "stumble",
    "pronunciation",
    "pause_long",
    "pause_short",
    "unnatural",
    "omission",
    "repetition",
    "other",
}


def tokens(value):
    return re.findall(r"\w+", unicodedata.normalize("NFC", value).casefold())


def compare_speech(spoken, asr, path):
    """Word mismatch/alignment and acoustic heuristics; never an acceptance verdict."""
    expected, heard = tokens(spoken), tokens(asr["text"])
    suspects = []
    for op, a, b, c, d in SequenceMatcher(None, expected, heard, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        suspects.append(
            dict(
                kind={
                    "delete": "possible_omission",
                    "insert": "possible_addition_or_repetition",
                    "replace": "recognition_or_pronunciation_mismatch",
                }[op],
                expected=" ".join(expected[a:b]),
                heard=" ".join(heard[c:d]),
                expected_word_range=[a, b],
                asr_word_range=[c, d],
                confidence="UNVERIFIED_ASR_SIGNAL",
            )
        )
    words = [w for segment in asr["segments"] for w in segment.get("words", [])]
    previous = None
    for word in words:
        duration = word["end"] - word["start"]
        if duration > 0.9:
            suspects.append(
                dict(
                    kind="possible_prolonged_word",
                    start=word["start"],
                    end=word["end"],
                    word=word["word"],
                    confidence="ASR_TIMING_UNCERTAIN",
                )
            )
        if previous and tokens(word["word"]) == tokens(previous["word"]) and tokens(word["word"]):
            suspects.append(
                dict(
                    kind="possible_repetition",
                    start=previous["start"],
                    end=word["end"],
                    confidence="ASR_MAY_REPEAT_OR_TEXT_MAY_INTEND_IT",
                )
            )
        previous = word
    profile = acoustic_profile(path, estimate_pitch=False)
    with wave.open(str(path), "rb") as stream:
        rate = stream.getframerate()
        data = array("h", stream.readframes(stream.getnframes()))
    # 20 ms peak quiet intervals; no trimming or word-level claim.
    start = None
    for i in range(0, len(data), max(1, rate // 50)):
        quiet = max((abs(x) for x in data[i : i + rate // 50]), default=0) <= 64
        if quiet and start is None:
            start = i
        if not quiet and start is not None:
            if (i - start) / rate > 0.85:
                suspects.append(
                    dict(
                        kind="unusual_quiet_interval",
                        start=start / rate,
                        end=i / rate,
                        confidence="AMPLITUDE_HEURISTIC_NOT_SEMANTICS",
                    )
                )
            start = None
    if start is not None and (len(data) - start) / rate > 0.85:
        suspects.append(
            dict(
                kind="unusual_quiet_interval",
                start=start / rate,
                end=len(data) / rate,
                confidence="AMPLITUDE_HEURISTIC_NOT_SEMANTICS",
            )
        )
    edge = data[-max(1, rate // 100) :]
    if edge and abs(data[-1]) > 500 and max(abs(x) for x in edge) > 1500:
        suspects.append(
            dict(
                kind="possible_abrupt_end",
                start=max(0, len(data) / rate - 0.02),
                end=len(data) / rate,
                confidence="EDGE_ENERGY_ONLY_NOT_CUTOFF_PROOF",
            )
        )
    return dict(
        spoken_text=spoken,
        spoken_sha256=text_hash(spoken),
        asr_text=asr["text"],
        asr_model_revision=asr["model_revision"],
        suspects=suspects,
        acoustic=profile,
        disposition="LISTENING_REVIEW_REQUIRED",
        automatically_rejected=False,
        content_verified=False,
        limits="Whisper Base errors, intended repeats, word timestamps and energy heuristics can be wrong. Cannot confirm a split Vietnamese syllable or naturalness. Compare actual dictionary-resolved spoken text, not original spelling.",
    )


def assemble_excerpt(settings, sources, target, policy, pause=0.35):
    """Bounded study assembly using the existing boundary planner; all PCM retained."""
    if not 1 <= len(sources) <= 6 or sum(s["duration"] for s in sources) > 120:
        raise ValueError("Short study only: <=6 segments / 120 seconds")
    plans = [
        boundary_plan(Path(a["path"]), Path(b["path"]), a["original"], pause, policy)
        for a, b in zip(sources, sources[1:])
    ]
    expected = (
        sum(Path(s["path"]).stat().st_size for s in sources)
        + sum(p["added_frames"] * 2 for p in plans)
        + 65536
    )
    preflight(settings, expected)
    target = Path(target)
    if target.exists():
        raise ValueError("Keep prior audio; use a new artifact identity")
    target.parent.mkdir(parents=True, exist_ok=True)
    timeline, frame = [], 0
    with wave.open(str(target), "wb") as output:
        output.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        for i, source in enumerate(sources):
            if sha256(Path(source["path"])) != source["sha256"]:
                raise ValueError("Study source checksum changed")
            if i:
                gap = plans[i - 1]["added_frames"]
                output.writeframes(b"\0\0" * gap)
                frame += gap
            with wave.open(str(source["path"]), "rb") as stream:
                if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth()) != (48000, 1, 2):
                    raise ValueError("Native Turbo PCM16 only")
                n = stream.getnframes()
                output.writeframes(stream.readframes(n))
            timeline.append(
                dict(
                    segment_id=source["segment_id"],
                    start=frame / 48000,
                    end=(frame + n) / 48000,
                    raw_sha256=source["sha256"],
                    job_id=source.get("job_id"),
                )
            )
            frame += n
    return dict(
        path=str(target),
        sha256=sha256(target),
        duration=frame / 48000,
        timeline=timeline,
        boundaries=plans,
        policy=policy,
        raw_pcm_preserved=True,
    )


class SpeechRepair:
    def __init__(self, quality):
        self.q = quality
        self.w = quality.w
        self.store = quality.store

    def artifact(self, key, label):
        run = self.store.get("run", key)
        variant = next((v for v in run["variants"] if v["label"] == label), None)
        if variant is None:
            raise ValueError("Unknown listening variant")
        if not run.get("repair_study") or not variant.get("repair_audio"):
            raise ValueError("Not a retained repair artifact")
        info = variant["repair_audio"]
        path = (self.w.settings.assets / info["artifact"]).resolve()
        if not path.is_relative_to(self.w.settings.assets.resolve()) or sha256(path) != info["sha256"]:
            raise ValueError("Listening artifact identity changed")
        return run, variant, path

    def marks(self, key):
        self.store.get("run", key)
        return [r for r in self.store.list("listening_mark") if r["run_id"] == key]

    def mark(self, key, body):
        run = self.store.get("run", key)
        variant = next((v for v in run["variants"] if v["label"] == body.get("variant")), None)
        if variant is None or variant.get("status") != "succeeded":
            raise ValueError("Choose a completed listening variant")
        if variant.get("repair_audio"):
            _, _, path = self.artifact(key, body["variant"])
            info = variant["repair_audio"]
            checksum, duration, timeline = info["sha256"], info["duration"], info["timeline"]
        else:
            info = variant["export"]
            path = self.w.settings.assets / info["artifact"] / "narration.wav"
            checksum, duration = info["sha256"], info["duration"]
            manifest = json.loads(path.with_name("manifest.json").read_text(encoding="utf-8"))
            timeline = [
                dict(segment_id=s["id"], start=s["start"], end=s["end"]) for s in manifest["segments"]
            ]
        if sha256(path) != checksum or body.get("audio_sha256") != checksum:
            raise ValueError("Audio changed; listen again before feedback")
        at = body.get("at_seconds")
        if type(at) not in (int, float) or not math.isfinite(at) or not 0 <= at < duration:
            raise ValueError("Timestamp outside listening audio")
        issue = body.get("issue")
        comment = body.get("comment", "")
        if issue not in ISSUES or not isinstance(comment, str) or len(comment) > 2000:
            raise ValueError("Choose a bounded listening issue/comment")
        reject_credentials(comment)
        segment = next((s for s in timeline if s["start"] <= at < s["end"]), None)
        record = dict(
            id=uuid.uuid4().hex,
            run_id=key,
            variant=variant["label"],
            audio_sha256=checksum,
            at_seconds=at,
            segment_id=segment["segment_id"] if segment else None,
            segment_seconds=at - segment["start"] if segment else None,
            issue=issue,
            comment=comment,
            created=time.time(),
            source="explicit_owner_listening_mark",
            approval="NOT_A_PRODUCTION_APPROVAL",
        )
        return self.store.put("listening_mark", record["id"], record)

    def apply(self, key, body):
        """Owner listening selection is required; never rank/apply from an ASR signal."""
        run, variant, path = self.artifact(key, body["variant"])
        if (
            body.get("listening_approved") is not True
            or (run.get("owner_review") or {}).get("preferred_variant") != variant["label"]
        ):
            raise ValueError("Choose this candidate after listening before replacing a segment")
        if not run.get("repair_segment_id") or not variant.get("candidate_job_id"):
            raise ValueError("A complete, source-bound segment candidate is required")
        if body.get("audio_sha256") != sha256(path):
            raise ValueError("Candidate audio changed; listen again")
        p = self.w.get(run["source_project_id"])
        segment = next(s for s in p["segments"] if s["id"] == run["repair_segment_id"])
        if (
            text_hash(segment["spoken"]) != run["source_spoken_sha256"]
            or text_hash(segment["original"]) != run["source_original_sha256"]
        ):
            raise ValueError("Source text changed after the candidate was prepared")
        job = self.w.service.registry.job(variant["candidate_job_id"])
        result = self.w.service._existing_result(job)
        if not result or sha256(Path(result["audio"])) != sha256(path):
            raise ValueError("Candidate native job and listening artifact differ")
        self.w.select_audio_version(
            p["id"],
            segment["id"],
            job["id"],
            body["expected_audio_sha256"],
            allow_new=True,
            source_hashes={"original": run["source_original_sha256"], "spoken": run["source_spoken_sha256"]},
        )
        return dict(
            project_id=p["id"],
            segment_id=segment["id"],
            job_id=job["id"],
            status="SELECTED_EXPORT_STALE",
            other_segments_preserved=True,
            export_created=False,
        )

    def generate(self, task, should_stop):
        """One explicit same-text candidate, using existing native jobs and unchanged guards."""
        from .contracts import SynthesisRequest
        from .quality_settings import EXPERIMENT_VERSION
        from .resources import exclusive_lock

        key, option = task["payload"]["run_id"], task["payload"]["option"]
        options = {
            "repeat-baseline": {},
            "temperature-0.70": {"experiment": {"version": EXPERIMENT_VERSION, "temperature": 0.70}},
            "repetition-1.10": {"experiment": {"version": EXPERIMENT_VERSION, "repetition_penalty": 1.10}},
        }
        if option not in options:
            raise ValueError("Choose a reviewed one-factor Turbo trial")
        with exclusive_lock(self.w.settings.assets / "locks/repair-run" / (key + ".lock")):
            run = self.store.get("run", key)
            p = self.w.get(run["source_project_id"])
            segment = next(s for s in p["segments"] if s["id"] == run["repair_segment_id"])
            if (
                text_hash(segment["spoken"]) != run["source_spoken_sha256"]
                or text_hash(segment["original"]) != run["source_original_sha256"]
            ):
                raise ValueError("Source changed; prepare a new listening group")
            if any(
                p["configuration"]["voice"].get(field) != run["configuration"]["voice"].get(field)
                for field in ("id", "model_id", "model_revision", "reference", "version")
            ):
                raise ValueError("Voice/reference changed after listening group preparation")
            if (
                p["configuration"].get("parameters") != run["configuration"].get("parameters")
                or segment.get("direction")
                or (option != "repeat-baseline" and p["configuration"].get("parameters"))
            ):
                raise ValueError(
                    "This one-factor pilot requires the frozen baseline parameters and no Director override"
                )
            reserved = run.setdefault("candidate_requests", {})
            if option in reserved and reserved[option].get("status") == "succeeded":
                return dict(status="REUSED_CANDIDATE", job_id=reserved[option]["job_id"])
            complete = sum(bool(v.get("candidate_job_id")) for v in run["variants"])
            if complete >= 2:
                raise ValueError(
                    "At most three listening versions including baseline; listen before another experiment"
                )
            if should_stop():
                return dict(status="CANCELLED_BEFORE_INFERENCE")
            parameters = p["configuration"]["parameters"] if option == "repeat-baseline" else options[option]
            request = SynthesisRequest(segment["spoken"], run["voice_id"], parameters=parameters)
            if option not in reserved:
                reserved[option] = dict(job_id=uuid.uuid4().hex, status="reserved", parameters=parameters)
            row = reserved[option]
            self.q.save(run)
            try:
                try:
                    job = self.w.service.registry.job(row["job_id"])
                except KeyError:
                    job = None
                if job and job["status"] == "succeeded":
                    result = self.w.service._existing_result(job)
                    if not result:
                        raise ValueError("Retain corrupted candidate for explicit investigation")
                elif job:
                    result = self.w.service.retry(row["job_id"], use_cache=False)
                else:
                    result = self.w.service.generate(request, use_cache=False, job_id=row["job_id"])
                path = Path(result["audio"])
                label = "trial-" + option
                metrics = acoustic_profile(path, estimate_pitch=False)
                metrics.update(
                    result["metrics"],
                    audio_seconds=result["quality"]["duration_seconds"],
                    raw_audio_reused=False,
                )
                run["variants"].append(
                    dict(
                        label=label,
                        description="One-factor " + option + "; same text/voice/reference, stochastic draw",
                        status="succeeded",
                        project_id=None,
                        export=None,
                        candidate_job_id=result["job_id"],
                        configuration=p["configuration"],
                        effective_parameters=parameters,
                        effective_sampling=(result["metrics"].get("internal_trace") or [{}])[0].get(
                            "sampling"
                        ),
                        metrics=metrics,
                        repair_audio=dict(
                            artifact=path.relative_to(self.w.settings.assets).as_posix(),
                            sha256=sha256(path),
                            duration=result["quality"]["duration_seconds"],
                            policy="native-segment-no-outer-assembly",
                            timeline=[
                                dict(
                                    segment_id=segment["id"],
                                    start=0,
                                    end=result["quality"]["duration_seconds"],
                                )
                            ],
                        ),
                    )
                )
                row.update(status="succeeded", audio_sha256=sha256(path))
                run["blocked_candidates"] = dict(
                    status="CANDIDATES_READY_OWNER_LISTENING_REQUIRED",
                    complete_new_candidates=sum(bool(v.get("candidate_job_id")) for v in run["variants"]),
                )
                self.q.save(run)
                return dict(
                    status="CANDIDATE_READY_OWNER_LISTENING_REQUIRED",
                    job_id=result["job_id"],
                    run_id=key,
                    variant=label,
                )
            except Exception as exc:
                row.update(status="failed", exception_type=type(exc).__name__, error=str(exc))
                self.q.save(run)
                raise
