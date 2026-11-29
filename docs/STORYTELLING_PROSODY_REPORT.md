# Storytelling Prosody & Voice Director Lite — 2026-11-29

Historical sprint checkpoint. Phase 3B subsequently completed one authorized live Gemini Direction smoke
and resumed the guarded CPU studies after RAM became available. See [current measurements and status](PHASE3B_REPORT.md).
Voice Quality Approval remains pending; GPU execution is still unvalidated.

**Engineering: implemented and validated subsets; sprint acceptance PARTIAL.**
**Voice Quality Approval: PENDING Owner listening.** No emotional-control or naturalness improvement
is claimed from metadata, schema validity, a passing WAV check or a small timing experiment.
No push/merge, remote dispatch, paid compute, new model/dependency, pitch modification or fine-tuning.
Main deployment/source and the older Owner sessions remain separate from this review worktree.

Branch: `quality/voice-quality-sprint-01`. Review worktree:
`E:\Projects\AI\AI-Content-Studio\.local\voice-studio\quality-sprint-01\repo`.
Preview Quality Lab: **http://127.0.0.1:7865/quality**.
Evidence root: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\storytelling-prosody`.

## Sprint closeout and capability findings

The validated prior sprint is frozen in local commit **`a1fac38`**; see
[closeout audit](SPRINT_01_CLOSEOUT.md). It contains the 143-test/Gemini-pronunciation baseline and its
retained failures/limits. No publication occurred. Subsequent changes have separate review commits.
Secret scan found no configured value in reachable history, source, frontend, output or evidence;
`.env` remains ignored and unchanged. New cache reads revalidate schema/source and reject credential
content instead of blindly trusting persisted JSON. Corrupt cache is retained for review, not refetched.

The application cap remains **1 generation attempt/minute, 5/rolling 24 hours**, shared across keys/projects.
Actual Gemini RPM/TPM/RPD/remaining quota are unknown; Owner attests Free tier. Settings now shows local
used/cap separately. Provider quota applies per project and its daily boundary differs from this local
rolling window. No counter reset, key rotation, paid fallback or extra authorization inferred from keys.
[Official quota semantics](https://ai.google.dev/gemini-api/docs/rate-limits).

Eight installed SDK 3.8.5 source files match upstream commit `2e3532fd65c00fc1862cf8ba89f309899453b4f7`
byte-for-byte. [Capability matrix](TTS_CAPABILITY_MATRIX.md) follows the actual parameter data flow:

- Turbo `style` is ignored; no direct emotion, intensity, emphasis or speed control verified. Fixed speaker
  embedding + reference codes condition the output. Bounded sampling changes sampling, not named emotion.
- Nano speed acts on predicted duration before latent generation; its `ref_codes` are float style tokens,
  unlike Turbo integer acoustic codes. Both have internal phoneme paths; Studio exposes no phoneme override.
- The installed parser recognizes three non-verbal cues; `[buồn]` and `[nhấn mạnh]` are not recognized.
  No new cue was inserted into spoken text and audible cue reliability remains untested.
- No native narrative memory across chunks was verified. Director context analysis and source segmentation
  do not magically provide cross-segment acoustic context to the engine.
- Upstream GPU batching exists, but its tokenizer/codec constructor uses `trust_remote_code=True`.
  Current project contracts prohibit that route. No GPU implementation was executed or enabled.

Instrumented Nano function probe (fake graph sessions): `.92/1/1.08` speed → **109/100/93 latent frames**;
speaker/style tensors actually reach graph feeds; identical seed recreates identical noise. This is a
data-flow test, **not speech, RTF or listening evidence**. Source hashes and probe results are retained.

## Director and realization

Plans bind segment IDs, exact source hashes, source offsets, previous/next context, model/voice/runtime
configuration, dictionary references and version. Narration types cover all five requested categories.
Each segment stores speaker context, emotional intent/intensity, pace, exact emphasis spans, pause intent,
pronunciation references, confidence and separate supported/unsupported controls.

Local heuristics, Manual JSON and explicit Gemini use one strict schema. Gemini receives the script with
neighbouring context; it cannot rewrite source or declare effective controls. Plans are cached persistently
with source/configuration/dictionary identity and locks. Valid edited plans are reused; CAS revisions,
stale-source rejection and history prevent silent overwrites. No startup call or implicit story transfer.

Current effective realization: context/turn segmentation; punctuation-only spoken normalization; measured
additive pauses at .12/.30/.50/.70 s; native Nano/Piper pace within existing bounds; fixed `.75` Turbo
temperature research profile. All inputs enter the existing synthesis/cache contract and artifacts.
Emotional intensity, emphasis and custom reference style remain visibly unsupported. Pitch and time
stretching are not enabled. No emotional text instruction is added to narration.

Explicit application invalidates affected segment state while retaining previous audio/versions. Generation
checks source hashes and actual request parameters; recovery cannot bless audio from different controls.
Exports record effective direction receipts and integer-frame measured pauses. Existing default behavior
and immutable exports remain compatible.

Quality Lab extends the existing page: inspect/edit plans and controls, apply explicitly to a project,
listen to current/prior segment versions and existing randomized A/B, regenerate one segment, and mark
stress/pace/pause/emotion/pronunciation/omission/repetition issues at an audio timestamp. Append-only Owner
feedback binds plan revision, source hash, job/audio checksum, intended/effective controls and configuration.
No automated listener preference or training consent is inferred. Pronunciation Lab/dictionaries are reused.

**New Gemini Direction live validation is BLOCKED by the existing local budget.** The authorized fixed
sample attempt used Local fallback with no new generation request; the saved warning identifies the local
cap. New source/corpus was not sent externally. The earlier pronunciation-builder live PASS (538 tokens,
4.319 s) is retained and **does not validate the new direction JSON operation**. Fake transport tests verify
the new prompt/schema/context path; real Direction Engineering PASS is not claimed.

## Storytelling benchmark

`examples/storytelling-prosody.vi.json` is a new original synthetic corpus covering gentle storytelling,
romcom, internal monologue, dialogue, humour, sadness, tension, foreign names and scene transitions.
Combined original: **1,441 characters**, SHA-256
`1b567235e50327020b407a3fd53bdc8e53d440551fc61ef6ac50d19d5d755c7b`. Actual Turbo duration is unmeasured.
New storytelling A–E is distinguished from historical Sprint 01 A–E in the study list:

| Variant | Change relative to fixed baseline |
|---|---|
| A | Registered Ngọc Huyền baseline, legacy segmentation/fixed pause |
| B | Exact A raw audio reused; adaptive assembly only |
| C | Context/turn-aware source segmentation only |
| D | Baseline segmentation + supported direction realization/punctuation/sampling/pauses |
| E | Context segmentation + direction realization |

Original source, approved dictionary mapping, voice and model are fixed across variants. D/E overlap
some pause mechanisms with B; they are combined realization tests, not isolated evidence of emotion.
Turbo sampling is stochastic and has no exposed deterministic seed. No unapproved name pronunciation
is substituted into this new comparison. Technical QC and human listening are distinct.

Saved run **`2ef4cfcc71584aaef6c2e4191ddb90f4`** is **BLOCKED**: initial available RAM 1,657.83 MiB,
dispatch guard observed **802 MiB available / 2,048 MiB required**. No new Turbo WAV was produced.
The app can manually resume the saved study through a durable task, deduplicating active submissions;
whole-job retry remains bounded. Further attempts need stable RAM headroom; the guard was not lowered.
No A–E voice winner, long-form duration, RTF or expression result is invented.

The historical exact-baseline A/B remains available in run `90e51553a218d2b23db965b7697e5ad7`:
264.17 → 260.17 s with identical voiced raw PCM. Four fewer seconds of inserted silence is a verified
timing change, **not evidence that listeners prefer the narration**.

## Real Nano diagnostic and batch reuse

One real installed Nano model, CPU/2 threads, seed42, same sentence for all four requests:
“Mai nhìn dòng sông rồi khẽ mỉm cười.” No new model/reference was downloaded.

| Item | Speed | Inference s | Audio s | RTF | Technical QC |
|---|---:|---:|---:|---:|---|
| First inference after load | 1.00 | 3.247 | 2.05 | 1.584 | PASS |
| Warm repeat | 1.00 | 3.789 | 2.05 | 1.848 | PASS |
| Pace slow | .92 | 2.914 | 2.22 | 1.313 | PASS |
| Pace brisk | 1.08 | 2.919 | 1.90 | 1.536 | PASS |

Model load **5.954 s**; worker wall **20.048 s**; monitored worker-tree RSS peak **414.60 MiB**;
worker OS peak **396.13 MiB** (different measurement scopes). Wrapper wall 29.976 s includes orchestration/QC.
First and warm repeat WAV SHA are identical. The warm inference was **slower** in this small run;
no warm-speedup claim is made. Short pace variants changed generated duration as expected, without a
postprocessing pitch shift. Audible pronunciation, tones, naturalness and emotional suitability remain
Owner checks. These ~2-second samples do not establish long-form performance or cross-machine reproducibility.

Audio directory: `AI-Assets/voice-studio/evidence/portable/49f74d5b39a71983d4e7ea4d06dc6d81/`:
`cold.wav`, `warm-repeat.wav`, `pace-slow.wav`, `pace-brisk.wav`. Each has an atomic receipt with SHA,
request identity, native WAV information and measured inference. See `nano-warm-result.json`/`nano-summary.json`.
Real resume verified **4/4 reused, zero inference, no worker launched** (`batch-resume-result.json`).

## GPU readiness and recommendation

[Manual-host runner](GPU_READINESS.md) supports bounded sequential batch/model reuse, verified whole-item
resume and three explicit dispatch reservations per pending item. It validates preset/dependency/model
identity, rejects corrupt/orphan artifacts and strips credentials from the worker environment. Linux venv
path handling is prepared; Linux wheel installation and GPU execution are **not validated**.
Kaggle/Modal are still Configured-only observations, not authenticated/ready compute providers.

Keep Ngọc Huyền Turbo as the quality baseline while obtaining enough RAM for the controlled corpus and
Owner listening. Keep Nano for constrained local experiments; this run does not establish equivalent voice
quality. Do not replace models or start fine-tuning based on metadata or this tiny benchmark. If approved
references and supported realization remain inadequate after listening, compare a small explicit model
candidate study, then consider consented reference-style research or fine-tuning with the structured feedback.

## Final validation and preservation

| Gate | Actual result |
|---|---|
| Full offline `python -m pytest -m "not integration" -q` | **162 passed, 5 deselected**, 272.56 s |
| Director/portable/credential targeted suite before final resume addition | **34 passed**, 44.46 s; superseded by full gate above |
| Final isolated Playwright (director, providers, quality, responsive, studio) | **12 passed**, 51.2 s; mock assets only |
| Real cached-Gemini browser after preview restart | **1 passed**, 11.4 s; zero new inference, authentication state not fabricated |
| Real installed Nano production worker | **1 passed, 2 deselected**, 129.64 s |
| Real Nano batch | **4 valid native WAVs**, one model load, technical QC PASS; completed resume 4/4 reused |
| Ruff lint / format | PASS; 67 Python source/test files formatted |
| TypeScript / Vite | PASS; JS 410.32 kB, gzip 125.91 kB; CSS 29.37 kB |
| Prettier changed frontend files | PASS; pre-existing unrelated formatting debt was not reformatted |
| Original artifact/data audit | **517 original WAV hashes/mtimes unchanged**, old 13 projects/6 drafts/38 voice rows preserved; SQLite `ok` |
| Credentials | 20 configured values checked privately; no source/history/bundle/log/output/evidence leaks; only `.env.example` tracked |

Tests cover source/hash/schema rejection, neighbour context, unsupported-control truthfulness, favorite-independent
plan reuse, dictionary invalidation, CAS editing, quota/disclosure fallback without HTTP, cache corruption,
audio/request consistency, old-version preservation, append-only checksum-bound feedback, A–E content/raw reuse,
deduplicated manual resume and orphan/corrupt batch refusal. Batch interruption is simulated after a committed
first item; completed-batch reuse and normal worker synthesis were additionally tested with real Nano.
No new real GPU/remote, Turbo A–E, or forced-death portable batch result is claimed.

Evidence: `gates/prosody-full-final.log`, `prosody-browser-final.log`, `prosody-cache-browser.log`,
`prosody-nano-integration.log`; desktop/mobile screenshots under `gates/browser/test-results` and
`gates/cached-gemini/test-results`. Synthetic source/probe and orchestration scripts are retained as audit
snapshots in `gates`; their original runnable location is the worktree's parent, and copied path assumptions
must be adjusted before reuse. No actual Owner story or credential value is embedded in these scripts.

Post-evidence storage audit: **5,738,855,901 bytes** assets (25 GiB cap), **31,850,524,672 bytes** free
(10 GiB reserve). Phase-3 growth **1,934,130,512 / 3,221,225,472 bytes**; phase-2 growth
2,956,543,062 / 5,368,709,120 bytes. Snapshot includes the gate evidence; later small audit JSON may add bytes.
Owner `.env` is still 1,385 bytes with its original modification timestamp; it was not edited/copied.
Main is clean at `7c5af17`. Owner ports 7860/7863/7864 and sprint preview 7865 all return HTTP200;
only the dedicated mock fixture on 7875 was stopped. No successful audio was removed.

## Local review checkpoints and remaining acceptance

1. `a1fac38` — prior quality/Gemini sprint checkpoint and closeout audit.
2. `1624989` — manual-host CPU batch runner, validated resume and GPU blockers.
3. `90a9c99` — Director backend, capability research, corpus and realization/feedback contracts.
4. `925fcd0` — Quality Lab inspection/edit/listening/feedback UI and browser checks.
5. Delivery documentation/state commit follows these; inspect local Git log for its ID.

These commits remain on `quality/voice-quality-sprint-01`; none was pushed or merged. Review against
`7c5af173`, not against the multi-project parent directory.
Remaining acceptance: sufficient stable RAM for Ngọc Huyền A–E/sampling; available local free Gemini budget
for an authorized fixed-sample Direction live smoke; safe pinned GPU loading/environment before any remote
authorization; Owner listening on the produced comparisons. No paid fallback or unapproved content transfer.
