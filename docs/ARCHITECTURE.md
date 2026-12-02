# Architecture — modular monolith

Voice Studio is an independent child of the AI-Content-Studio development workspace. Each future sibling
project has its own Git/dependencies; this refactor introduces no cross-project runtime or shared hub.
Source is exposed through a workspace junction to the sole physical repository; shared assets stay outside
the repo. [ADR 0021](REPOSITORY_LAYOUT.md) records the layout and archived staging boundary.

```mermaid
flowchart LR
  UI[React web / Gradio legacy / CLI] --> P[Voice Production]
  UI --> HTTP[Local FastAPI presentation adapter]
  HTTP --> SQ[SQLite drafts and durable UI tasks]
  HTTP --> P
  P --> R[SQLite Registry and Jobs]
  P --> C[Compute Provider contract]
  C --> L[Local executor and OS lock]
  L --> E[TTS Engine contract]
  E --> M[Mock test tone]
  E --> V[Nano / Turbo / Piper adapters]
  V --> W[Shared isolated worker driver / ONNX CPU]
  UI --> VL[Voice Library and Comparison]
  VL --> P
  VL --> R
  P --> A[Artifact storage and audio cache]
  P --> Q[Basic audio QC]
  MM[Model Manager] --> S[External reviewed model bundle]
  W --> S
```

| Module | Owns | Boundary / current state |
|---|---|---|
| Voice Registry | Speaker identity, style, reference, version, favorites, append-only Owner reviews | SQLite v3; no implicit identity changes or inferred listening scores |
| Model Manager | Model metadata, pinned files, hashes, storage preflight | Explicit allowlist install; no model auto-download |
| Engine Manager | Resolve engine ID and lifecycle, actual readiness proof | Small in-process map; shared isolated driver; worker exits after each request |
| Compute Router | Validate provider/device and explicit policy | Small local-provider map; no automatic fallback |
| Job Manager | Durable request/status/result/error | SQLite pending→running→succeeded/failed; startup reconciliation; bounded explicit request retry/resume |
| Voice Production | Workspace orchestrates segment requests using the existing core | SQLite project snapshots, incremental generation/recovery, immutable export versions |
| Audio Processing | WAV inspection; later concat/resample/loudness/FFmpeg | Native PCM16 mono: Nano 24 kHz, Turbo 48 kHz, Piper 22.05 kHz; no automatic resampling |
| Audio Quality Control | Findings and review state | Structure/peak/RMS/clipping only; human review required |
| Artifact Storage | External immutable job directories and cache | UTF-8 JSON/text, SHA-256 audio; atomic JSON publication |
| Training Pipeline | Dataset lineage, checkpoint states, resume/rollback | Designed in contracts, deferred |
| Benchmark | Reproducible corpus/config/environment/results | Methodology now, one technical sample is not quality ranking |
| Voice Director | Contextual intended plans, explicit supported realization and structured Owner feedback | Opt-in Quality Lab extension, existing Gemini/local/manual and SQLite; no new service |
| UI and CLI | Input/output adapters only | React static frontend + local FastAPI, Gradio legacy and argparse; same ProductionService |

Logical modules do not require one package per noun. Related responsibilities share small files until
there is real complexity. SQLite replaces a queue server for this phase; no Redis, Kubernetes or microservices.

Compute and engine are independent: a provider receives a resolved engine, model, voice and request.
It may change execution location only when the same immutable artifacts and capabilities are supported.
An engine never chooses paid compute. All installed adapters expose only CPU and local execution;
adding another provider requires its own transport and verification, not a new voice identity.

External layout under `AVS_ASSETS_DIR`: `models/`, `envs/app/`, `envs/vieneu/`, `envs/piper/`, `tools/`, `cache/`,
`state/registry.sqlite3`, `outputs/<job_id>/`, `locks/`, `evidence/`. Paths never enter application logic as
drive literals. One OS file lock serializes local inference and model installation across app processes.
The subprocess has a 180-second timeout and offline HF flags; it imports a pinned SDK, verifies its voice
asset hash and reads only a validated ONNX bundle. No HF model Python code is loaded.

Risk review: low available RAM favors Nano CPU; preview quality requires listening. Model-card inconsistencies
require SDK/preset fingerprints, not unpinned defaults. The 25 GiB envelope rules out blindly following large
candidate installs. Durable jobs now reconcile completed receipts and explicitly retry interrupted whole requests; full segment approval/resume remains deferred. Cached generation
does not approve audio. Process recovery for whole requests is implemented in Phase 1B. Full segment concurrency and cache retention remain later work.

Phase 1B reliability details, migration and diagnostic benchmark boundaries: [PHASE1B_DESIGN.md](PHASE1B_DESIGN.md).
Phase 2 extensions and readiness/resource distinctions: [PHASE2_DECISIONS.md](PHASE2_DECISIONS.md).
VoiceLibrary reuses validated ProductionService jobs; Comparison runs at most five explicit identities
sequentially, shares one text, and exports original generation metrics with cache/reuse provenance.

Phase 3 `Workspace` owns a separate `state/production.sqlite3` (project/dictionary/profile payloads;
schema 2 also stores web drafts and durable presentation tasks, with a backup before migration).
It calls the existing ProductionService per segment; no engine/provider implementation is copied. Production
OS leases serialize edits/generation/export, while durable cancel flags remain writable during generation.
Job IDs persist before dispatch so startup can reconcile receipts after interruption. Native PCM assembly
publishes versioned exports by directory rename, preserving all segment jobs and previous bundles. Browser
requests are adapters to this domain; no remote transport or new application service is introduced.

ADR 0020 adds the Owner-approved React/TypeScript presentation layer. Vite builds static assets;
FastAPI serves them and `/api/v1` within the same local process. A single executor runs durable UI tasks,
while existing OS locks/worker receipts remain authoritative. IndexedDB recovery and optimistic revisions
protect drafts. Gradio stays at `/legacy`; `ui --legacy` preserves the standalone API. See
[WEB_UI_DESIGN.md](WEB_UI_DESIGN.md). No separate Node runtime service or queue server is required.


## Phase 4A - Custom reference and corpus (ADR 0037)

The existing Voice Registry gains an additive `voice_assets` table for mutable speaker profiles;
immutable `Voice` records still own synthesis identity. A profile groups one speaker, raw audio,
references, manual corpus and dataset snapshots under `AVS_ASSETS_DIR/voices/<profile_id>/`.
No second registry/database/service is introduced. Registered reference voices use an explicit custom
adapter model ID over the same pinned Turbo base files, preserving all built-in IDs/cache history.
Metadata rename/archive does not rewrite original identity. The isolated worker accepts verified
numeric speaker embedding/reference-code JSON. Enrollment is hash-bound, offline, one-time per reference
version and serialized by existing locks. Preview uses existing tasks/ProductionService and needs
explicit matching Owner listening approval before production selection. Commercial/training permission
remains separate. QualityStudio uses its existing variants/projects/player for preset A and same-speaker
reference B/C. New static resources are part of the canonical repo, avoiding incomplete runtime bundles.
See CUSTOM_VOICE_PHASE4A_REPORT.md for actual tests, asset blockers and the Phase 4D training contract.
