# Quality Sprint 01: text and GPU provider survey

Update 2026-11-29 after the original survey: Owner supplied dotenv credentials and authorized free-tier
Gemini synthetic tests. Gemini API now has successful live smoke/cache evidence; see
[current configuration/integration report](ENV_GEMINI_REPORT.md). The metadata inventory also contains
`gemini-4-hydrogen`; it was not selected or called, and no free entitlement is inferred for it. Earlier
Gemini-disabled/credential-not-inspected rows below describe the pre-authorization survey.

Checked 2026-11-29. Documentation capabilities do not establish this Owner's account entitlement,
remaining quota, privacy consent, or permission to send scripts. No live LLM request, login,
remote GPU session, payment method, installation, or model download was performed.

| Provider | Local evidence | Supported integration / constraints | Sprint status |
|---|---|---|---|
| Local dictionary/heuristics | Implemented in `text_intelligence.py` | Bounded batch, case/NFC dedup, JSON validation, cache, selected punctuation diff; pronunciation remains unverified until Owner approval | Enabled; disabled mode returns no suggestions |
| Manual JSON | Implemented React import/export | Same schema validator, names must occur in text, 1–5 candidates/name, no imported APPROVED flags, no lexical story changes | Enabled; no automatic external transfer |
| Gemini API | No credentials inspected | Actual model/region/tier must be configured explicitly; free and paid tiers differ in data treatment and limits | Disabled; needs explicit Owner authorization and account verification |
| Gemini CLI | `gemini` absent from PATH | Google account / Gemini API / Vertex authentication have different terms and quota; headless support is not account permission | Disabled; no assumed model or free entitlement |
| Gemini Hydrogen | `hydrogen` absent from PATH; exact product not identified | Cannot establish publisher, terms, model, supported automation or quota from the supplied name | Unverified; needs exact Owner product link/version |
| Codex CLI | Installed npm package `@openai/codex` 0.171.0; executable shim present | Official `codex exec --output-schema` supports JSON Schema; API-key usage follows API pricing; subscription limits depend on account | Disabled; no credential read or CLI inference |
| Claude Code | `C:\Users\nguye\.local\bin\claude.exe` present | Official noninteractive `-p`, JSON and JSON Schema output; model/auth/entitlement not inspected | Disabled; no inferred free usage or automatic permission |

Gemini's published CLI quota table varies by authentication and plan (e.g. Individual Code Assist
and API key free tier have different caps). Treat that as published guidance, never the account's
remaining balance. API free-tier content may be used to improve products; verify the applicable
terms before sharing private scripts. CLI code licenses do not grant free backend inference.
No paid fallback, quota switching, account rotation or generated-command execution is implemented.

The router accepts a text batch independently of TTS and compute; TTS requests never call it.
Future live adapters should accept only configured model IDs, an explicit disclosure decision,
timeouts, bounded retries and budget; return the same validated response. Dispatch tools/shell
capabilities must stay disabled. Only unknown terms need a future live batch; local UI can also
reopen already known terms for manual revision. A cache miss is not permission to call a provider.

Primary sources:

- [Gemini authentication](https://geminicli.com/docs/get-started/authentication/),
  [quota and pricing](https://geminicli.com/docs/resources/quota-and-pricing/),
  [terms by authentication method](https://geminicli.com/docs/resources/tos-privacy/).
- [Gemini API terms](https://ai.google.dev/gemini-api/terms) and
  [pricing/data treatment](https://ai.google.dev/gemini-api/docs/pricing).
- [Codex noninteractive/schema output](https://developers.openai.com/codex/noninteractive/) and
  [pricing](https://developers.openai.com/codex/pricing/).
- [Claude Code structured headless output](https://code.claude.com/docs/en/headless).

## GPU investigation: proposal only

Kaggle documents GPU-enabled notebooks and exposes actual account quotas in its UI. This sprint
did not sign in or start a session. No numeric weekly entitlement or GPU availability is promised.
Notebooks are unsuitable as an assumed always-on production endpoint. Future explicit batch work
would need checkpointed inputs/results, checksums, private transfer approval, runtime pins and
graceful quota/session interruption. [Official notebook documentation](https://www.kaggle.com/docs/notebooks)
and [GPU usage guidance](https://www.kaggle.com/page/GPU-tips-and-tricks).

Modal supplies GPU functions, lifecycle hooks, scaling and budgets, but Starter includes finite
compute credits and usage can incur charges. Included compute credits do not imply free Model API
tokens. No account-specific credits or payment setup were verified. Do not submit a job based on
the word “free.” [Pricing](https://modal.com/pricing), [billing](https://modal.com/docs/guide/billing),
[scaling](https://modal.com/docs/guide/scale).

The pinned production adapter explicitly uses ONNX CPU. Upstream describes other GPU paths;
that is not evidence that installing CUDA will accelerate this unchanged CPU adapter. No speedup
is claimed. A future backend must retain model revision, voice ID/version, preset file SHA and
reference-code/speaker-embedding identity. Its cache/runtime fingerprint must separately include
backend, precision, engine/adapter version, graph/codecs, CUDA/ORT/PyTorch dependencies, device,
and all effective sampling/chunking parameters. CPU and GPU artifacts must not silently share
cache identity or be presented as an identical deterministic run.

Upstream reference: [VieNeu Turbo model card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo).
The card's generic features and performance are not measured results for the installed adapter.
