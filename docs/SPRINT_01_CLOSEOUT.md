# Sprint 01 checkpoint — 2026-11-29

Review scope: the complete pending source/diff for quality studies, pronunciation, worker tracing,
dotenv/provider configuration and Gemini; current STATE, ROADMAP, CONTRACTS, architecture/ADRs and the
Sprint 01 / Environment Gemini reports. Historical phase reports remain historical evidence.
This checkpoint groups the already validated implementation; subsequent prosody work is separate.
Main deployment remains at `7c5af173`. No push or merge is authorized for this sprint.

## Security, schema, cache and quota audit

- Actual configured values checked privately: 20; committed/source/frontend/output/evidence leaks: zero.
  Only `.env.example` is tracked; `.env` is ignored and untouched. Keys are backend-only; worker
  environments are filtered. Missing optional credentials do not prevent startup.
- Live JSON is checked against strict local schema and original-source anchors before cache insertion.
  Simplified serving schema does not relax local validation. No imported/model approval is accepted.
- Cache identity includes original hash, prompt/model version, compatibility and known terms, with an OS
  lock. Approved dictionaries remain separate. Cache-hit integrity revalidation is an identified
  hardening item for the following sprint; SQLite integrity alone is not semantic schema validation.
- The shared SQLite ledger counts failed attempts and serializes reservations across keys/projects.
  There is no automatic retry, key rotation, paid fallback or remote compute dispatch.
- **Local development policy:** one generation attempt/minute, five/rolling 24 hours; all five previous
  attempts remain recorded. Four were HTTP400 schema refusals; the fifth succeeded. These caps were
  manually adjusted during schema diagnosis and are not Google's quota. No ledger reset is permitted.
- **Provider quota:** Owner attests Free tier; actual active RPM/TPM/RPD and remaining capacity are
  unknown. Google applies quotas per project, not per key; provider RPD resets at Pacific midnight,
  unlike the application's rolling window. A successful request/model-list response proves neither
  billing tier nor future capacity. See [official quota documentation](https://ai.google.dev/gemini-api/docs/rate-limits).
- Authentication/readiness is process-local and clears at restart. Reusing a cache does not authenticate
  a key. Fixed synthetic sample only; real scripts are not authorized for external transfer.

## Checkpoint evidence and limits

143 offline tests, nine isolated browser checks, one real cached-Gemini browser check and one real Nano
worker integration passed. Existing 517 WAV hashes/mtimes and old database records were preserved.
Successful Gemini smoke: 538 tokens, 4.319 seconds; repeat cache: zero HTTP/inference requests.
Exact old-audio A/B changes only added silence (264.17 → 260.17 seconds); no quality winner is inferred.
New Turbo A–E and sampling audio remain blocked by the unchanged 2 GiB available-RAM guard.
One transient Windows export rename refusal is retained in evidence; later complete browser run passed.

Engineering evidence is in [Sprint 01](VOICE_QUALITY_SPRINT_01.md) and
[Environment/Gemini](ENV_GEMINI_REPORT.md). **Voice Quality Approval: pending Owner listening.**
Do not promote the checkpoint's narrow PASS to validated emotional control, new Turbo generation,
long-form quality, GPU performance or production readiness.
