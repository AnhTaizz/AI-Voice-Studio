# Environment & Gemini Text Intelligence — 2026-11-29

**Engineering PASS:** dotenv/credential handling, offline regression, browser flows and a successful live
Gemini synthetic smoke. **Pronunciation/Voice Quality Approval remains with Owner.** No actual story was
sent externally; no remote GPU, CLI execution, paid fallback, new dependency/model, push or merge.

Implementation remains in `quality/voice-quality-sprint-01`, worktree
`E:\Projects\AI\AI-Content-Studio\.local\voice-studio\quality-sprint-01\repo`.
Preview: **http://127.0.0.1:7865/settings** and **http://127.0.0.1:7865/pronunciation/lab**.
Main source remains at `7c5af173`; the main/older app sessions are preserved.

## Configuration and credential handling

Owner's `.env` was initially empty on disk, then saved by Owner. Only variable names/presence were
inspected/displayed: `GEMINI_API_KEY_1` through `_7` and `_10` through `_22` (20 variables).
**Only `_1` was selected for live requests.** No other key was tested, pooled or selected after errors.
The Owner file remains at `E:\AI-Content-Studio\AI-Voice-Studio\.env`, unchanged by this implementation.

- Backend startup loads UTF-8/BOM dotenv, preserving OS values (including empty values). It never executes
  shell expressions or expands variable references. Optional malformed/missing provider configuration
  does not crash the app. Explicit `AVS_ENV_FILE` and disabled `AVS_DOTENV=0` modes are supported.
- An isolated worktree locates the main checkout's file through Git `commondir`; credentials are not
  copied into the worktree. PowerShell launchers import path/port settings only, then Python loads keys
  privately. Explicit launcher arguments and OS path overrides are preserved. No installation was needed.
- Canonical `GEMINI_API_KEY`/`GOOGLE_API_KEY`, one numbered key and `AVS_GEMINI_KEY_ENV` selection are
  supported. OS-sourced aliases have priority; explicit selector chooses one variable. No rotation exists.
- `.env`/`.env.*` are ignored; `.env.example` is the only tracked dotenv-named file and contains placeholders.
  The single reachable Git commit was scanned for actual configured credential values: **no findings**.
- Credential values never enter provider DTOs, React, logs, job manifests or evidence. Vite auto env
  exposure is disabled. Credential-like JSON content is rejected before API writes; TTS requests also
  reject accidental credential text. TTS subprocess environments remove provider credentials.
- Settings distinguishes **Configured** (present), **Authenticated** (explicit verified response) and
  **Ready** (successful validated output/current policy). Status GET/startup performs no live request.
  Readiness is process-local; a restart clears authentication/readiness evidence. Cached data remains
  available locally and does not by itself prove fresh authentication or remaining quota.
- Kaggle/Modal/CLI observe credential/config-file or executable presence only. Authentication stays
  **Not checked** and dispatch **Not ready**; those adapters remain disabled. Missing providers are safe.

## Free scope and actual live results

Owner explicitly confirmed **Free tier** and declined further account-quota checks. This is Owner
attestation; models metadata does not independently prove billing tier or remaining quota. Public pricing
lists free input/output for the selected model, and live metadata confirmed it supports `generateContent`.
No billing setup, account upgrade, alternative key, model substitution or paid fallback was attempted.
[Pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite),
[quota scope](https://ai.google.dev/gemini-api/docs/rate-limits),
[API terms](https://ai.google.dev/gemini-api/terms).

| Successful smoke | Measured result |
|---|---:|
| Model | `gemini-3.5-flash-lite` |
| Generation HTTP requests for that successful invocation | 1 |
| Input / output / total tokens | 228 / 310 / **538** |
| Provider call + decoding/validation latency | **4.319 s** |
| Structured output | Valid; 4 names, 2 normalization proposals |
| Repeated identical request | **Cache hit; 0 HTTP/inference requests; 0 new tokens** |
| Cache lookup latency | **0.0031 s** |
| Two complete API requests, including guarded persistence | 17.404 s wall time |
| Actual story transfer / dictionary approval | None / none |

The source is the fixed short sample in `intelligence_schema.SMOKE_TEXT`; a browser `is_sample` flag
cannot authorize arbitrary content. `AVS_GEMINI_ALLOW_REAL_SCRIPTS` remains false. Real story processing
requires separate Owner permission. The free policy/pricing review expires after seven days.

Development evidence also retains **four HTTP 400 refusals** before this successful request. They were
request/schema failures, never accepted pronunciation output; token usage was not returned and is not
invented as zero. Diagnosis identified Google's serving-schema state explosion from nested array bounds.
The final request uses the current `responseFormat.text` shape and a simple typed serving schema,
while backend validation retains all length/count/enum/source checks. The current API discovery document
was consulted without credentials. [Official discovery schema](https://generativelanguage.googleapis.com/$discovery/rest?version=v1beta).

The conservative local development allowance was manually revised while diagnosing these non-quota
HTTP 400 errors; all prior ledger entries were retained. Final application cap: **1 request/minute and
5 generation attempts/rolling 24 hours across all keys**, including the rejected attempts. It is an
application cap, not a measured Google quota. New uncached requests are now capped; the fixed sample
cache and Local/JSON remain usable. No hidden retry, ledger reset or key rotation occurred.

## Builder, knowledge and approval

`TextProvider` separates Local rules, Manual JSON v1/v2, Gemini and an unavailable CLI adapter from TTS
and compute. Gemini returns structured names/language/native reading/TTS candidates, number/abbreviation/
symbol readings, anchored utterance classifications and segment-boundary suggestions. The server verifies
exact source membership and computes Unicode positions itself; model-provided offsets are not trusted.

Compatible approved dictionary terms/readings are reused and masked before transfer. Unreviewed Gemini
knowledge is cached separately with model/context/provenance; only unknown terms are resubmitted.
The fixed synthetic sample shares a generic unapproved cache across voice choices; approving a reading
in Lab still binds the actual voice/model/revision/scope. Existing approved entries are never overwritten.
Cross-process cache locks and a shared transactional budget prevent duplicate requests or quota pooling.

Pronunciation Lab can preview, edit and explicitly approve candidates and normalization readings, then
preview/reapply only affected segments through the existing dictionary. Original scripts stay intact.
Boundary changes require selected diffs. Manual Builder v2 import/export uses the same validation boundary.
Quota/network/schema failures preserve data and expose **Tiếp tục bằng Local** without clearing the script.

The live model explicitly labeled dialogue and thought. The UI shows other source spans as **provisional
local narration**, visibly marked as not classified by the model. These are reviewable annotations,
not exhaustive semantic verification. Native readings, language guesses, pronunciation variants and
normalizations remain **UNREVIEWED**; no audio/voice-quality score is inferred from JSON validity.

## Validation and evidence

| Gate | Result |
|---|---|
| Final full offline regression | **143 passed, 5 deselected**, 277.45 s |
| Credential/Gemini targeted suite | 16 passed; covers precedence, single key, schema, no leaks, cache, scopes, quota and approved-data protection |
| API + credential regression | 26 passed |
| Isolated browser regressions | **9 passed**, including desktop/mobile states, explicit action, quota-to-Local and all prior flows |
| Real cached Gemini result in browser | **1 passed**; cache only, no extra inference; desktop/mobile screenshots |
| Installed Nano worker integration after environment filtering | **1 passed**, 2 deselected, 76.53 s; dummy credential sentinel only |
| Lint / Python format / frontend build | PASS |
| Credential scan | 20 configured values checked; no committed/source/bundle/log/artifact leak; `.env` ignored |

A first browser run encountered a transient Windows access-denied directory rename during mock A/B
assembly. The failed artifact was not marked complete. No generation/atomic behavior was changed;
rerunning the complete isolated set after the concurrent heavy checks finished gave all nine passes.
The failed log is retained rather than hidden.

Evidence root: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\quality-sprint-01\gemini`.
See `smoke-result.json`, `validated-synthetic-result.json`, `tokenizer-diagnostic.json`,
`final-diagnostic.json` (development failure), `security-audit.json` and `gates/` logs/screenshots.
Public receipts store model, request/token counts, latency, cache hit and validity only. Rejected synthetic
JSON may be quarantined only after credential filtering; no real script or raw HTTP headers/body is logged.

Existing audio/drafts/projects/ratings/dictionary remain subject to the original preservation audit;
final audit confirms **all 517 old WAV hashes/mtimes and original database rows unchanged**, SQLite `ok`.
Measured assets: **5,735,006,212 bytes**; E free: **31,864,766,464 bytes**; phase-3 growth:
**1,930,280,823 bytes**, below the existing 3 GiB cap. No prior production was edited by the Gemini test.
The separate Ngọc Huyền A/B and blocked A–E work
retain their original acceptance status. This extension establishes **Gemini Engineering PASS**,
not Owner pronunciation/voice approval or a production-script disclosure grant.
