# Phase 3B — Compute Infrastructure & GPU Research

2026-11-30, Asia/Bangkok. Branch `compute/phase3b`, based on `quality/voice-quality-sprint-01@eb63428`.
**Local transport/recovery engineering PASS; overall GPU delivery PARTIAL. Voice Quality Approval PENDING.**
No GPU inference, Linux installation, remote upload/dispatch, paid compute, training, push or merge occurred.
The complete manual path is implemented and tested offline; Kaggle remains EXPERIMENTAL until a real run.

## Checkpoint and resource audit

The five original quality commits were verified with a clean worktree and preserved on their original branch:
`a1fac38`, `1624989`, `90a9c99`, `925fcd0`, `eb63428`. Main remains `7c5af173`, unchanged.
Local review commits: `6115e9c` (contract/runner/pins/config), `a1d0aa2` (compute UI/import/recovery tests),
and `c519e36` (whole-subset duplicate-conflict protection and compatibility disclosure).
Documentation is a separate final checkpoint. Existing Owner servers on 7860/7863/7864/7865 were preserved.
Only this task's isolated mock fixture and its newly created preview were refreshed. Current preview:
**http://127.0.0.1:7867/quality** and **http://127.0.0.1:7867/settings**. The earlier 7866 development
preview is also preserved; use 7867 for the final import implementation.

Initial host audit: 16,866,684,928 bytes total RAM, 1,883,201,536 available. Process RSS groups:

| Component | Processes | RSS bytes |
|---|---:|---:|
| Browsers | 23 | 4,106,428,416 |
| IDEs | 36 | 2,579,795,968 |
| Existing voice servers | 6 | 52,637,696 |
| Other Python | 7 | 66,195,456 |
| Other processes | 359 | 4,712,792,064 |

RSS includes shared pages and is not PSS; group sums do not equal physical RAM use. No TTS worker was
resident in this initial snapshot. NVIDIA reported RTX 3050 Laptop, 4,096 MiB total / 3,962 MiB free VRAM,
driver 610.78. This is hardware detection, not CUDA synthesis evidence. No Owner application was stopped.

Production creates a subprocess and loads a model per job/segment. Model reload is a real repeated cost.
The existing CPU manual-host runner and new GPU runner instead load once per invocation and commit each
item before moving on. Production lifecycle/guards were not silently replaced by a resident worker.
Later RAM availability increased sufficiently for guarded Turbo CPU experiments; no guard was lowered.

## Implemented transport and research

The existing synthesis request gains an optional execution envelope; legacy local cache/requests remain
compatible. New GPU productions have their own cohort, job IDs and backend/runtime/artifact fingerprints.
Transfers bind original/spoken hashes, exact model revision/preset/reference, resolved parameters/direction,
dictionary identity and resource constraints. Existing SQLite claims, production finalizer, segment history,
audio QC and exports remain authoritative. No separate remote production service/database was introduced.

Import validates a bounded data-only result ZIP before publishing its entire supplied subset. Tests cover
path traversal, duplicate members/jobs, corrupt checksums, identity/runtime mismatch, nonfinite metrics,
credential echo, stale spoken/direction binding, claim/finalization crash, partial resume and duplicate import.
A live OS lease prevents duplicate imports; startup marks a lease-free stale import INTERRUPTED.
Completed artifacts are reused, conflicting audio is retained/refused, and no completed WAV is overwritten.

The reviewed experimental backend is **CUDA backbone/acoustic + ONNX CPU codec**, FP32, sequential batch
size one/model reuse. It uses pinned local SDK classes and safetensors; the unsafe upstream high-level
constructor, pickle and `trust_remote_code` are not invoked. CUDA failure does not fall back to CPU.
The source model revision/preset is unchanged; GPU uses a distinct 247,974,928-byte safetensors artifact.
Acoustic equivalence to CPU ONNX is unverified. SDK hashes, exact Linux runtime, model files and codec
are checked. No checkpoint was downloaded or environment installed in this phase.

Settings and Production now show Local CPU, Local GPU, Kaggle, Modal and Colab with compatibility,
quota/cost uncertainty, transfer progress and diagnostics. Preparation/download/import are local operations.
Kaggle is EXPERIMENTAL; Local GPU/Modal/Colab are NOT_READY. Imported metrics are Owner-supplied/unattested,
so importing a self-reported GPU flag cannot promote a provider READY. Quality Lab prepares new GPU cohorts
and reconciles imported studies through existing listening/structured feedback. It never selects a winner.

Three saved studies have separate GPU cohorts and **12 locally packaged transfers / 88 segments**:

| Source CPU study | New GPU study | Transfer items |
|---|---|---:|
| `cdad6361d2fe5bdc6b2a5adcebfcc114` | `4e7d0e6b102ea3a7dc459bb3eaff10b3` | 36 |
| `7a188716d105d619339a0acbee2e8692` | `38e1d7ea90eba7f3a86ab989c320fd16` | 4 |
| `2ef4cfcc71584aaef6c2e4191ddb90f4` | `99f3e89d1ea02891ed1144020d255773` | 48 |

Additional synthetic cold/warm smoke transfer `181970e3460dbe2ef526f3547cbab2ba` contains two identical
short Ngọc Huyền items for eventual CPU/GPU comparison. All 13 input ZIPs remain local. Preparation itself
did not mutate source studies; subsequent CPU progress is the explicit guarded study resume described below.

## Actual CPU measurements

These are measured **CPU** diagnostics, not GPU predictions. Cold means a new process/model instance;
OS filesystem cache was not flushed. Both short batches used the same authored sentence twice and one
model load. Nano used seed 42/speed 1; Turbo uses its supported defaults without an invented fixed seed.

| Measure | Nano CPU | Ngọc Huyền Turbo CPU |
|---|---:|---:|
| Model load | 1.615 s | 3.858 s |
| First inference / audio | 1.175 / 2.05 s | 1.905 / 2.16 s |
| Warm inference / audio | 1.550 / 2.05 s | 1.717 / 2.24 s |
| First / warm inference RTF | 0.573 / 0.756 | 0.882 / 0.766 |
| Worker wall | 5.075 s | 8.303 s |
| Complete local batch call wall | 6.319 s | 9.527 s |
| Worker-tree sampled peak RSS | 437,415,936 B | 1,154,097,152 B |
| Worker OS peak RSS | 417,918,976 B | 1,135,509,504 B |
| Valid receipts reused on repeat | 2/2, no worker | 2/2, no worker |

All four batch WAVs pass native audio QC. Nano warm happened to be slower in this sample; do not infer
a universal warm speedup. Normal installed Nano production integration separately PASS, 38.06 s.
Different worker walls and full call walls are reported separately; no transfer overhead is hidden as zero.
Two seconds of audio is not long-form validation. The nine-category storytelling study supplies a separate
bounded long-form experiment; its results do not establish 30–60 minute stability or expressive quality.

### Resumed CPU studies

RAM availability reached 4,023,304,192 bytes before sampling and 4,508,807,168 before storytelling.
The existing three-attempt job/resource policy was retained. Four sampling variants completed in
93.35 s total wall, with no technical QC findings: default, temperature .70, repetition penalty 1.10,
and an independent default repeat. Their inference RTFs were 1.107, .932, 1.000 and .844 respectively.
These single trials have stochastic variation; they do not establish an optimum or voice winner.

Nine-category storytelling A–E (`2ef4cfcc71584aaef6c2e4191ddb90f4`) completed in **745.18 s wall**,
including per-job model startups, assembly, acoustic diagnostics and persistence:

| Variant | Segments | Audio | Inference | Sum model loads | Inference RTF |
|---|---:|---:|---:|---:|---:|
| A baseline | 6 | 86.91 s | 67.28 s | 19.44 s | .774 |
| B adaptive pause, A raw reused | 6 | 86.22 s | 0 new | 0 new | n/a |
| C context-aware segmentation | 18 | 88.19 s | 71.90 s | 58.83 s | .815 |
| D supported direction realization | 6 | 86.55 s | 71.16 s | 18.31 s | .822 |
| E combined | 18 | 86.29 s | 68.78 s | 56.05 s | .797 |

All five exports have valid native PCM16 audio and no configured technical QC findings. Original source
is the same authored 1,441-character corpus. Intended emotions are annotations; Turbo does not acquire
general emotion/emphasis/direct speed control from these plans. No semantic ASR or human listening was
performed. Comparing durations/RTF does not prove better narration. Shorter segments increase startup
cost with the current production lifecycle, as the actual load totals show.

The CPU ONNX environment and proposed Linux GPU environment also differ in dependency versions:
current Windows G2P is 0.11.0, Linux upstream CUDA lock is 0.9.1. Check generated phonemes and preserve
runtime/cohort fingerprints before interpreting a future device comparison. A change in text processing,
checkpoint or numeric backend must not be attributed solely to GPU speed.

Listening: `http://127.0.0.1:7867/quality?run=2ef4cfcc71584aaef6c2e4191ddb90f4` and
`http://127.0.0.1:7867/quality?run=7a188716d105d619339a0acbee2e8692`.
Exact export paths/checksums and actual metrics are in `evidence/phase3b/delivery-validation.json`.

The older Sprint 01 A–E study (`cdad6361d2fe5bdc6b2a5adcebfcc114`) also completed, **596.84 s wall**:

| Variant | Audio | Inference | Sum model loads | Inference RTF |
|---|---:|---:|---:|---:|
| A baseline | 68.49 s | 48.21 s | 15.44 s | .704 |
| B adaptive pause, A raw reused | 67.58 s | 0 new | 0 new | n/a |
| C unapproved pronunciation hypotheses | 68.36 s | 53.79 s | 16.48 s | .787 |
| D sentence/name segmentation | 69.78 s | 57.93 s | 43.97 s | .830 |
| E combined | 67.68 s | 70.80 s | 40.68 s | 1.046 |

Its C/D meanings differ from the newer storytelling study; do not mix their comparisons. All **14 study
exports** (4 sampling + 5 storytelling + 5 older A–E) passed configured technical QC, with no findings.
Largest sampled worker-tree peak across these trials was **1,645,826,048 bytes**, higher than the short
Turbo smoke. Repeating all three completed studies created **zero jobs/zero attempts** and preserved every
export SHA and mtime. All Owner reviews remain unset; no automatic pronunciation or voice approval.

## Gemini Direction validation

Owner explicitly permitted **at most one additional** free synthetic generation. Exactly one succeeded,
using the same selected `gemini-3.5-flash-lite` and one fixed key: **537 input + 432 output = 969 tokens**,
**2.744 s** provider latency; full create/cache-check wall 3.843 s. The structured Direction plan validated;
repeat reused it with zero additional requests. Plan `8f28aa63d393a7e68303cd8fcb6c6054` is retained.
This validates text analysis/schema/cache, not emotion control or voice quality.

Local caps are now explicitly configurable, with OS precedence and an append-only change audit. The
temporary rolling-24h cap was increased from 5 to 6 for this single authorization, then restored to **5**.
All **6** prior/current attempt events remain stored; none were reset. Default caps are 1 RPM / 16,000
reserved TPM / 5 rolling-24h attempts, independently of actual unknown project quota. No key rotation,
model substitution, production story transfer or paid fallback. Fresh-process authentication is not inferred
from a cached result. The real browser cache test consumed zero additional requests/tokens.

## Acceptance evidence and boundaries

| Gate | Result |
|---|---|
| Full offline regression | **181 PASS**, 5 integration tests deselected, 161.10 s |
| Remote-specific tests | **19 PASS** in the full gate, including late duplicate conflicts and legacy frozen-study resume |
| Ruff lint / format | PASS, 75 files formatted |
| TypeScript / Vite / Prettier | PASS; separate `frontend/dist-phase3b`, existing build preserved |
| Relevant isolated browser suite | **14 PASS**, 51.0 s; includes native ZIP upload, duplicate and invalid bundle |
| Existing live Gemini cache browser | **1 PASS**, no new generation |
| Installed Nano production integration | **1 PASS**, real engine, unchanged guard |
| Nano / Turbo cold-warm batches | Real CPU PASS; resume skips committed pairs |
| Saved CPU studies / completed repeat | **14 real exports PASS**; zero duplicate jobs/attempts or changed exports |
| Actual downloadable runner / CLI dry-run | 59 file hashes and notebook syntax PASS; PREPARED_NOT_READY, no CUDA load |
| Gemini Direction | Real authorized one-request PASS |
| Linux CUDA environment installation | **NOT RUN** |
| Real GPU audio / GPU speedup / VRAM benchmark | **NOT RUN / NOT READY** |
| Human listening / winner / Voice Quality Approval | **PENDING Owner** |

The regression warning is intentional duplicate ZIP membership in an adversarial test. Initial browser
failures exposed a transfer-select race and a draft-restore startup race, both fixed; a test-only fixture
route also needed to precede the SPA fallback. Final suites pass. Mock GPU metrics are confined to
isolated fixtures and never presented as measured GPU performance.
An unchanged cache-browser rerun also encountered one transient Chromium screenshot protocol error;
its subsequent unchanged rerun passed, with the request budget still unchanged. The first attempt against
the newly launched final port raced server startup; a health-checked rerun passed, also cache-only.

Raw evidence lives outside Git under `AVS_ASSETS_DIR/evidence/phase3b/`: resource audit, before/DB backups,
Gemini live/allowance closeout, prepared studies, cold/warm CPU reports, security/preservation reports and
browser screenshots. Reproduction logs live in the worktree's parent `.local/voice-studio/quality-sprint-01/`:
`phase3b-regression-final.log`, `phase3b-remote-final.log` (earlier 18-test targeted run),
`phase3b-browser-delivery.log`, `phase3b-browser-delivery-cache-verified.log`,
`phase3b-nano-integration.log`, `phase3b-cpu-resume.log` and `phase3b-delivery-validation.log`.
CPU batch WAVs: `evidence/portable/88593b5de56b8b8dcdb4cc88fab93130/` (Nano) and the run ID in
`evidence/phase3b/turbo-cold-warm.json` (Turbo). GPU audio directory does not yet exist.

## Data, credentials and storage closeout

All **1,109 pre-phase WAV files retain their SHA-256**; current total is **1,488 WAV files**, including
attempt/final/cache copies rather than 1,488 distinct utterances. One byte-identical Nano cache file was
republished by the explicit integration and has a refreshed mtime. Original baseline/output audio remains
intact. All 25 checked prior quality records retain approved/source/feedback data; three pre-existing
unfinished study projects progressed as authorized, with their immutable text/configuration preserved.
Engine-validation telemetry was refreshed by real CPU inference. Other old rows are preserved and both
SQLite integrity checks return `ok`. No database reset, audio deletion or approved-rule overwrite.

Final preservation snapshot: **6,086,863,464 bytes** in assets, **31,398,035,456 bytes** disk free;
phase-3 growth **2,282,138,075 / 3,221,225,472 bytes**. All storage/free-space guards passed. This includes
new actual CPU evidence/audio; no new weights or environments. Tiny later report/log writes may change totals.

Leak scan checked all local Git history, source/notebooks/builds, ZIP contents, JSON manifests/evidence,
SQLite files and UTF-16/UTF-8 logs against actual dotenv/inherited OS credentials. No findings; values were
never printed. Twenty dotenv credential entries plus inherited credentials reduce to 13 distinct checked
values. Only `.env.example` is tracked; actual `.env` remains ignored. No publication occurred.
Prepared transfers remain local with zero execution attempts/audio; existing startup reconciliation can
mark their Registry reservations INTERRUPTED while their transfer state stays `prepared_local`. Import
supports this state explicitly; it never means a remote worker is running.

## Remaining blockers and recommendation

Owner must approve the exact synthetic input upload/free Kaggle session and verify actual allowance;
then prepare the reviewed Linux environment/public assets and run/import the smoke. Commands and hard
boundaries are in [GPU_RUNNER_GUIDE.md](GPU_RUNNER_GUIDE.md). No automatic submission is implemented.
The safe hybrid loader still needs its first real GPU run before compatibility/performance acceptance.
Record setup/upload/download/import wall and whole-device VRAM separately from Torch allocation; E2E RTF
and transfer overhead stay unmeasured/null until those clocks exist. Use batch size one first.

Modal remains design-only with explicit spend receipt/cap/timeout, fingerprinted cache, durable output and
verified cleanup requirements. Its current official GPU docs require a payment method; no free entitlement
is inferred. INT8 exists at the pinned Turbo revision (165,496,148 bytes excluding codec), metadata only;
no speed/RAM/quality claim. Local 4 GiB GPU eligibility is not proven by a free-VRAM snapshot.
Details and primary sources: [ADR 0025 / research](REMOTE_EXECUTION.md).

Keep current Nano/Turbo models for the controlled comparison. Next priority is one approved real Kaggle
smoke, followed by complete same-backend studies and Owner listening. Assess persistent local residency
or an INT8 cohort only with memory/lifecycle evidence. No model replacement or fine-tuning is justified
by metadata or CPU/GPU speed alone. All listening scores remain Owner decisions.
