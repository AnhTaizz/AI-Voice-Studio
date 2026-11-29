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

