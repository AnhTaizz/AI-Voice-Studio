# Architecture contracts — baseline 0.5

Repository layout (ADR 0021): `AI-Content-Studio/AI-Voice-Studio` is an independent child Git repository.
Workspace container metadata and `.local` staging history are not production dependencies. The current
workspace entry is a junction to the existing physical repo; engine/model/assets paths and identities remain
unchanged. Other child projects are outside this session's scope. See [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md).

This implements the supplied brief; owner ratification is pending. Do not silently broaden these contracts.

1. **Model**: `id`, `engine`, immutable upstream revision, source, runtime version and capabilities.
   Changing an existing ID's contents fails; register a new versioned ID. Bundle lock records each filename,
   byte size and SHA-256. A downloaded file is usable only after verification.
2. **Voice**: stable speaker identity distinct from style, engine/model relation, model revision, reference
   and reference version/hash. Favorites are mutable library metadata, excluded from audio cache identity.
   Presets are author-defined assets; their names are not independently verified real-person identities.
3. **Capability manifest**: language/device, minimum VRAM/RAM, cloning, fine-tuning, multi-speaker, speed,
   emotion, maximum input, format, code/weights licenses, voice rights and training-data disclosure.
   Flags describe the installed adapter; an upstream feature does not become available automatically.
   No common parameter bag that engines silently ignore. Mock/Nano accept seed; Nano also accepts speed
   0.75–1.25. Turbo accepts neither seed nor speed; Piper accepts speed via length_scale=1/speed, no seed.
4. **SynthesisRequest**: original Unicode text, voice ID, language, provider ID, engine-specific validated
   parameters, audio format. Defaults are resolved before hashing. Empty/oversized/unsupported requests fail
   before dispatch. Script normalization must produce a separate spoken text with dictionary provenance.
5. **TTSEngine**: `synthesize(request, model, voice, target) -> metrics`; receives resolved identities,
   produces PCM16 mono WAV at the pinned native sample rate (Nano 24000, Turbo 48000, Piper 22050).
   Does not select compute or switch voices/models. Unsupported parameters fail before dispatch.
6. **ComputeProvider**: `execute(engine, request, model, voice, target) -> metrics`; enforces compatibility,
   resource policy, bounded runtime and explicit cost policy. Local: CPU, no fee, one worker. Provider IDs
   are routing choices, never a license or quality guarantee. Unsupported provider fails; no fallback.
7. **Job/segment**: pending → running → succeeded/failed; interrupted marks stale or invalid work. Automatic retries=0.
   Succeeded means execution produced structurally valid audio, never content approval. Future segment states
   add review_required/approved/rejected with bounded retries and immutable approved artifacts. Resume must
   use the same request hash and identities; startup reconciles validated artifact receipts or marks interrupted; explicit retry/resume reruns a complete request with a maximum of 3 total attempts. Per-job OS locks and claim tokens prevent duplicate execution.
8. **Cache**: SHA-256 of spoken text, language, model revision, runtime/capabilities, voice reference/version,
   parameters and output format. Provider excluded only because identity is preserved. WAV hash is checked
   before reuse. Corrupt entry regenerates; cache hits keep source generation metrics separate from lookup.
9. **QC**: structured findings plus `human_review_required`. ASR comparisons are uncertain error signals;
   never replace source text or assert perfect completeness from ASR alone. Retry exhaustion sends to review.
10. **Artifacts**: versioned UTF-8 manifest, relative artifact names, hashes, exact identities and metrics.
    Segment timestamps derive from audio duration; word timestamps require an alignment method/version and
    confidence. Never imply word timing from evenly spaced text or a single segment boundary.
11. **Pronunciation** (future): global < channel < project precedence; explicit dictionary revision/scope
    contributes to the spoken-text provenance/cache. Original script text remains unchanged when imported.
12. **Training checkpoint** (future): kind=`weights_only|adapter_only|full_state`; full_state must include
    model/adapter, optimizer, scheduler, RNG, step/epoch, data cursor and compatible environment. Resume
    compatibility includes engine/base revision, tokenizer, adapter shape/config and preprocessing versions.
    Cross-provider transfer verifies checksums/contracts; no promise of universal checkpoint compatibility.
13. **Telemetry**: inference seconds excludes load, RTF=inference/audio duration, wall time includes worker
    overhead, worker-tree RSS is sampled at 50 ms and may miss brief peaks; the worker also reports its OS peak. Local service fee=0 excludes electricity.
    Quotas/costs from remote providers must be measured/reported or explicitly user-supplied/unknown.

14. **Voice Library/Comparison**: stable voice IDs, upstream metadata separate from Owner ratings. Five explicit
    integer scores 1–5, append-only history with voice revision, comments/tags and optional valid job link;
    no automated quality score or commercial clearance. Comparison accepts 1–5 distinct voices and identical
    source text, runs sequentially, reuses only valid artifacts and exports JSON/CSV with null/blank unrated
    scores. Bounded configured corpus: eight cases, <=5 explicitly selected voices.
15. **Readiness**: model files READY requires full manifest/size/hash integrity. Engine READY additionally
    requires a successful real audio receipt matching current dependency/preset/config fingerprint. Discovery
    does not imply inference success. Resource blocks record exact available/required bytes without fallback.

JSON schema_version=1; SQLite user_version=3, with in-place v1/v2 migrations preserving history. Phase 1B extensions are recorded in PHASE1B_DESIGN.md; Phase 2 in PHASE2_DECISIONS.md. Unknown database schema versions fail rather than overwrite.
Schema/API changes need migration, fixtures and an ADR before replacing accepted data.

Phase 3 adds a separate production workspace SQLite schema 1, leaving registry v3 unchanged.
Project/segment IDs are stable; original import and effective configuration snapshots persist; text edits
invalidate only affected segments. Keep previous job artifacts until a valid replacement exists; exports
require all current segments valid. Manual resume skips valid segments; three job attempts, no auto retry.
Cancel acknowledges STOP_REQUESTED before safe-boundary completion, never claims immediate worker termination.
Dictionary Project > Channel > Global is NFC/one-pass/boundary-aware, no recursive substitution. Existing
projects reapply only by explicit edit. Export uses native PCM16 mono and actual frame durations + pauses;
SRT is segment-level, not forced alignment. No commercial clearance inferred from generation/review.
Detailed contracts and backup/ownership policy: [PHASE3_DECISIONS.md](PHASE3_DECISIONS.md).
# Web UI adapter — 2026-11-29

`ui` launches the web interface; `ui --legacy` retains standalone Gradio. `/legacy` and root Gradio API
aliases preserve existing clients. The new same-origin `/api/v1` JSON adapter uses `X-Studio-Client: web`.
Draft PUT requires an optimistic revision; conflicting edits return 409 and preserve both local texts.
Render submission requires a request key, with a durable reserved project ID and no duplicate dispatch.
Tasks persist owner PID/birth time; dead owners become interrupted and require manual resume.
Cancellation is acknowledged after a segment boundary. Output validation and domain retry limits still apply.
Workspace schema 2 adds `studio_drafts`/`studio_tasks`; migration saves a versioned SQLite backup.
Registry schema remains 3. See [ADR 0020](WEB_UI_DESIGN.md) and [user guide](USER_GUIDE.md).

# Optional quality extension — 2026-11-29

`studio_quality_state` is an additive namespaced JSON table with its own version 1 and a pre-extension
SQLite backup. Workspace PRAGMA stays 2; registry stays 3. Old readers ignore this table.
Only explicitly approved, enabled and compatible pronunciation rules participate in the existing
one-pass dictionary. Reapply requires a fresh diff token, preserves audio history, and invalidates only
changed spoken segments. Native reading and candidate provenance do not imply verification.

Turbo accepts opt-in `parameters.experiment` with `version=quality-sprint-01-v1`; unknown fields,
nonfinite/bool values and unsupported seed/speed/emotion are rejected. Fully expanded settings enter
job manifests and cache identity; actual engine configuration and internal chunk trace enter metrics.
Study model/voice configuration is pinned; silent substitution on resume is refused.

`legacy-fixed-v1` remains the export default. `adaptive-silence-v1` measures 10 ms edge windows at PCM16
peak <=64, adds only the deficit to versioned boundary targets, and never trims/fades. Timestamps include
integer PCM frames. New `subtitles.srt` defaults to current edited original text. Optional
`subtitles.spoken.srt` is derived from that immutable export manifest; old exports are not rewritten.

Quality studies use their own projects and durable tasks, bounded existing job retries, explicit manual
resume and resource guards. Completed valid artifacts are reconciled/reused after restart; corruption
fails visibly instead of overwriting. Owner preference does not automatically approve voice quality.
Local/disabled/manual JSON modes never send scripts externally. Live Gemini/CLI remain unavailable.

# Credential/Gemini extension — 2026-11-29

ADR 0023 supersedes the Gemini-disabled statement above: Owner authorized a free-tier synthetic smoke.
`Settings.from_env()` autoloads `.env` with OS precedence; `.env.example` is documentation only.
An isolated worktree can locate the main checkout's `.env`; `AVS_ENV_FILE` selects a path explicitly.
Credentials never enter DTOs/manifests/frontend, and TTS child environments remove them. API JSON writes
reject accidental credential content before persistence. `.env` and `.env.*` remain ignored.

Provider status is an allowlisted DTO: Configured is presence; Authenticated requires explicit verification;
Ready requires successful validated output and current policy. Startup/status GET performs no live request.
Readiness is process-local, not a promise of remaining provider quota. Missing optional credentials are safe.

Gemini is text intelligence, independent of TTS/compute. Structured Builder v2 adds unapproved numeric/
abbreviation/symbol readings and anchored dialogue/thought/narration/boundary suggestions. No story rewrite,
automatic pronunciation approval or overwrite. Existing compatible approved rules and knowledge are reused;
only unknown terms are sent, with known terms masked. Cache/budget records are additive namespaces in the
existing extension table. No SQLite version bump, new dependency, external LLM CLI or remote GPU adapter.
Current authorization permits only the exact built-in synthetic sample; real scripts require separate consent.

# Voice Director Lite — ADR 0024

Direction plans are source/configuration/dictionary-bound, versioned annotations with before/after context.
Narration type, speaker/emotional intent, intensity, pace, exact emphasis anchors, pause intent,
pronunciation references and confidence remain separate from effective controls. Mutable voice favorites
are excluded from plan identity. Original script is never rewritten. Valid plans and Owner edits are reused;
schema/source checks, CAS revisions and cache locks prevent silent replacement. Local fallback is explicit.
Gemini shares the prior free-model policy, one-key ledger and disclosure gate; no new paid/remote route.

Only explicit apply attaches effective direction to segments. Native pace is Nano/Piper-only; Turbo
sampling remains bounded/versioned. Source hash/request parameter mismatch rejects generation/recovery.
Effective changes invalidate the segment state while preserving all current/version artifacts. Exports
record actual generation receipts and measured additive direction pauses; no raw frames are removed.
Unsupported emotion, emphasis, custom reference style, phoneme override, pitch and stretch are visible.

Owner feedback is append-only and bound to plan revision, segment/source, actual job/WAV SHA, timestamp,
issue types, intended/effective controls and configuration. It never implies voice approval/training consent.
Storytelling A–E is a separate study kind; same original and approved dictionary across variants.
Manual resume deduplicates active tasks and retains whole-job retry limits. No automatic retry.

Portable research runner is dry-run by default; explicit local execution reuses one model and commits
each validated audio/receipt atomically. Completed hashes/identities are rechecked on resume; corruption
or an orphan is preserved and refused. Existing resource/worker guards remain. CPU manual-host preparation
does not mean Kaggle/Modal/GPU Ready; GPU is refused pending safe loaders and reviewed platform artifacts.

# Phase 3B portable GPU execution — ADR 0025

The preceding CPU-only readiness limitation is superseded by an **experimental**, separately identified
safe GPU loader and manual transport. There is still no verified GPU execution/READY provider.
SynthesisRequest gains optional `execution` v1 (backend/runtime/artifacts/cohort). Legacy local requests
omit it in SQLite, retain existing cache identity and normalize a missing field to None on comparison.
Only explicit GPU/remote providers accept an execution envelope. Backend/cohort enters remote cache and
manifest identity; GPU output never populates the legacy CPU cache or CPU EngineCatalog validation.

Existing SQLite schema versions remain unchanged; transfer state uses an additive quality namespace.
New remote projects/jobs preserve source originals and reserve durable IDs, initially PENDING. Existing
startup recovery may mark an unclaimed reservation INTERRUPTED with zero attempts; the prepared transfer
still awaits explicit import. No local RUNNING state is inferred from a remote session.
Whole-subset integrity validation precedes production publication,
then existing claims, atomic audio/receipt/manifest finalization and segment version commit are reused.
Native audio existence/QC/SHA remain authoritative. Duplicate/restart import reconciles existing artifacts
without another output/version. Conflicting audio, stale source/direction and unsupported preset identity
are refused; explicit retries remain bounded. See REMOTE_EXECUTION.md for exact bounds and recovery.

Settings/Production prepare/download/import are local operations; no provider SDK/network submission.
CPU transport readiness does not bypass per-engine model/RAM checks. Kaggle remains EXPERIMENTAL and other
GPU providers NOT_READY. Imported telemetry is Owner-supplied and unattested, never proof of GPU readiness.
Current old servers remain available for unsaved work; new GPU cohorts require the Phase 3B runtime.

Gemini local RPM/TPM/rolling-24h attempt caps are explicit configurable backend policy, distinct from
unknown actual provider quota. OS environment overrides policy. Changes append an audit record and do not
reset the shared one-key ledger. Owner authorized exactly one additional synthetic Direction generation;
it succeeded, and the one-off cap was restored to 5 while all six historical attempts remained stored.
No second generation, key rotation, model substitution, production story transfer or paid fallback.


# Kaggle live execution — ADR 0026

For the one Owner-authorized synthetic request, backend Kaggle SDK supports explicit verify/submit/
refresh/collect. Startup and credential detection do not call remote APIs. Only token/username reach the
isolated local SDK process; no credential enters uploaded notebook/input/output or public DTO.
Account free quota and pay-to-scale=false are checked before dispatch. A durable one-session reservation
precedes the sole mutating API call; double submit/restart/ambiguous response cannot dispatch again.
Provider timeout and separate setup/inference/child budgets bound the one execution.

Collection binds private notebook version/uploaded code/request SHA, checks a bounded delivery manifest,
resumes checked partials and validates CUDA parameter/utilization evidence before native result import.
Manual unattested import cannot mark GPU READY. Readiness requires actual matching audio/import evidence,
distinct from configuration, explicit authentication, current quota and Owner voice-quality approval.
Failed reauthentication clears the current authenticated/Ready claim without deleting historical audio.

Native import recovers only the exact transfer job IDs, avoiding unrelated queued jobs/global QC scans.
Global startup recovery remains unchanged. Recollect/reimport must not generate audio, add attempts or
duplicate segment versions. Staging timestamps/project updated_at can refresh during full validation;
committed WAV content/timestamps and identities remain stable. The completed live authorization is consumed.
See KAGGLE_LIVE_EXECUTION.md and evidence/kaggle-live/validation.json for exact measured scope.


# Phase 4A custom voice extension - ADR 0037

`voice_assets` is an additive metadata table in registry.sqlite3, with a pre-extension backup; registry
user_version stays 3. Stable speaker profile ID and immutable reference Voice ID are separate.
Built-in immutable identities stay unchanged. Display metadata/archive never invalidate existing audio.
Reference Voice cache identity includes distinct model cohort, base revision, reference path/checksum and
version. Offline numeric enrollment cache must validate before synthesis cache reuse; no pickle/unpinned
model code. Preview does not grant production approval; explicit Owner listening approval must match a
valid preview job/WAV/reference. Rights declarations, commercial clearance and training are distinct.

Upload preserves raw bytes, records source/normalized checksums and QC, one declared speaker per profile.
Manual corpus edits create metadata versions. Dataset inventory versions are immutable content-bound
snapshots with source recording/clip/transcript/rights lineage, never implicit training consent.
Training/adapter/full-state resume is reserved to Phase 4D; safe loader and grouped split required.
See CUSTOM_VOICE_PHASE4A_REPORT.md for API/workflow, resource limits and real-vs-fixture evidence.

# Phase 4A.1 — ADR 0038

Enrollment cache remains bound to immutable voice/reference/model/runtime/config. Installer is explicit,
allowlisted and separate from status/inference. CPU ONNX readiness and GPU custom support are distinct.
Preview batches use existing worker/jobs and commit each WAV receipt before next inference; validated
partial jobs can finalize independently. Only explicit Owner listening approval exposes a reference to
production. Default selection requires an approved reference and optimistic profile revision; approving
another reference preserves an existing default. Project snapshots keep their selected reference.
Clip review is explicit, audio/transcript/version-bound and resets when transcript/style/language changes.
Corpus language/engine metadata is independent from current adapter languages; no implicit fallback.
Readiness statistics do not grant training or commercial rights. Unclaimed remote pending slots with
zero attempts remain pending on local startup and never imply execution authorization.
# Phase 4B — ADR 0039

Corpus import is bounded and source/normalized SHA-deduplicated; cross-speaker duplicates fail rather
than reassign identity. Signal segmentation only proposes editable ranges; noise proxies and QC never
auto-transcribe/approve. Recut appends a new immutable WAV/clip and versioned supersedes relation.
Reviewed-only snapshot v2 is engine-independent; legacy snapshots remain readable and verifiable.
Optional clip_ids selects an active reviewed subset without changing other clip reviews.

Portable export is explicit, max 256 MiB/1000 clips, ZIP+manifest+JSONL+checksum-named WAVs. Source/clip
hashes and review/version must validate. Original recordings/exact duplicate PCM share a split; duplicate
labels must agree. Insufficient groups leave test/validation empty. Dataset export never grants training
rights, model compatibility, full-state resume or production voice approval. See TRAINING_READINESS_CONTRACT.md.

Turbo studies preserve baseline/raw/native rate. Existing local portable receipts bind each authored
request, model/runtime, actual sampling parameters and audio SHA. Native finalization/Workspace versions
make the results available to the existing Quality Lab. No default sampling/pitch/speed/emotion change,
remote dispatch or automatic winner follows from study metrics.
# Phase 4C — ADR 0040

`corpus_stt` uses the existing durable task executor, 1..32 active clips (<=120 seconds), explicit language
or auto, a pinned local-only CPU INT8 model and a 2 GiB available-RAM guard under the local model lock.
No inference-time installation/download, external audio API, CUDA/CPU fallback or automatic retry.
Per-clip sealed receipts survive interruption. Cache identity binds audio/model/dependencies/loader/options/
language. Hashes, duration and timestamp bounds validate before candidate adoption. Parent timeout uses
monotonic elapsed time. Diagnostics retain exceptions without giving the worker application credentials.

New endpoints: POST custom-voices/{voice}/stt (clip_ids/language/request_key), POST clips/{clip}/stt/apply
(metadata version required), GET datasets/{version}/training-readiness. All use the existing API namespace
and browser mutation authorization. Approved/concurrently edited/manual transcripts are preserved. ASR
text/timestamps/probability are suggestions; automatic text cannot become Owner-approved/training-ready.
Corpus-only profiles have storage consent without cloning; enrollment/production still demand clone rights.
Exports include transcript origin, timestamp estimates and alignment uncertainty. Snapshots remain immutable.

A forced regenerate appends an audio/job version and preserves a valid existing cache entry. Long-form pilot
uses the current baseline, native 48 kHz PCM16 and segment-level SRT (not forced alignment). Registering a
completed export in Quality Lab uses the existing metadata-save reservation and copies no audio; new study
execution retains its own preflight. No default, winner or production approval follows from technical PASS.
# Phase 4C.1 — ADR 0041

Opt-in assembly policy adaptive-semantic-v2 credits retained source edge silence, distinguishes explicit
scene/paragraph/sentence/clause/continuation, and never removes/fades source PCM. Old policies/defaults
remain readable and unchanged. narration-phrases-v2 is an exact source-slice paragraph-first variant of
the existing protected word/name splitter; <=140 characters, no spelling hacks or arbitrary speed/pitch.

Read-only production ASR diagnostics reuse pinned SpeechToText runtime/cache/guards on <=6 native clips,
<=120 seconds each. Compare dictionary-resolved spoken text; word mismatch/timing/energy flags only
request listening. No automatic rejection/approval, production rewrite or corpus/training mutation.

Completed short artifacts reuse Quality Lab variants and bounded QualityStudio.save, with repair_audio
relative path/SHA/duration/source timeline. GET quality/runs/{key}/repair-audio/{label} verifies containment
and SHA. GET/POST quality/runs/{key}/listening-marks uses existing browser mutation authorization and
QualityStore. Marks bind actual variant SHA, finite timestamp, source segment/gap, bounded issue/comment.
Stale identities fail. They never overwrite Owner winner feedback or change a production current version.
Candidate selection remains an explicit existing listening review, never automatic deployment/pilot V2.
# Phase 4C.2 — ADR 0042

Source-bound repair groups retain original/spoken hashes and fixed voice/model/reference snapshots.
speech_repair_generate uses the existing durable task/native retry mechanism, at most three listening
versions including baseline, no automatic retries and unchanged RAM/storage/loader guards. Candidate
publication does not change production current audio. New labels append to the current blind order.

apply-repair requires an explicit Owner listening choice, complete native candidate and matching artifact/
job SHA. select_audio_version checks source and current SHA under the project lock, exact request text,
voice/reference/model identity and valid native audio. Only one segment's current job changes; every old
version and unrelated segment is preserved, review resets to NEEDS_REVIEW, exports become stale. Native
version parameters persist in export manifests. Later explicit export recomputes timestamps/SRT; previous
exports remain immutable. select-version restores an existing compatible version with explicit action.
No API call or agent automatically chooses a winner or prepares the live long-form pilot V2.
# Phase 4 integration release — ADR 0043

Optional local phase4-budget.json schema 1 binds both historical ledger SHA-256 and their prior minimum ceiling; additional allowance <=4 GiB. Overall configured cap and actual free-space guard remain, with >=10 GiB reserve. Missing grant retains legacy guards; malformed or changed history/grant fails closed. No automatic activation, renewal or history reset. Preflight returns active_budget_phase/phase4_ceiling_bytes/phase4_remaining_bytes plus historical counters. No generation, Pilot V2, default or external API authorization follows from storage approval.
