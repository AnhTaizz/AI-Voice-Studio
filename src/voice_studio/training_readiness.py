"""Read-only compatibility checks against the pinned official Turbo preprocessing schema."""

import json

from .corpus_manager import reviewed
from .model_manager import read_lock

UPSTREAM = "2e3532fd65c00fc1862cf8ba89f309899453b4f7"


def inspect(corpus, key, version):
    snapshot = json.loads(corpus.dataset_path(key, version).read_text(encoding="utf-8"))
    issues = []
    warnings = []
    seen = {}
    sources = set()
    speakers = set()
    for clip in snapshot["clips"]:
        sources.add(clip["source_audio_sha256"])
        speakers.add(clip.get("speaker_id", clip["voice_id"]))
        if not clip.get("transcript", "").strip():
            issues.append(dict(clip=clip["id"], code="MISSING_TRANSCRIPT"))
        if not reviewed(clip):
            issues.append(dict(clip=clip["id"], code="OWNER_REVIEW_REQUIRED"))
        if not 3 <= clip["duration"] <= 15:
            issues.append(dict(clip=clip["id"], code="OFFICIAL_TURBO_DURATION_3_15_SECONDS"))
        if clip.get("language", "und").split("-")[0] != "vi":
            issues.append(dict(clip=clip["id"], code="TARGET_ADAPTER_LANGUAGE_REVIEW_REQUIRED"))
        if clip["quality"].get("findings"):
            issues.append(dict(clip=clip["id"], code="TECHNICAL_QC_FINDINGS"))
        if clip["audio_sha256"] in seen:
            issues.append(dict(clip=clip["id"], code="DUPLICATE_AUDIO", other=seen[clip["audio_sha256"]]))
        seen[clip["audio_sha256"]] = clip["id"]
        timestamps = clip.get("transcript_timestamps", [])
        bounds = all(0 <= s["start"] <= s["end"] <= clip["duration"] + 0.08 for s in timestamps)
        if not bounds:
            issues.append(dict(clip=clip["id"], code="TIMESTAMP_OUT_OF_BOUNDS"))
        warnings.append(
            dict(
                clip=clip["id"],
                alignment=clip.get("alignment_status", "OWNER_LISTENING_ONLY_NOT_FORCE_ALIGNED"),
                content_alignment_verified=False,
            )
        )
    if len(speakers) != 1:
        issues.append(dict(code="SINGLE_SPEAKER_REQUIRED"))
    if len(sources) < 3:
        issues.append(dict(code="INSUFFICIENT_INDEPENDENT_SOURCE_GROUPS"))
    if snapshot["rights"].get("training_status") != "CLEARED":
        issues.append(dict(code="TRAINING_RIGHTS_PENDING"))
    issues.append(dict(code="TRAINING_EXECUTION_NOT_AUTHORIZED"))
    lock = read_lock("vieneu-turbo-fp32")
    return dict(
        corpus_version=version,
        official_preprocessing_revision=UPSTREAM,
        source_schema="metadata.csv: file_name|text; single-speaker",
        processed_schema=["phones", "codes", "speaker_embedding", "duration", "text", "file_name"],
        converted_or_encoded=False,
        training_ready=False,
        training_authorized=False,
        speaker_ids=sorted(speakers),
        source_groups=len(sources),
        issues=issues,
        alignment=warnings,
        target_model_revision=lock["revision"],
        tokenizer_codec_provenance="Pinned inference assets; separate training safe-loader review still required",
        split_policy="Freeze original-source groups; preserve test/validation and evaluation corpus",
        lora_adapter_identity=dict(
            status="NOT_CREATED",
            parent_model_revision=lock["revision"],
            corpus_version=version,
            configuration_sha256=None,
        ),
        checkpoint_resume="NOT_RUN; weights-only is not a resumable checkpoint",
    )
