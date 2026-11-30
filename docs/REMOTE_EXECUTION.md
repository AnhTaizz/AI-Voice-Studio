# ADR 0025 — production-bound manual GPU execution (2026-11-30)

Phase 3B preserves the quality branch checkpoint `eb63428` on `compute/phase3b`. No publication or
remote dispatch is authorized. Kaggle manual notebooks are the first transport. Modal/Colab remain
design-only; credentials do not authorize a session, upload or spending.

One versioned execution envelope binds production/segment/job IDs, original/spoken hashes, immutable
model/voice/reference, resolved direction/parameters, backend/runtime/artifact fingerprints and a cohort.
The existing SynthesisRequest, Registry claim tokens, ProductionService atomic finalization, Workspace
segment versions and export/QC are reused. Remote transport state uses the existing additive SQLite table.
No queue service, separate remote production database or alternative artifact truth is introduced.

Local legacy cache identity remains unchanged. Explicit execution identity enters remote cache identity;
switching backend creates a fresh cohort/project and full baseline. CPU and GPU audio are never silently
mixed. GPU uses the same Turbo source revision/presets but a separately pinned safetensors checkpoint,
with compatibility described as unverified acoustic equivalence until listening/real comparison.

Transfers are prepared locally. No command uploads or dispatches automatically. Results are bounded ZIP
bundles with a request hash and per-item checksums. Validate the entire supplied subset before publishing;
refuse paths/symlinks/duplicates, schema/identity/runtime mismatch, unexpected items, invalid WAV or metrics.
Import holds production/job locks, uses the existing three-attempt claims and receipts/finalizer, and is
idempotent after crash or duplicate completion. Previous audio/ratings/dictionaries are preserved.

GPU research uses pinned SDK model definitions and safetensors loaded locally, the `tokenizers` JSON
reader and the already reviewed ONNX CPU codec. It never invokes the upstream unsafe constructor,
pickle or `trust_remote_code`. Backend is explicitly hybrid CUDA backbone/acoustic + CPU codec, batch
size one with sequential model reuse. It is EXPERIMENTAL until real GPU evidence, not a performance claim.
No fallback to CPU under a GPU label. Runtime versions, SDK source hashes, weights and codec are checked.

Model installation/download and Linux wheel preparation are separate explicit manual actions on the
chosen host; the runner performs neither. GPU host RAM/VRAM/disk, timeout and per-item retry budgets are
enforced. A missing reviewed environment/artifact fails before inference. Notebook interruption resumes
only committed item receipts; an orphan WAV is retained and refused. Human voice approval stays separate.

Gemini's local limits become configurable with the prior 1/minute, 5/rolling24h defaults. Changes are
explicit backend policy, preserve all ledger events and display local capacity separately from unknown
provider quota. No additional Gemini generation is authorized by this ADR alone.

## Contract and recovery details

`remote_contract.py` is the portable v1 validator; `remote_service.py` binds transport to existing production.
The optional SynthesisRequest `execution` envelope contains version/backend/runtime/artifact/cohort hashes.
Absent local envelopes are omitted on persistence, preserving old local readers and cache keys. GPU jobs
require the updated runtime; older running UI sessions must not edit/resume these new cohorts.

The input includes immutable production/segment/job IDs, model/voice identities, original and spoken text
hashes, full request/effective parameters, resolved direction/dictionary binding and resource policy.
Per-item canonical SHA includes all these fields. Input archive SHA is the sorted-key UTF-8 JSON identity,
not a hash of ZIP timestamps or arbitrary JSON formatting. A local prepare key is idempotent; edits to a
prepared source require a fresh explicit cohort. Legacy studies recover identity from an existing frozen
production snapshot, never an invented current checkpoint. Missing or incompatible identity refuses resume.

Remote reservations start PENDING; existing production startup recovery can mark unclaimed jobs
INTERRUPTED with zero attempts. Transfers remain `prepared_local`, waiting for an explicit validated import;
neither state implies remote execution or automatic retry. A notebook is never represented as a living
local worker. Import holds an OS lease, prevalidates the entire supplied subset, stages output locally and
uses existing atomic finalization/claim tokens/Workspace commit. On restart a lease-free stale import is
INTERRUPTED; a live importer is preserved. Re-import reconciles final WAV/receipt/manifest before spending
an attempt. Existing raw audio with a different hash is refused; completion is artifact-derived.

Result ZIP is bounded to 256 MiB, 80 items, 64 MiB/member and compression ratio 500. Paths, duplicate
members, symlinks, encryption, nonfinite metrics, foreign identities and extra metadata are refused.
All returned audio is checked for native rate, PCM16 mono, positive duration, non-silence and checksum.
Imported telemetry is marked `owner_imported_gpu_bundle`, not independently authenticated GPU evidence.
Provider promotion remains manual after a real observed run; a self-reported `gpu_used` flag is insufficient.

Runner saves runtime, item receipts and state in one output directory. Completed pairs are validated and
reused; no automatic retries, at most three explicit attempts/item. A WAV without a receipt is retained and
refused. `--pack-only` packages a completed subset without loading the model. The process may be killed by
the notebook's outer timeout; item-boundary runner timeout alone is not a hard interrupt of native code.

New GPU study IDs preserve CPU study text/dictionary and frozen config. A/B raw reuse stays inside the GPU
cohort; no CPU artifact is labeled GPU. Study reconciliation uses existing exports and structured feedback.
Sequential batch size one shares residency; it does not claim vectorized/multi-GPU batch throughput.
See [manual commands, environment pins and benchmark procedure](GPU_RUNNER_GUIDE.md).

## Modal adapter design, disabled

Modal would consume the same request and return the same bundle, behind an explicit per-dispatch approval
receipt binding request SHA, account, GPU class, maximum spend, expiry and timeout. Its budget reservation
must be atomic and include model/session/transfer overhead; no dispatch without a verified price and cap.
Concurrency starts at one; no automatic retries, scaling or paid fallback. A read-only model cache is keyed
by artifact fingerprint, checked every session. Persistent per-transfer outputs/receipts must be committed
before returning, retained for resume, and downloaded/verified before any approved cleanup. The function
must release model/CUDA memory on exit and expire idle containers. Cleanup must never erase the sole audio.

No Modal SDK, image, deployment, secret injection or function invocation was added. Current official
[GPU documentation](https://modal.com/docs/guide/gpu) requires a valid payment method; free entitlement
and a safe hard spending ceiling are not established here. Modal stays NOT_READY. Colab is not implemented.

## Local optimization decisions

Production retains one guarded subprocess per job/segment; returning frees its model residency. This makes
model startup repeat across a long project. The manual CPU batch and GPU runner load once per invocation,
commit per item and close on exit. A future persistent production worker needs explicit lifecycle/idle TTL,
single global lease, health/PID-birth checks, bounded queue, memory growth measurement and crash-safe job
ownership. Do not introduce it silently into the Owner's running sessions.

Metadata at the same Turbo revision exposes `onnx_int8/`, 165,496,148 bytes excluding the shared codec.
It is a new artifact/backend identity; disk size does not prove RAM savings, speed or acoustic equivalence.
No INT8 weights were downloaded and the current FP32 baseline was not replaced. Local RTX 3050 Laptop
has 4,096 MiB VRAM; a free-memory snapshot is not a successful CUDA load. Its 4 GiB host-RAM GPU guard,
dependency compatibility, peak KV/codec memory and quality still need measurement in a separate cohort.
References: [pinned Turbo repository](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/tree/61b85e3d937fbbacb387714180e8182823512523),
[reviewed SDK source](https://github.com/pnnbao97/VieNeu-TTS/tree/2e3532fd65c00fc1862cf8ba89f309899453b4f7).
