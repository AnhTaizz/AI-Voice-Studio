# ADR 0039 — Corpus Manager and controlled Turbo production studies

2026-12-01. Extend checkpoint 92da07e on the existing feature branch; main 0a6cf2c remains unchanged.
No source copies, new TTS models, remote dispatch, training, paid compute, automatic promotion or push/merge.

Keep the existing VoiceCorpus/voice_assets registry, durable source/reference identities, tasks and UI.
Add engine-independent signal analysis/export helpers; do not create a parallel corpus database/framework.
Bulk import uses sequential bounded existing upload requests, per-file results and checksum deduplication.
Raw and normalized duplicates are skipped in a profile; cross-speaker duplicates are rejected rather than
silently reassigned. Source recordings remain immutable. Noise energy/ZCR signals are uncertain and never
claim SNR, diarization, linguistic content, transcript correctness or absence of noise.

Silence segmentation proposes explicit editable ranges, not transcripts. Saving commits ordinary corpus
clips requiring Owner review. A boundary recut creates a new clip and versioned supersedes relationship;
old WAVs, reviews and content-addressed snapshots remain available. Transcript/style/language edits require
review again. Approved unique duration unions overlapping intervals per source recording; total clip
duration is also reported, so overlap is not hidden. Speaker identity stays bound to the declared profile.

Retain legacy inventory snapshots and add reviewed-only v2 snapshots, without binding generic corpus to
one engine. Explicit export validates snapshot/WAV/review identity and writes a bounded portable ZIP with
manifest, JSONL and checksum-named WAVs. Source groups and exact duplicate PCM never span splits;
conflicting duplicate labels block export. Every export remains training_authorized=false, including
insufficient-source cases. The future training contract covers rights, models, LoRA, safe full-state resume
and evaluation separately. No arbitrary serialized object or remote code loader is introduced.

Reuse existing QualityStudio assembly A/B and portable local runner for Turbo research. A/B must preserve
raw PCM and native rates; sampling variants bind actual supported parameters and all receipts. Batch
results enter ordinary ProductionService jobs and Workspace segment versions before Quality Lab export.
No global cache overwrite or default tuning change is required. Voice quality and emotion support are
never inferred from metadata/metrics, and Owner chooses any winner after listening.

Keep STT unintegrated until an isolated, pinned, licensed, platform-compatible bundle and memory budget
are reviewed. Existing manual transcripts remain fully functional. Remote enrollment is research only;
existing GPU transport/authorization is not permission to upload reference recordings or dispatch.