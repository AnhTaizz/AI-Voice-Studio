# Phase 2 decisions (owner-requested extension)

## ADR 0015 — Library and Owner evidence, SQLite v3

Phase 2A adds a library facade to the existing registry/production service, not another generation core.
Schema v3 preserves v1/v2 jobs and adds append-only Owner review history, fingerprinted preview references
and engine validation evidence. Voice IDs and model/reference revisions remain immutable. Favorites remain
mutable library metadata and do not invalidate audio cache. Review form inputs start blank; every stored
review requires five explicitly entered integer ratings 1–5. Sorting uses only the latest Owner-entered
review; no score or genre/style assessment is inferred from upstream labels or waveform metrics.

Preview identity is the production request fingerprint (text/language/model/runtime/voice/parameters/format).
Existing valid jobs can be indexed without generating/copying their WAV. Missing/corrupt previews are not
reused. A per-preview OS lock prevents accidental duplicate requests. Listening ratings and commercial-rights
clearance are separate: saving scores never grants commercial voice permission.

The Gradio library shows model file health and provenance; engine READY in Phase 2B additionally requires
an actual successful WAV. Engine/provider protocols and atomic job/recovery behavior remain shared.
# ADR 0016 — Multi-engine extension within the existing monolith

Status: implemented under the Owner's Phase 2 authorization. No provider/architecture replacement.

The existing model manager supports reviewed nested ONNX paths and per-file source/revision pins,
allowing Turbo's decoder to come from a second immutable repository. It rejects absolute/traversal paths,
verifies size/SHA-256 and preserves interrupted-download handling. Nano's immutable legacy identity,
capabilities and cache key remain unchanged. Additional models are registered explicitly.

One isolated-worker driver owns process monitoring, parent-death cleanup, timeouts and telemetry for all
three adapters. Turbo reuses installed SDK 3.8.5's ONNX engine, phonemizer and join functions with a local
decoder; Piper 1.8.0 uses a separate exact, hash-locked seven-package environment. No repository Python
from Hugging Face is executed and workers have offline flags. No seed/speed controls are passed to Turbo;
Piper accepts speed via reciprocal length_scale and rejects seed. Output remains native PCM16 mono:
Nano 24 kHz, Turbo 48 kHz, Piper 22.05 kHz. There is no voice/model/provider fallback.

File health READY means a complete verified bundle. Engine READY additionally needs an actual structurally
valid WAV with matching runtime/dependency/preset/config fingerprint and a still-valid production receipt.
Discovery alone cannot validate inference. Tests cannot mark an engine READY with a fixture or mock.

CPU guards: Nano's established 768 MiB unchanged; Piper 512 MiB; Turbo 2048 MiB is a conservative
engineering admission allowance, not a published or measured upstream minimum. A resource block remains
visible with exact available/required bytes. It is not evidence of an engine defect or successful smoke.
No lowering of guards or remote execution is authorized by this ADR.

# ADR 0017 — Bounded comparisons and resource accounting

Status: implemented under the Owner's Phase 2 authorization.

Comparison uses 1–5 distinct explicit Voice IDs and one unchanged Unicode text. Every engine validates
its own parameters before work begins. It runs requests sequentially through ProductionService and the
shared local OS lock. A valid preview is reused; exported source inference metrics and reuse flags remain
distinct from comparison wall time. A blocked voice retains its identity and error; no replacement voice.

The eight-category corpus and explicit five-voice engineering selection are versioned under config/.
The configured runner validates all cases before generation; cached audio is reused on rerun. This
selection is not an Owner quality ranking. CSV and JSON exports keep unrated scores blank/null.
Five integer scores require explicit Owner input. Ratings append to history and never grant commercial
voice rights or technical content approval. Favorites do not invalidate synthesis caches.

An external phase2-budget ledger records baseline logical assets bytes. All model installs, generations
and environment bootstrap also enforce <=5 GiB growth, the existing 25 GiB total and 10 GiB free reserve.
Existing assets are not removed. Logical environment size counts hardlinked files conservatively.

