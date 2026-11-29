# Voice Quality Sprint 01 — 2026-11-29

Subsequent Owner authorization enabled backend dotenv and free synthetic Gemini tests. See
[ENV_GEMINI_REPORT.md](ENV_GEMINI_REPORT.md) for the current integration status; the original scope/results
below are retained as historical evidence.

## Delivery and acceptance

Worktree: `E:\Projects\AI\AI-Content-Studio\.local\voice-studio\quality-sprint-01\repo`.
Branch: `quality/voice-quality-sprint-01`, based on reviewed main
`7c5af17301db3297433a10bf00c49f0c03848378`. Main remains clean at that commit.
No push/merge. The sprint preview is **http://127.0.0.1:7865/quality**; production remains 7864,
and the older 7860/7863 sessions were preserved.

**Offline/browser Engineering PASS. New Turbo inference validation SKIPPED/BLOCKED by RAM.**
The actual existing-audio A/B completed, including real browser playback. New controlled A–E and
sampling studies remain saved and resumable; their missing audio is not presented as a result.
**Voice Quality Approval remains PENDING Owner listening.** No winner, pronunciation approval,
naturalness score, ASR correctness or long-form improvement is inferred.

## Preserved baseline

The download alias `7510c13d-narration.wav` maps unambiguously to production
`7510c13d711649c5bb5bae89a45a8590`, its sole export
`ac76a6a7b54f4900bd97ad6ce279ecf3`. The separately downloaded Owner file was not supplied, so its
bytes cannot independently be compared. The unique production/export and recorded checksum were verified.

| Field | Observed evidence |
|---|---|
| Voice | `turbo-ngoc-huyen`, Ngọc Huyền |
| Model | `vieneu-turbo-fp32`, revision `61b85e3d937fbbacb387714180e8182823512523` |
| Runtime | VieNeu 3.8.5, ONNX CPU/fp32, 48 kHz mono PCM16 |
| Original | 4,464 characters; original/spoken text and 19 segment boundaries frozen outside Git |
| Actual export pause | **0.35 s**; historical project field was 0.20 s |
| Sampling | temperature 0.8, top_k 25, top_p 0.95, repetition penalty 1.2, max_new_frames 300 |
| Internal segmentation | max_chars 140; reconstruction yields 53 chunks, 34 internal boundaries, longest 135 characters |
| Duration / SHA-256 | 264.17 s / `4f4bcd4a0910ac0935bac6e65307936e3beb38d27db0f0b10ee120ce3676241e` |

Evidence root: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\quality-sprint-01`.
`before.json`, SQLite backups, `baseline/export`, `baseline/project.snapshot.json`, historical
worker requests/metrics/manifests, `sdk-reconstruction.json`, SDK source hashes and the pinned model card
are retained. Exact scripts stay outside Git. `baseline/reconciliation.json` corrects the initial snapshot's
overbroad limitation: historical engine_options/worker requests do record sampling; only the historical
per-chunk trace is reconstructed, not observed. The frozen original snapshot was not rewritten.

## Findings and implementation

Confirmed: the workspace's 280-character segmentation and the SDK's soft 140-character internal split
are separate. SDK normalization/short-chunk merging can change boundaries; max_chars alone is not a
hard context guarantee. SDK internal gap targets are paragraph 0.70, sentence 0.50, minor 0.30 seconds,
with edge-silence-aware joining. Workspace legacy assembly additionally inserts a fixed pause.
This establishes a timing mechanism to test, not a diagnosis that all perceived robotic speech comes
from segmentation. Foreign-name correctness, timbre suitability, dropped/repeated words and sampling
benefit remain listening hypotheses.

Historical API creation could export with a requested pause without persisting that value in the project.
New creation now persists its requested pause. A/B recovers the prior export's actual pause only if
all segment IDs/text/checksums still match; it does not assume the project field represents history.

- `assembly.py`: immutable `legacy-fixed-v1` and `adaptive-silence-v1`. Adaptive targets paragraph .70,
  sentence .50, clause .30, continuation .12 s; measures 10 ms windows at PCM16 peak <=64 and adds
  only the missing frames. No trimming, normalization, fading or PCM replacement. Integer frame
  timestamps, boundary diagnostics and assembly fingerprint are recorded. Old exports remain intact.
- `segmentation.py`: opt-in exact source slices, sentence/paragraph preference, clause/whitespace fallback,
  protected names and abbreviation handling; study uses 120 characters, never raises the reviewed
  140-character engine setting. Oversized protected spans fail explicitly.
- Turbo experiments are explicit/versioned, bounded, validated in app and worker, expanded before cache
  hashing and recorded with actual configuration. Defaults are unchanged. Trace includes normalized chunks,
  phonemes/token counts, prompt/context budget, frame cap and internal gaps. Prompt plus frame budget must
  fit the pinned 2,048 context; frames stay <=300. No invented seed, speed or emotion control.
- Upstream pinned model card was retrieved as a 15,458-byte documentation file; no weights downloaded.
  The installed SDK is the authoritative implementation for exposed parameters. The current upstream
  card recommends temperature around .8; the .70 and repetition 1.10 trials are hypotheses, not defaults.
  [Upstream model card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo).
- Pronunciation metadata extends the existing dictionary through an additive versioned table and backup,
  retaining SQLite workspace 2 / registry 3. Metadata covers original/language/native reading/candidates,
  voice/model/revision/engine compatibility, project/series/global scope, approval, provenance and history.
  Only explicit approved compatible rules apply through existing one-pass substitution. CAS versions and
  fresh reapply diff tokens prevent stale approval; unaffected segments and all previous audio stay intact.
- React **Pronunciation Lab** detects all nine supplied names, supports candidate editing, full-sentence
  audio preview, explicit Owner approval and scoped reapply. Local phonetic forms are unverified hypotheses;
  no native reading was fabricated. New SRT defaults to current edited original text; spoken SRT is optional
  and derived from an immutable export manifest. Initial imported script is separately retained.
- Local/disabled/manual JSON intelligence has batch deduplication, bounded schema validation, cache and
  selected diff application to a new draft. It rejects imported approval, unknown commands and lexical
  story rewriting. No intelligence calls occur in TTS requests. Gemini/CLI are disabled; no scripts sent out.
  [Provider/auth/quota/GPU survey](QUALITY_PROVIDER_SURVEY.md) distinguishes installed Codex/Claude,
  missing Gemini CLI, and unidentified “Gemini Hydrogen.”

## Actual A/B listening artifacts

Open **http://127.0.0.1:7865/quality?run=90e51553a218d2b23db965b7697e5ad7**.
The page shuffles order, optionally hides configurations, plays through the common player, and stores
Owner preference without assigning a voice-quality score.

| Diagnostic | A: exact legacy .35 s | B: adaptive |
|---|---:|---:|
| Output seconds | 264.17 | 260.17 |
| Raw segment seconds | 257.87 | 257.87 |
| Added external silence seconds | 6.30 | 2.30 |
| Quiet windows total seconds | 55.11 | 51.19 |
| Quiet-interval p50 / p90 seconds | .24 / .66 | .24 / .62 |
| F0 median / std Hz | 205.26 / 42.91 | 210.53 / 42.77 |
| Technical QC | PASS | PASS |
| New inference / RTF | None / N/A, raw reused | None / N/A, raw reused |

Every raw segment SHA is identical across A/B; tests also compare the actual PCM slices at their integer
output frame offsets. A's whole WAV hash equals the frozen baseline. B SHA:
`b6238a1204115f27d1bf7dda8f27577edb8ec975638e37589f93c991d70072c9`.
Four seconds less added pause is not evidence of better narration. F0 changes here reflect the heuristic's
sampling grid moving with padding; the voiced PCM is identical. Silence thresholds and F0 are diagnostics,
not pronunciation, omission, repetition or naturalness scores.

Audio paths relative to `AI-Assets/voice-studio`:

- A: `productions/a04924b58fc54dc4b6c34902e24f3040/exports/306b51ab99274078a5fd5b89f63c6bf6/narration.wav`.
- B: `productions/6c22cfcc555e44209e1cc8e808bd29e7/exports/55c5c3cbc2f248b8a2e58cf00fa15291/narration.wav`.

An initial exploratory run `8d04505e…` used the historical project's .20 s field. It is retained and labeled
separately, and is excluded from the exact-baseline comparison above. No successful audio was deleted.

## Controlled A–E and sampling: blocked evidence

The 1,143-character self-written corpus `examples/quality-sprint-01.vi.txt` includes all nine names,
dialogue, thought and narration, targeting 45–90 seconds. Actual duration is **not measured** while blocked.
Run `cdad6361d2fe5bdc6b2a5adcebfcc114` freezes A baseline, B same-A raw/adaptive, C unverified candidate
dictionary only, D segmentation only, E combined candidate. E is not labeled “best” without listening.
Run `7a188716d105d619339a0acbee2e8692` freezes four short trials: default, temperature .70,
repetition 1.10, default repeat. No deterministic seed is available; a tiny repeat would only expose
uncertainty, not establish statistical superiority.

Actual dispatch was refused at 2,007 MiB and 1,984 MiB available RAM vs unchanged 2,048 MiB guard.
A later resume precheck saw 1,987 MiB and did not consume another synthesis attempt. Real Turbo integration
was skipped at **1,922,461,696 bytes available vs 2,147,483,648 required**. Later check: 1,771 MiB.
Owner indicated they would free RAM; the guard is still binding in the observed environment.
A final check briefly reached 2,183 MiB, so task `9e1711d7d1824f98b58a61123b5bc17d` explicitly resumed
the same study. Actual dispatch then observed only **1,925 MiB** and refused before loading the model.
The original job ID and all artifacts were preserved; this did not produce new audio. Do not consume
the remaining bounded retry until RAM has stable headroom. The guard was never lowered.
Use the saved run's **Tiếp tục lượt này** after sufficient RAM is available; valid completed segments and
exports reconcile instead of duplicate generation. There is no hidden auto-retry or lowered guard.

No new A–E duration, inference, RTF, F0, clipping, omission/repetition or sampling-quality result is claimed.
The actual long historical A/B does not validate new long-form inference or the 45–90-second experiment.

## Performance evidence and proposal

The historical 19-job baseline records 101.360 s total model load, 391.410 s inference,
542.761 s provider generation wall time, 257.87 s raw audio and peak worker RSS 1,780,559,872 bytes
(1,698.07 MiB). Aggregate inference RTF is **1.518** against raw audio. These are historical metrics,
not a fresh warm/cold benchmark of sprint code. No current warm inference number is fabricated.

One model is loaded for every workspace job. The measured load total alone is about 18.7% of historical
generation wall time. A bounded batch of a few consecutive segments might amortize that cost; savings
and memory stability remain unmeasured. Keep the current production worker lifecycle for this sprint.
A follow-up must independently verify OS process ownership, parent death, per-segment atomic commit,
cancellation checkpoints, heartbeat/recovery, retry limits, model eviction and RAM guards before adopting
persistence. Kaggle/Modal were surveyed only; no GPU jobs, account upgrades or paid compute were submitted.

## Regression and preservation evidence

Commands used the existing pinned app Python and reused the installed pinned frontend node_modules;
no dependency install/bootstrap/model download was needed.

| Gate | Result |
|---|---|
| Initial reviewed offline suite | 110 passed, 5 deselected |
| Final `pytest -m 'not integration' -q` | **127 passed, 5 deselected**, 119.13 s |
| Ruff lint / format | PASS |
| TypeScript + Vite build | PASS |
| Existing isolated browser tests | 5 passed |
| New pronunciation/manual JSON/A/B desktop/mobile browser tests | 2 passed |
| Existing real baseline A/B identity and browser playback | 1 passed; no new synthesis |
| Opt-in real Turbo integration | 1 skipped by RAM guard, 2 deselected; not engine validation |
| Original audio | **517 SHA-256 and mtimes unchanged** |
| Original SQLite rows | 13 projects, 6 drafts, 38 voices preserved; empty pre-sprint dictionary/profiles/reviews remain untouched |
| SQLite integrity | `ok` |

New tests cover only missing silence insertion, exact PCM/frame retention, original/spoken subtitles,
name boundaries, unsafe sampling settings and complete cache identity, explicit compatible pronunciation
approval/CAS, selective invalidation preserving versions, local/manual schema and stale diff refusal,
cancel/resume without duplicate outputs, corruption refusal and API preview idempotency.
The unchanged recovery/checksum/interrupted-download/cache suites run in the full gate.
Browser tests found and fixed a return-to-editor link disappearing after reapply. No test-fixture approval
or voice ratings were written into live assets.
Per-study OS locking also prevents concurrent executors from mutating one study; transactional review
updates and late-save merging preserve an Owner listening choice while background work continues.
Changed frontend files pass Prettier. A full Prettier scan reports five pre-existing unformatted files
(`style.module.css`, `vite-env.d.ts`, and the three original E2E specs); those unrelated files were preserved.

Evidence under `evidence/quality-sprint-01`: `before.json`, `after.json`, `summary.json`,
`study-execution.json`, `study-resume-execution.json`, `runs/*/run.json`, plus gate logs/screenshots.
Storage remains below 25 GiB total, 3 GiB phase-3 growth and 5 GiB phase-2 growth with >10 GiB E free;
final audit: **5,732,911,923 asset bytes**, **31,949,381,632 free bytes**,
**1,928,186,534 phase-3 growth bytes** and **2,950,599,084 phase-2 growth bytes**.
See `after.json` for that measured snapshot. No environment, weights, audio, private script or secrets enter Git.

## Next decisions

1. Owner listen to the exact A/B and report pauses, name pronunciation, omissions/repetition and timbre.
2. Free enough RAM with headroom (approximately 3 GiB available preferred), manually resume saved A–E
   and short sampling runs, then choose verified pronunciation entries and evaluate uncertainty.
3. Compare already installed female presets if Ngọc Huyền remains unsuitable; no model download needed.
4. Consider bounded worker reuse only after measured benefit and independent lifecycle tests. A remote
   provider needs separate permission, actual entitlement/privacy/budget checks and a backend-specific
   runtime/cache fingerprint while preserving voice/reference identity.
