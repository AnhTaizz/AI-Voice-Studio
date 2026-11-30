# ADR 0023 — Environment and text intelligence credentials, 2026-11-29

Owner authorized dotenv autoload and a Gemini free-tier synthetic smoke. Owner explicitly confirmed Free
tier and declined further account-quota checks. That is an Owner attestation, not a programmatic billing
verification. Real scripts still require separate authorization; no remote GPU/CLI execution is enabled.

## Startup and credential boundary

- Explicit OS values, including empty values, win over dotenv. Backend reads UTF-8/BOM dotenv without
  executing commands or expanding `$()`/`${...}`. Malformed optional lines produce codes/line numbers,
  never values. Missing optional provider configuration does not prevent application startup.
- `Settings.from_env()` loads once per process naturally through set-if-absent semantics. Default path
  is the source repo's `.env`; an isolated worktree may use the main checkout's file through Git's
  `commondir`. `AVS_ENV_FILE` selects an explicit path; `AVS_DOTENV=0` disables loading for fixtures.
  File changes require a backend restart; there is no credential polling or silent switching.
- PowerShell launchers read only AVS path/port settings before locating Python, preserve OS overrides,
  then Python privately loads provider credentials. Explicit launcher arguments override paths/port.
  Shared environments/assets remain where they are; no install or model download is required.
- Reuse `GEMINI_API_KEY`/`GOOGLE_API_KEY`, or the lowest numbered `GEMINI_API_KEY_n` when canonical names
  are absent. `AVS_GEMINI_KEY_ENV` explicitly selects a different variable. One selected key is used;
  a failure never selects the next key. There is no key pool, quota rotation or paid fallback.
- Gemini key objects have private repr; API DTOs whitelist status fields only. Credentials are removed
  from TTS worker environments. Text validation rejects an accidental credential echo before job
  persistence or provider transfer. Provider exceptions do not serialize headers, response bodies or URLs
  with key query parameters. The HTTPS host is fixed, certificate verification is standard, redirects are
  refused and API keys are passed only in backend headers.
- Vite environment auto-exposure is disabled (`envPrefix: []`). No credential form, value, key hash,
  dotenv content or raw configuration object is exposed through React/API/status/job artifacts.
  `.env`, `.env.*` stay ignored; only `.env.example` is tracked, containing placeholders.

## Configured / Authenticated / Ready

Configured means a credential/config source is present. Authenticated is unknown until an explicit
verification succeeds; mere key/file presence is insufficient. Gemini Ready additionally requires
successful validated live output and an unexpired free-model policy. State is process-local and clears
when the credential/model changes or backend restarts. Local/manual require no authentication.
CLI installation/credential-file presence is observed without executing it; CLI/Kaggle/Modal remain not
Ready for dispatch. No API call, credential validation or GPU job runs on startup or Settings GET.

## Gemini integration

The replaceable `TextProvider` protocol separates Local, Manual JSON, Gemini and unavailable CLI from
speech engines/compute. Gemini uses reviewed exact model IDs, fixed HTTPS REST and structured JSON;
no tools, grounding, code execution, automatic retry, model substitution or SDK install.
Metadata GET verifies the selected model supports generation before any inference.

The Owner-confirmed non-secret policy is stored in `provider_policy:gemini`, independently of credentials.
Current synthetic policy selects `gemini-3.5-flash-lite`, published with free input/output and observed
in the explicit models metadata response. The app caps inference at 1/minute and 5/rolling 24 hours
across all keys/projects; these are conservative application limits, **not measured account quotas**.
Unknown actual quota is handled by refusal on 429, without changing keys/models. Verified environment
quota settings can further restrict the app. Pricing review and policy dates expire after seven days.

Only the exact built-in non-sensitive sample is allowed while real-script authorization is absent;
an incoming `is_sample` flag cannot bypass that check. Real-script enablement is a separate explicit
backend configuration decision. Full scripts, credentials and prompts are never written to metrics.

The serving wire schema uses `generationConfig.responseFormat.text` with `APPLICATION_JSON` and a
simple typed schema. Array/string length constraints remain strict locally; encoding all nested array
bounds in Google's serving schema caused HTTP 400 state-explosion errors during development. No schema
error caused a key/model switch or automatic retry. The local development cap was revised manually while
preserving every prior request in the ledger; final cap is five, not a claim about Google quota.

Structured builder v2 validates exact object keys/types/bounds/enums, language/candidates, original source
membership, unique literal anchors and non-overlapping classification spans. The server computes Unicode
codepoint positions rather than trusting model offsets. It proposes names/native readings, TTS variants,
number/abbreviation/symbol readings, dialogue/thought/narration and boundaries. Language/native readings
remain unverified hypotheses. Normalizations are pronunciation candidates; none rewrite the script.

Compatible approved dictionary rules are reused and masked before transfer; approved readings never
enter the prompt. Scoped, compatible knowledge from previous responses is reused without resending those
names. Exact request cache, per-name knowledge/provenance and cross-process request locks prevent
duplicate requests. Only explicit Owner actions save/approve Lab entries; no approved entry is overwritten.
JSON import/export uses the same validation boundary. Quota/schema/network errors retain data and offer
Local/JSON; they do not silently retry or alter text. Usage receipts contain only model ID, operation,
request/token counts, latency, cache hit and schema validity. Existing SQLite schema versions remain intact.

Primary references checked 2026-11-29:

- [Pricing/free tier](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite).
- [Quota scope and active account limits](https://ai.google.dev/gemini-api/docs/rate-limits).
- [API keys](https://ai.google.dev/gemini-api/docs/api-key), [model metadata](https://ai.google.dev/api/models).
- [Generation API/usage/schema](https://ai.google.dev/api/generate-content),
  [structured output](https://ai.google.dev/gemini-api/docs/structured-output).
- [Terms and free-tier data treatment](https://ai.google.dev/gemini-api/terms).

The API does not prove billing tier from an API key. No claim of independently verified account quota,
zero future billing under an altered account, provider pronunciation accuracy or voice quality is made.
Engineering PASS for Gemini requires the separate live smoke evidence in ENV_GEMINI_REPORT.md.
