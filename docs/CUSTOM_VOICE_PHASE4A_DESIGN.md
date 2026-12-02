# ADR 0037 — VieNeu custom voice/corpus foundation

Owner explicitly selected VieNeu Turbo over the R4 Qwen candidates and authorized Phase 4A on
`feature/vieneu-custom-voice` from main `0a6cf2c`. Qwen is ARCHIVED / NOT_SELECTED, VoxCPM2 DEFERRED.
No branch/audio/history removal or experimental research merge. No remote compute/training/model upgrade.

Extend the existing Registry with additive `voice_assets` metadata (registry v3 preserved, backup before
extension), existing ProductionService/worker and QualityStudio. Stable speaker profiles and immutable
per-reference Voice IDs coexist with unchanged presets. Display metadata is separate from cache identity.
Only explicit storage+clone consent allows importing one declared speaker's recordings. Keep raw,
separate normalized PCM, SHA-bound selected references, manual corpus transcripts and immutable snapshots.
Commercial/training rights stay separate and PENDING; successful inference/ratings do not grant rights.

Reference enrollment is offline and hash-pinned; no pickle, remote model code, SDK upgrade or implicit
asset download. Cached embedding/codes bind exact voice/reference/base/runtime. New reference means
new voice/cache identity. Unapproved voices are usable only by the explicit preview path; production
requires an Owner-approved matching preview. Preserve historical results and block new generation after
archive. Corpus snapshots do not authorize training or contain assumed speech from other speakers.

Reuse current React/FastAPI/library/quality/player/tasks rather than new services. Implement actual
upload/QC/source playback/selection/reference/corpus persistence; no fake fine-tune or voice quality PASS.
With no consented audio, actual custom voice remains BLOCKED_INPUT and local missing add-ons are explicit.
Phase 4D reserves grouped dataset splits, safe training loader, adapter/base identities and honest full-state
resume semantics. See [implementation/audit/evidence](CUSTOM_VOICE_PHASE4A_REPORT.md).