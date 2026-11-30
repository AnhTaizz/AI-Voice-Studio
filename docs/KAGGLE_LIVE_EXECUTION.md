# ADR 0026 — Explicit one-session Kaggle live smoke

2026-11-30. Owner authorizes one private, free GPU session for the prepared two-item authored Ngọc Huyền
smoke `181970e3460dbe2ef526f3547cbab2ba`, including required reviewed runner/runtime/public assets.
Production stories and the other prepared studies are not authorized for upload. No paid fallback,
Modal, fine-tuning, new voice model, Git push or merge. ADR 0025's no-dispatch boundary is superseded only
for this exact authorization; ordinary startup/credential detection still performs no network operation.

Kaggle CLI 2.2.5 / SDK 0.1.38 run in a separate hash-locked local environment. The backend's existing
dotenv loader selects credentials with OS precedence; only Kaggle token/username reach the local SDK
child. Explicit token introspection binds username; no credential fallback, config dump or secret in API
responses/logs/notebook/manifest. The private notebook embeds a reviewed source archive and two authored
segments, not local environments, databases, `.env`, Gemini keys or private models.

An OS lease and durable SQLite reservation precede the sole save-kernel call. Double submit/restart or an
ambiguous acknowledgement cannot dispatch again. The current account must have pay-to-scale disabled
and sufficient minimum/free quota; session timeout 1,800 s, setup 1,200 s, inference 300 s, outer child
1,650 s. No automatic retry/session replacement. A remote failure retains diagnostics and requires review.

Kaggle's current base is Python 3.13. Bootstrap downloads only the reviewed Python 3.11.18 standalone
release 20261124 (49,288,374 bytes; SHA in config/kaggle-bootstrap.json), verifies it and creates an isolated
temporary environment. Full hash-locked wheels install with `--no-deps` to preserve the reviewed upstream
NCCL override rather than silently re-resolving it. All runtime/model pins and resource guards remain.
Environment/model/code remain under `/tmp`; only smoke artifacts/diagnostics enter notebook output.

Version-pinned status/source/privacy are verified via the authenticated provider API. Downloads use a
checksummed output manifest, bounded filenames/total bytes, atomic publication and Range resume; corrupt
partials are retained separately. Retry download/import never regenerates completed GPU audio.
Existing production import/QC/claim/version/export are reused; a single GPU smoke entry uses Quality Lab.

Readiness requires matching uploaded code, a private acknowledged notebook version, CUDA-only model
parameters, actual utilization/VRAM telemetry, validated audio and successful full local import. Manual
unattested ZIP import still cannot promote READY. Authentication, historical GPU evidence, free quota and
human Voice Quality Approval remain distinct. Owner feedback/approval is never fabricated.

Primary references: [Kaggle authentication](https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md),
[kernel API/timeout](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md),
[current image](https://github.com/Kaggle/docker-python/blob/main/Dockerfile.tmpl).

Post-live compatibility/recovery findings: normalize provider `/code/owner/slug` acknowledgements to the
canonical SDK slug, retain `v1` API labels, and recover only the importing transfer's jobs. A failed explicit
reauthentication invalidates the current success flag. Global startup recovery and immutable execution
fingerprints are unchanged. One private Tesla T4 session actually completed and imported; no authorization
remains. See PHASE3B_REPORT.md for measurements and Owner listening links.
