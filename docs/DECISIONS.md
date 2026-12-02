# Architecture decisions

ADR 0029 (2026-11-30): Prepare a review-only integration branch from Phase 3B `62b860a`, retaining
the twelve original commits after main. Exclude Phase 3C/VoxCPM2 research; keep staging WIP intact.
No contract/schema change, merge, push, production migration or new compute permission. Owner approval
is required for later integration. See [consolidation audit](REPOSITORY_CONSOLIDATION_AUDIT.md).

ADR 0021 (2026-11-29): Owner requested AI-Content-Studio as a parent workspace for independent child
projects. Voice Studio is the only active scope. Archive old staging/source copies; expose the sole live
repo and unchanged assets through workspace junctions while running applications hold the original source
directory. Preserve Git, audio and environments. No parent Git initialization or shared runtime/hub.
Details and validation: [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md).

These decisions implement the owner's brief as a working baseline. No prior approved architecture was
found. Owner ratification of the baseline remains explicit; none of the pending product choices blocks
an isolated, free, local technical sample.

| ADR | Decision | Rationale | Status |
|---|---|---|---|
| 0001 | Modular monolith, Python 3.11, SQLite, argparse, Gradio | Fits personal Windows tool and hardware; avoids queue/infra overhead | Implemented baseline |
| 0002 | Independent engine and provider Protocols | Model identity must survive compute-location changes | Implemented; only local CPU today |
| 0003 | Requested canonical root on E, assets outside Git | Brief specifies E:\AI-Content-Studio, unlike opened workspace | Implemented; existing opened folder used for staging |
| 0004 | VieNeu Nano preview ONNX CPU for 1A | Low available RAM, 4 GiB VRAM; 269 MiB preset bundle; no Torch needed | Technical selection; production voice approval pending |
| 0005 | Pin model commit, SDK 3.8.5 and preset JSON hash | Model card has inconsistent voice counts/defaults/cloning statements | Implemented; actual installed preset asset is authoritative |
| 0006 | Isolated engine subprocess, offline inference, 180 s timeout, single local lock | Dependency separation and prompt memory release | Implemented; cold load per request is accepted overhead |
| 0007 | Explicit reviewed allowlist downloads; SHA-256/size/storage checks | No large snapshot or checkpoint code execution | Implemented; unknown metadata fails review |
| 0008 | Job history and cache before full segment workflow | Small functioning slice; no claim of resume/approval until implemented | Implemented; request recovery added in Phase 1B (ADR 0012) |
| 0009 | Execution success is separate from content/rights approval | Basic signal checks cannot prove spoken content or suitability | Human review required in all generated manifests |
| 0010 | Use uv for environment creation; pip fallback and frozen dependencies | uv's artifact downloads hit DNS errors on this execution environment | Implemented fallback; no global dependency changes |

Owner decisions to settle before production expansion:

- Listen to the sample and select preferred preset/style per channel; decide acceptable preview quality.
- Ratify baseline contracts and the Phase 1B/3 acceptance tests before widening the implementation.
- Choose a distribution license for original application code if it will be shared.
- Approve rights/consent for any future uploaded reference voices or datasets; this bootstrap uses only
  bundled presets under the upstream's published license/consent assertions.
- Choose any remote provider and spending ceiling in a later phase. No credentials, quota workarounds,
  billing changes or paid fallback have been configured.

Rejected for current scope: multi-tenancy, billing, Kubernetes, Redis, remote GPU execution, training,
bulk candidate downloads and interpreting a weights-only file as a full-state checkpoint.

Phase 1B requested by the owner is documented in [ADR 0011?0014](PHASE1B_DESIGN.md): model health/Range resume, schema v2 and explicit request recovery, diagnostic warm measurements and reproducible hash-locked Windows environments. Engine/provider boundaries and production subprocess lifecycle are preserved.
# Phase 2 extension

Owner-authorized library, multi-engine and comparison decisions are recorded in
[ADRs 0015–0017](PHASE2_DECISIONS.md). The modular monolith, SQLite, local worker/resource gates and
explicit identity/no-fallback contracts are preserved.

Phase 3 production, pronunciation, profile snapshots and safe-boundary cancellation:
[ADRs 0018–0019](PHASE3_DECISIONS.md). Existing generation registry/schema and engine/provider contracts stay compatible.
# ADR 0020 — Web interface (2026-11-29)

Owner approved the React/TypeScript presentation redesign. Static Vite build served by the local
FastAPI monolith; SQLite workspace v2 adds drafts and durable UI tasks with migration backup.
Registry/engine/provider/artifact contracts are preserved. See [decision and recovery details](WEB_UI_DESIGN.md).

# ADR 0022 — Opt-in voice quality experiments (2026-11-29)

Versioned pause/segmentation/sampling, additive pronunciation metadata and local/manual text intelligence,
with controlled studies on cloned productions. Defaults and old artifacts remain compatible; no worker
lifecycle or remote provider change. See [decision](VOICE_QUALITY_DESIGN.md),
[execution report](VOICE_QUALITY_SPRINT_01.md) and [provider survey](QUALITY_PROVIDER_SURVEY.md).

# ADR 0023 — Dotenv, credentials and Gemini text intelligence (2026-11-29)

Owner authorized backend dotenv autoload and free-tier Gemini testing with non-sensitive synthetic text.
OS settings win; credentials remain private; provider presence/authentication/readiness are distinct.
No implicit network call or remote GPU dispatch. Gemini uses one fixed key/model, local quotas, strict
JSON validation, cache and existing pronunciation approval. See [design](ENV_GEMINI_DESIGN.md) and
[execution evidence](ENV_GEMINI_REPORT.md).

# ADR 0024 — Voice Director Lite (2026-11-29)

Owner-authorized context plans, truthful capability realization, append-only listening feedback and
manual-host batch research reuse the existing monolith/SQLite/job and credential contracts.
Source-bound opt-in plans do not imply emotion control. No remote provider or resident production worker.
See [design](VOICE_DIRECTOR_DESIGN.md), [capability research](TTS_CAPABILITY_MATRIX.md),
[GPU readiness](GPU_READINESS.md) and [report](STORYTELLING_PROSODY_REPORT.md).

# ADR 0025 — Production-bound manual GPU transport (2026-11-30)

Phase 3B explicitly authorizes portable execution preparation. Existing SQLite/Registry/finalization,
segment versions and Quality Lab remain the production pipeline. A backend change creates a new cohort
with pinned safetensors/runtime/codec identity. Local preparation/import does not authorize remote upload,
execution, billing or provider READY. No microservice, paid dispatch or resident production worker.
See [contract/recovery and disabled Modal design](REMOTE_EXECUTION.md),
[manual Kaggle runner](GPU_RUNNER_GUIDE.md) and [execution evidence](PHASE3B_REPORT.md).


# ADR 0026 — One explicitly authorized free/private Kaggle session (2026-11-30)

The Owner authorizes the exact two-item authored smoke, pinned setup and one private free GPU session.
Durable pre-submit reservation, version/source-bound collection, CUDA proof and native audio import are
required. This supersedes ADR 0025's no-dispatch limit only for that one request. No implicit network,
production story upload, paid fallback, second session or push/merge. Imported results reuse existing
SQLite/production/Quality Lab. Recovery during import scopes to its own jobs; global startup policy is
unchanged. See [authorization and safeguards](KAGGLE_LIVE_EXECUTION.md),
[actual execution](PHASE3B_REPORT.md) and [operator guide](GPU_RUNNER_GUIDE.md).


ADR 0037 (2026-12-01): Owner selected VieNeu Turbo and authorized a custom voice/corpus foundation,
with Qwen archived/not selected and VoxCPM2 deferred. Extend the existing registry/tasks/production/
Quality Lab, preserve presets/raw/history, require explicit rights and listening approval, freeze corpus
versions and keep training deferred. See [ADR 0037](CUSTOM_VOICE_PHASE4A_DESIGN.md).


ADR 0038 (2026-12-01): versioned CPU enrollment, explicit default/production approval, one-load preview batches and engine-independent corpus readiness. Guard/rights boundaries remain; see [ADR 0038](CUSTOM_VOICE_ENROLLMENT.md) and [report](CUSTOM_VOICE_PHASE4A1_REPORT.md).


ADR 0039 (2026-12-01): extend the existing corpus/library with bounded dedup import, editable silence segments, immutable recuts, reviewed portable datasets and controlled local Turbo studies. Keep manual transcripts, Owner-only promotion, resource/safe-loader guards, STT/remote/training boundaries. See [design](CORPUS_PHASE4B_DESIGN.md) and [report](CORPUS_PHASE4B_REPORT.vi.md).

ADR 0040 (2026-12-01): pinned local CPU INT8 corpus STT with review-safe candidates, durable partial
receipts/cache, separate storage-only consent, official training-readiness checks and retained native Turbo
long-form listening artifacts. Existing guards, baseline and Owner approvals remain. See
[design](SPEECH_PHASE4C_DESIGN.md) and [execution report](SPEECH_PHASE4C_REPORT.vi.md).
ADR 0041 (2026-12-02): diagnose retained raw vs assembled PCM, isolate short pause A/B, add opt-in
semantic timing/paragraph-first slices, advisory read-only ASR/acoustic signals and checksum/segment-bound
listening marks in the existing Lab. No defaults, audio history or production approvals change. See
[Narration repair design](NARRATION_REPAIR_DESIGN.md) and [execution report](NARRATION_REPAIR_REPORT.vi.md).
ADR 0042 (2026-12-02): complete retained Turbo repair pieces, one-factor same-text candidate trials,
explicit Owner-gated native segment selection/rollback and timestamp/SRT re-export through the existing
Lab/tasks/Workspace. No automatic winner, default pause change or V2. See
[design](SPEECH_REPAIR_PHASE4C2_DESIGN.md) and [execution report](SPEECH_REPAIR_PHASE4C2_REPORT.vi.md).

ADR 0043 (2026-12-02): Owner-approved additional 4 GiB Phase 4 working budget, hash-bound historical ledgers, finite ceiling and >=10 GiB disk reserve. No automatic activation/renewal or cleanup. See [storage grant](PHASE4_STORAGE_GRANT.md).
