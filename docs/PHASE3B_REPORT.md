# Phase 3B — Kaggle GPU live closeout

2026-11-30, Asia/Bangkok. Branch `compute/phase3b`.
**Engineering PASS for the authorized private/free GPU smoke and end-to-end import.
Voice Quality Approval PENDING Owner listening.** No push or merge.

## Actual execution and authentication

The existing OS-priority dotenv loader reads backend-only `KAGGLE_API_TOKEN` and `KAGGLE_USERNAME`.
CLI **2.2.5 / SDK 0.1.38**, isolated in `AVS_ASSETS_DIR/envs/kaggle`, supports the new token format.
Authenticated token introspection returned **nguynhuanhti**. No credentials were embedded in the notebook,
SDK responses, audio manifests, frontend or logs. Missing/invalid credentials do not prevent app startup;
Configured, Authenticated and evidence-based Ready remain distinct. Failed explicit reauthentication clears
the current authentication/Ready claim. Merely starting the app never calls Kaggle or Gemini.

One private notebook, version **1**, completed successfully:
[AVS Turbo smoke](https://www.kaggle.com/code/nguynhuanhti/avs-turbo-smoke-181970e3-20261130).
Its privacy and uploaded source SHA were verified through the authenticated version API. It uploaded
312,177 bytes: a curated 61-file source/pin archive and two authored segments, both
“Mai nhìn dòng sông rồi khẽ mỉm cười.” No production story, `.env`, Gemini key, local audio, database,
Python environment or model weights were uploaded. The decoded archive was separately inspected and hashed.

Before dispatch: 108,000 s free allowance, zero used/reserved, pay-to-scale **false**.
After completion: **218.76 s used**, zero reserved, pay-to-scale **false**, refresh 2026-12-05T00:00:00.
This is the observed account ledger, not an assumption that every account has 30 hours. Exactly **one**
authorized session was reserved durably before submission; remaining authorization is **zero**.
No replacement GPU session, paid service, Modal, new model family, training or extra Gemini call occurred.

Allocated shape `NvidiaTeslaT4`; actual CUDA model device **Tesla T4**, CUDA **12.8**. Only GPU 0 was used
and sampled (14,912 MiB reported free before load); no multi-GPU or tensor-batch speed claim.
All **165 parameter tensors / 123,977,664 parameters** were verified CUDA, dtype `torch.float32`.
Backend **pytorch-cuda-fp32-onnx-codec-v1** uses CUDA backbone/acoustic inference with the CPU ONNX codec;
it refuses CPU fallback. One model load served two sequential items, batch size one.

Pinned identity: VieNeu Turbo revision `61b85e3d937fbbacb387714180e8182823512523`, SDK 3.8.5,
voice `turbo-ngoc-huyen`, default sampling. GPU weights are a distinct 247,974,928-byte safetensors file;
all seven reviewed remote model assets total **293,062,698 bytes**. No GPU weights were downloaded locally.
The source, model, runtime and cohort hashes are in [sanitized validation](evidence/kaggle-live/validation.json).

The current Kaggle image runs Python 3.13. The bootstrap used hash-verified standalone **Python 3.11.18**,
PyTorch **2.8.0+cu128**, Transformers **4.57.6**, G2P **0.9.1** and the reviewed frozen Linux lock.
The full hash-locked closure installs with `--no-deps` to retain upstream's explicit NCCL override.
Actual server image digest is recorded in the session evidence. Public dependencies/model files installed
only in temporary remote storage; notebook outputs contain artifacts/diagnostics only.
Timeouts: provider 1,800 s, outer child 1,650 s, setup 1,200 s, inference 300 s. Resource guards unchanged.

## CPU versus GPU: measured results

Same two authored sentences, Ngọc Huyền identity, repository revision and compatible default parameters.
CPU measurements are the retained Phase 3B cold/warm run, not a new CPU generation. Filesystem cache was
not flushed. GPU safetensors versus CPU ONNX, G2P 0.9.1 versus 0.11.0 and different runtimes/numerics mean
this is a bounded backend comparison, not a controlled hardware-only speedup experiment. Turbo has no
supported deterministic seed; generated audio duration differs.

| Measurement | CPU ONNX | Kaggle CUDA + CPU codec |
|---|---:|---:|
| Initialization/model load | 3.858 s | 9.001 s |
| First inference / audio | 1.905 / 2.16 s | 2.226 / 2.32 s |
| Warm inference / audio | 1.717 / 2.24 s | 1.697 / 2.32 s |
| First / warm RTF | 0.882 / 0.766 | 0.960 / 0.732 |
| Two-item inference / audio | 3.622 / 4.40 s | 3.924 / 4.64 s |
| Combined inference RTF | 0.823 | 0.846 |
| Inference throughput (audio seconds / second) | 1.215 | 1.183 |
| Worker CLI wall | 8.303 s | 13.097 s |
| Whole local batch-call wall | 9.527 s | See remote breakdown below |
| Host OS peak RSS | 1,135,509,504 B | 1,998,209,024 B |
| Sampled CPU worker-tree peak RSS | 1,154,097,152 B | Host OS peak above |
| Peak Torch allocated VRAM | N/A | 515,592,192 B |
| Peak sampled whole-device VRAM | N/A | 711,983,104 B |
| Maximum sampled GPU utilization | N/A | 38% |

GPU initialization includes SDK/Torch imports and hash verification, so its scope is broader than the
CPU adapter model-load timer. GPU utilization uses 59 samples at 0.2 s intervals, not an average or a
guaranteed capture of every transient peak. Torch allocation and device-wide memory are different metrics.
The warm difference is small; this smoke **does not establish a meaningful GPU speedup**. It also does
not establish long-form GPU stability, sustained throughput, better prosody or better voice quality.

| Remote stage | Observed wall |
|---|---:|
| Notebook upload/API acknowledgement | 4.839 s |
| Remote dependency/model setup | 179.720 s |
| Complete remote notebook process | 193.875 s (includes setup/inference) |
| Download SDK call | 21.033 s |
| First native result import | 150.508 s |
| Submit reservation → audio available in Quality Lab | **627.840 s** |
| Recollect existing completed session | 0.211 s; no remote call |
| Re-import identical local result ZIP | 10.338 s; no generation |

The observed 10 min 28 s E2E includes queueing, status polling/operator orchestration, setup, transfer,
local validation/QC/export and the first historical-job recovery scan. Overlapping stage timers must not
be added. E2E RTF is 135.31 against 4.64 s raw audio; measured generation throughput above excludes setup.
The recovery scan was then restricted to the transfer's job IDs, preserving global startup recovery.
The measured duplicate import validates that fix; it is not substituted for the original first-import time.
No optimized fresh-first-import or sustained batch performance claim is made without another authorized run.

## End-to-end delivery and recovery

Local request → private dispatch → version-bound status/source verification → CUDA inference → authenticated
download → SHA-256/size validation → segment/voice/model/runtime checks → native claim/atomic finalization
→ export → existing Quality Lab **PASS**. Download contains 15 manifested files / **817,042 bytes** plus the
delivery manifest; logs, raw telemetry, two WAV/receipt pairs and `result.zip` were retained.
Model weights and the temporary remote environment are absent from outputs.

Transfer `181970e3460dbe2ef526f3547cbab2ba`, request SHA
`0ad42906117e2a86c80235665eb2f932c10e409168c73abf49a12e066d26a99f`.
Both native jobs succeeded with **one attempt each**. Each 48 kHz mono PCM16 segment is 2.32 s;
the assembled export is **4.84 s**, including the configured pause. SHA-256:
`3299e8df4d606cbcdf3eaab061fc72d63f66821f12f2800c7dde49deb120081d`.

Download supports checked Range resume, atomic `.part` promotion, valid-file reuse and quarantine of
corrupt partials. Regression simulates interrupted downloads/Range ignored, ambiguous submit response,
restart, failed authentication and corrupt/identity-mismatched bundles. Network interruption was tested
with fixtures; no artificial disconnect or rerun of the sole real GPU session was introduced.
Repeated actual collect/import creates **zero jobs/attempts/versions/audio files**, preserving all committed
audio hashes/mtimes. Native import revalidates and refreshes staging file timestamps/project `updated_at`;
it does not overwrite committed synthesis artifacts. Twelve other study transfers / 88 items stay local.

Settings now provides explicit auth/quota verification, bounded submission, notebook progress, download/
import and diagnostics. READY requires actual CUDA evidence and successful native audio import; a manually
supplied unverified ZIP cannot promote it. GPU execution history is separate from current authentication,
quota availability, supported controls and Owner quality approval. The consumed authorization disables Submit.

## Listen and review

Current review build: **http://127.0.0.1:7869/settings**.
[GPU smoke in Quality Lab](http://127.0.0.1:7869/quality?run=5c9004643fe5f95e979811d4d46cf7d8).
[Direct GPU audio](http://127.0.0.1:7869/api/v1/projects/431f0e60ee5bc94554c5b8ca7ff5bc31/exports/5c1c29146ac549dc91afb7cf169a14a2/narration.wav).
Local WAV: `AVS_ASSETS_DIR/productions/431f0e60ee5bc94554c5b8ca7ff5bc31/exports/5c1c29146ac549dc91afb7cf169a14a2/narration.wav`.
Raw metrics/logs: `AVS_ASSETS_DIR/transfers/kaggle-live/181970e3460dbe2ef526f3547cbab2ba/download/`.
Browser screenshots and gate logs: `AVS_ASSETS_DIR/evidence/kaggle-live/`.
Browser playback was tested; no human listening judgement or winning configuration was fabricated.

## Regression, preservation and security

- `python -m pytest -m 'not integration' -q`: **191 PASS**, 5 integration cases deselected, 392.17 s.
  One expected duplicate-ZIP fixture warning. Previous installed Nano integration remains recorded; no
  fresh local CPU synthesis during this closeout. The real Kaggle CUDA/native-import integration passed.
- Playwright on isolated fixture: **15 PASS**, 4 opt-in cases skipped, 1.4 min. Actual GPU-audio playback
  on the final preview: **1 PASS**, 8.7 s, desktop/mobile check; no browser remote dispatch.
- Ruff check/format entire repository: PASS, 121 files. Prettier, TypeScript and Vite: PASS.
- All **1,488** WAVs at live-session start preserve SHA-256 **and mtime**; this includes the earlier
  1,109 baseline. Current **1,499** WAV paths include 11 new download/staging/native/export copies of
  only two generated segments. No duplicate generation, audio deletion, DB reset or Owner process shutdown.
- Both SQLite integrity checks: `ok`. Only the authorized GPU production, its two reserved jobs and its
  transfer progressed; new attempt rows and Kaggle/Quality Lab records were added. Existing ratings,
  approved dictionaries/plans, Gemini cache/ledger, voice/model registries and CPU validations preserved.
- `.env` byte hash unchanged, ignored; only `.env.example` tracked. Private scan of 14 distinct credential
  values across source/builds/logs, SQLite, ZIP members and Git history: zero findings. Decoded uploaded
  source additionally verified. No values printed. Current security evidence records audited commit count.
- Storage checkpoint: **6,116,881,710 bytes** logical assets, **31,320,436,736 bytes** free disk,
  phase-3 growth **2,312,156,321 / 3,221,225,472 bytes**. Evidence copies can slightly increase final use;
  final exact resource snapshot is in validation JSON. All storage/RAM guards remain unchanged.

Local milestones: `69b788c` adds the bounded live flow/pins; `5b67c46` records post-live compatibility/
recovery/UI regression fixes, followed by this documentation/evidence checkpoint. No push/merge. The canonical main
deployment and Owner's prior servers remain untouched; use port 7869 for this review build.

## Remaining limits and next work

No current engineering blocker for this one smoke. Owner listening/Voice Quality Approval is pending.
This authorization is consumed; further remote runs require a new explicit scope/allowance. Existing CPU
studies remain available; the prepared 88-item GPU studies were not uploaded. Future approved work should
first compare longer representative same-content CPU/GPU runs, then amortize setup through model reuse,
measure fresh-import timing and inspect pronunciation/prosody feedback. Keep current voice/model pending
listening evidence; this result supplies no basis for changing models or starting fine-tuning.

The historical pre-live checkpoint below is retained for provenance and is superseded by this closeout.

---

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
