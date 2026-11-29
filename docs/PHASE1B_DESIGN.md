# Phase 1B reliability decisions — authorized scope extension

The owner requested reliability/recovery/reproducibility/benchmark/discovery on 2026-11-28. This extends
the planned Phase 1B behavior within the existing modular monolith; TTSEngine and ComputeProvider
contracts, local/free policy and production subprocess lifecycle are unchanged.

## ADR 0011 — model health and resumable allowlist download

Health is derived from pinned revision receipt plus required filename/size/SHA-256, not merely directory
existence. NOT_INSTALLED / DOWNLOADING / READY / CORRUPTED / FAILED are exposed through model-status.
DOWNLOADING needs a live PID/birth-time identity and an OS install lease. Stale download state becomes
FAILED with retained partials. A partial is never consumed by inference. Valid files are skipped unchanged.
Incomplete `.part` plus matching URL/revision/hash metadata may resume with Range and optional If-Range.
206 must carry the exact reviewed Content-Range; 200 restarts the file. Final size and SHA-256 always win.
Interrupted partials remain outside Git; installation is explicit, serialized, and storage checked.

## ADR 0012 — SQLite v2, bounded explicit attempts and durable receipts

Schema v1 migrates in place to v2, retaining jobs/results and their existing succeeded/failed spelling.
`succeeded` means engineering completion, equivalent to COMPLETED in the request; it never means voice approval.
New jobs pin immutable request/cache identity; legacy identities are bound on explicit retry using immutable
registry IDs. Add `interrupted`, attempt count/limit, owner identity and claim token, attempt history and
discovery metadata. Per-job OS locks and atomic SQLite claims prevent concurrent execution of the same job.
Three total attempts maximum; automatic retry count remains zero. Retry/resume reruns the complete request,
not a hidden midpoint inside Nano. A successful job is idempotent and returns its existing validated artifact.

Each attempt writes a private WAV, validates its complete PCM frames, fsyncs, then writes a durable hash
receipt. Final WAV/JSON/text publication uses same-volume atomic replace before SQLite completion. Recovery
reconciles complete manifests or receipts without inference. Invalid previous audio is preserved in quarantine;
attempt audio is retained. Without valid evidence, a stale job becomes interrupted and needs explicit retry.
Completed artifacts are checked on startup, even when the engine runtime is unavailable. An active OS claim
is never stolen. Worker PID plus birth time and claim token identify orphan cleanup; the actual Windows
interpreter also watches the owning application handle and exits when the application dies.

This protects process interruption. It does not claim immunity to disk hardware failure, arbitrary manual
artifact edits, or universal filesystem power-loss semantics. Legacy 1A audio without a manifest/receipt is
retained but cannot be auto-approved as complete.

## ADR 0013 — warm measurements are a diagnostic session

Production still starts one isolated worker per request and releases its model on completion (ADR 0006).
Benchmark-only batch operation loads the same Nano once, measures repeated warm calls and a segmented
1–2 minute script, then exits. It takes the local resource lock; it is not a persistent engine service,
segment editor or new production workflow. Cold means a fresh worker, not a forcibly cleared OS disk cache.

## ADR 0014 — reproducible Windows dependency artifacts

Existing exact pins gain wheel SHA-256 for the measured Windows CPython 3.11 baseline. Both environments
are reconstructed offline from existing official-PyPI wheel cache, inspected against every pin, and the
new engine performs real inference. Bootstrap inspects installed versions first and skips the installer
when exact pins match; model install similarly skips valid files. No new model is downloaded.
Hashes reproduce reviewed bytes; they do not turn upstream training data or voice rights into an independent audit.

Discovery uses the pinned SDK preset asset/hash and compares actual names against the model manifest.
It records upstream gender/descriptions as attributed metadata. No quality/style assessment is inferred.
Previews use the same text/parameters and remain PENDING_OWNER_REVIEW.
