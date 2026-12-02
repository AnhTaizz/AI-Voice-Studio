# Phase 4 merged — release closed for Owner use (2026-12-02)

[PR #2](https://github.com/AnhTaizz/AI-Voice-Studio/pull/2) merged with history-preserving merge commit
`a947ed97e44f13b476ce57894a6896f15232f8c2`. Verified parents: canonical base
`0a6cf2ca2cc5320a77efb1d275ca70dd02eda36b` and approved release head
`8ea6f7ce3ea5cbb95d12f70d8fcc41eb756c6787`. Canonical local main fetched and advanced by fast-forward
only; no reset/force. Merge tree equals the approved release tree. Subsequent closeout changes are docs only.

Pre-merge PR OPEN/MERGEABLE/CLEAN, exact refs and clean working tree verified. Owner merge authorization
is explicit in this session; no outstanding GitHub reviews/checks. Repository has no CI checks configured.
The approved source has 236 regression PASS / 5 opt-in SKIP, 9 browser PASS and lint/type/build PASS;
these are inherited release-head results, not a new full-suite run after merge.

Conditional Turbo preset smoke: **NOT_RUN / BLOCKED_RESOURCE**, 1,969,516,544 B (~1.83 GiB) available at
recorded gate versus 2 GiB required (an earlier check was ~421 MiB). No worker dispatched, WAV produced,
RAM guard lowered or Owner application closed. This is not an inference PASS; no new code blocker found.

Post-merge verification: SQLite integrity OK (registry v3 / production v2), all 1,780 old WAV hash/size/mtime
unchanged, zero new WAV, zero SQLite row changes; dictionary/ratings/corpus/.env/staging WIP preserved.
Historical/research branches and all budget ledgers retained. Phase 4 grant active, ~4.06 GiB working
headroom, ~17.62 GiB disk free at verification; minimum 10 GiB reserve remains enforced.

13 read-only HTTP checks PASS (200/206): Voice Library 37 voices, Corpus Manager fixture profile with
2 transcript clips / 1 snapshot, STT installed-local status, Quality Lab succeeded pilot, Production
Workspace 25/25 segments and original/repair WAV range playback. Corpus reviews/training rights remain
pending; engineering fixture is not a real consented custom voice. The canonical app process was retained:
its source is byte-identical to merged main; no cold restart was needed or claimed under low RAM.

Use [AI Voice Studio](http://127.0.0.1:60815/create), [Voice Library](http://127.0.0.1:60815/voices),
[Quality Lab](http://127.0.0.1:60815/quality), [pilot Workspace](http://127.0.0.1:60815/projects/6a4ca5b1c2cf459f9929604691b4b490)
and [practical user guide](USER_GUIDE.md). Local evidence: workspace parent
`.local/voice-studio/phase4-merge-20261202/` (backups, smoke gate, main verification and preservation).

**Feature expansion stopped for Owner use/listening.** Sampling/pause defaults unchanged; Pilot V2 NOT_CREATED
until Owner chooses candidate/pause. Remaining: RAM for synthesis; custom voice BLOCKED_INPUT; naturalness,
STT correction and commercial rights PENDING; sustained 60-minute production unverified. Qwen ARCHIVED/
NOT_SELECTED, VoxCPM2 DEFERRED. No downloads, remote GPU, fine-tuning, costs or deletion in closeout.
Earlier state entries below are historical and superseded by this closeout.

---
# Phase 4 integration release (2026-12-02)

Owner authorizes integration branch push/PR and additional 4 GiB working storage; merge remains forbidden.
Canonical main `0a6cf2c`, source inherited `5bff386`; feature checkpoint `3a7a586` preserved. ADR 0043 adds
an optional explicit hash-bound Phase 4 grant, retaining historical ledgers and old unused headroom.
Active ceiling 11,320,918,157 B; ~4.06 GiB working headroom; >=10 GiB actual disk reserve and overall cap
remain. Baseline V2 reservation PASS; no V2, candidate/pause choice, sampling/default change or model run.

Release verification: 236 regression PASS / 5 opt-in skips, 9 isolated browser PASS; lint/type/build PASS. All 1,780 WAV/.env/staging and SQLite rows preserved. See [release report](PHASE4_INTEGRATION_RELEASE.vi.md), [storage grant](PHASE4_STORAGE_GRANT.md) and
[updated practical user guide](USER_GUIDE.md). Qwen ARCHIVED/NOT_SELECTED; VoxCPM2 DEFERRED. Custom-human
voice quality/rights and naturalness acceptance remain pending. Earlier entries below are historical.

---
# Phase 4 stable consolidation / Pilot V2 preparation (2026-12-02)

Local integration branch `integration/voice-phase4-stable-20261202` starts at source `3a7a586`.
Canonical main remains `0a6cf2c`; feature checkpoint preserved. No push/PR/merge, implementation/default
change, model execution or Pilot V2. Seven commits / 68 changed files reviewed, additive migration and
local API/credential/consent/artifact boundaries retained. Qwen ARCHIVED/NOT_SELECTED; VoxCPM2 DEFERRED.

Fresh verification: 221 regression PASS / 5 opt-in skips (399.77 s), 9 isolated browser PASS (1.4 min),
Ruff lint/format, changed frontend format, TypeScript and Vite build PASS. Nine unrelated historical
frontend formatting warnings remain. Real custom-human validation and naturalness acceptance still pending.
All six candidate/pause groups have no Owner choice; no automatic winner, pause or temperature .70 default.

V2 baseline export preflight needs 97.37 MiB vs ~60.95 MiB remaining cap. No V2 export/apply; existing
WAVs/versions/feedback/database/.env/staging are preserved. Storage inventory/budget is a proposal only;
existing guards/caps remain. See [consolidation report](PHASE4_STABLE_CONSOLIDATION.vi.md),
[integration/PR plan](PHASE4_INTEGRATION_PLAN.vi.md), [storage budget](PHASE4_STORAGE_BUDGET.vi.md)
and [Pilot V2 workflow/listening links](PILOT_V2_PREPARATION.vi.md). Earlier entries are historical.

---
# Phase 4C.2 — Complete speech candidates and explicit repair workflow (2026-12-02)

Inherited `8a271e9`; `feature/vieneu-custom-voice`, canonical main `0a6cf2c`, no push/merge.
Four complete real Turbo candidates now await Owner listening. Segment 12 first reused retained 5.20/6.48 s
WAVs and generated only the missing 1.60 s chunk; complete C12 is 13.61 s. Then one-factor temperature
.80→.70 full-text trials completed: D12 13.22 s, D16 14.63 s, D19 14.40 s. 4/4 new TTS calls valid, no
retry; a composed native job is tracked separately. Same spoken text/phoneme chunks/voice/reference,
no spelling hacks. Peak new worker RAM ~1.39 GiB, D RTF 1.577/1.656/1.617. Naturalness/repair success
PENDING_OWNER_LISTENING; public API returns post-codec waveform only, root cause not established.

Explicit workflow now connects timestamp mark → selected segment candidate → listening choice → separate
apply → native version/export → restore old version. Source hashes/current SHA/model/reference validated;
other segments and old exports/versions preserved; later export rebuilds timestamps/SRT. No automatic
production approval, pilot V2, default pause change or Owner choice. The six saved pause A/B WAVs remain.

- [Segment 12: A / completed C / temperature .70](http://127.0.0.1:60815/quality?run=7945a43660e9583a3b7d62804f3dfb47)
- [Segment 16: A / temperature .70](http://127.0.0.1:60815/quality?run=9a1b1fa91bb8b241fd6aab4e3b0ef1d3)
- [Segment 19: A / temperature .70](http://127.0.0.1:60815/quality?run=c252b9e71648d78984f6a3a9d14af022)
- [Full Phase 4C.2 report](SPEECH_REPAIR_PHASE4C2_REPORT.vi.md), [ADR 0042](SPEECH_REPAIR_PHASE4C2_DESIGN.md).

221 offline PASS / 5 opt-in skips; 9 browser PASS including missing Corpus case and selective repair
E2E/rollback. Lint/type/build/live 6-run/13-artifact playback/SHA/seek/mobile PASS. 1765 old WAV paths
unchanged; .env/staging/dictionary/ratings/project history preserved. Growth ~15.91 MiB, ~60.95 MiB left
in phase-3 cap: further 64 MiB native synthesis reserve / long pilot export may be BLOCKED_STORAGE.
No new downloads, GPU remote, fine-tuning, paid services. Commercial rights PENDING; Qwen ARCHIVED,
VoxCPM2 DEFERRED. Earlier sections below are historical.

---
# Phase 4C.1 — Natural narration repair, partial resource-bound result (2026-12-02)

Inherited `478696d`, branch `feature/vieneu-custom-voice`; canonical main remains `0a6cf2c`, no push/merge.
Owner hears acceptable Ngoc Huyen timbre but unnatural pauses/intermittent split syllables. No naturalness
winner, default change or pilot V2. **Pause/listening workflow complete; full C/D regeneration BLOCKED_RESOURCE.**

RCA: four `hơn` in segments 12/16/19, NFC/unchanged spoken text, empty dictionary provenance, no Director
plan, whole-word internal chunks and phoneme `hˈəːn`. All 25 raw segment PCM streams are frame-exact in
the original pilot. Legacy assembly adds .35 s despite source silence; SDK inner join already credits
silence and does not trim/fade in this path. Decoder vs codec/syllable realization remains unresolved;
sampling is not a proven cause. Whisper spells all four words correctly despite Owner's auditory report.

Three short retained-PCM A/B pairs (6 new assembled WAVs), with experimental adaptive-semantic-v2:
12→13 quiet .68→.42 s; 16→17 .69→.65; 19→20 .70→.65. No source frames removed, no long pilot rerender.
Paragraph-first exact-text segmentation is opt-in. Two partial C chunks (5.20/6.48 s) were generated and
retained before guard refused the final piece (2010 <2048 MiB available). They duplicate baseline internal
normalized chunks/phonemes, so no demonstrated segmentation advantage. **0 complete new candidates**;
temperature .70 D trials NOT_RUN. No spelling workaround, automatic voice winner or production rewrite.

Read-only pinned CPU INT8 ASR/QC on 3 raw segments produces advisory suspects, never rejection or truth.
Quality Lab now stores checksum/timestamp/segment-bound listening marks with replay, independently from
choosing a preferred variant. New artifact routes validate checksum/root; feedback never approves production.

- [Pause A/B 12–13](http://127.0.0.1:60815/quality?run=d35f38c07a16218e12fffaa18499abd7)
- [Pause A/B 16–17](http://127.0.0.1:60815/quality?run=cca7f4500ab59ad83e337e330c1b9dbf)
- [Pause A/B 19–20](http://127.0.0.1:60815/quality?run=0dc66fb1326cea448640030f6a5d4fa5)
- [Raw 12 / estimated word focus](http://127.0.0.1:60815/quality?run=7945a43660e9583a3b7d62804f3dfb47)
- [Full report / all raw links](NARRATION_REPAIR_REPORT.vi.md), [ADR 0041](NARRATION_REPAIR_DESIGN.md).

220 offline PASS / 5 opt-in skips; 3 final repair tests PASS. Browser 7 PASS + one import timing failure,
that case rerun alone PASS without source change. Lint/type/build and live playback/SHA/mobile/seek PASS.
Existing RAM/storage/safe-loader guards remain; no downloads, GPU remote, fine-tune, paid services or
model TTS expansion. Commercial voice rights PENDING; Qwen ARCHIVED/NOT_SELECTED; VoxCPM2 DEFERRED.
Earlier sections below are historical.

---
# Phase 4C — STT local and Turbo long-form listening (2026-12-01)

Branch `feature/vieneu-custom-voice`, inherited `2198017`; canonical main remains `0a6cf2c`. No push/merge.
One pinned local STT engine installed and verified: faster-whisper 1.2.1 / multilingual Whisper Base,
CTranslate2 CPU INT8. 24 URL/SHA-pinned Windows CPython 3.11 packages; native CT2 weights/tokenizer
147882941 B verified; pip check/import and real Vietnamese/auto inference PASS. No audio API, Torch
checkpoint loading or implicit downloads. Durable clip tasks, bounded timestamps, checksum/runtime cache,
partial receipts/resume and Owner/manual-edit-preserving adoption extend the existing Corpus Manager.

Real engineering fixtures: 2 clips / 17.78 s, no human/clone/training consent. First worker 17.547 s,
peak sampled 326250496 B; final shared-dependency runtime 7.813 s / 343101440 B (2 vi clips), auto 7.312 s.
Base WER 37.5% and 23.7% on these synthetic clips: manual correction/listening REQUIRED. No automatic
approval or training-ready state. Existing 2 GiB STT/Turbo / 3 GiB enrollment guards and storage caps intact.

Real Turbo Ngoc Huyen baseline pilot: 25/25 segments; kill after 3 receipts and explicit resume preserved
completed hashes. One-segment regenerate PASS after Owner freed RAM, other 24 unchanged and prior audio
version retained. Final WAV/SRT **356.47 s**, native PCM16 48 kHz, technical QC PASS / clipping 0. Segment
inference RTF 1.844 before regeneration; final assembled artifact RTF 1.786 including pauses. Peak sampled
RAM 2005385216 B (~1.87 GiB), GPU false. No rerender of old studies, no winner or baseline change.

- [Long-form listening pilot](http://127.0.0.1:60815/quality?run=6933345c667f3444f3dd51a8882c1ccb)
- [Library / Corpus / STT](http://127.0.0.1:60815/voices)
- [Pause A/B](http://127.0.0.1:60815/quality?run=20b2b655a23ad6db579abf236935fcb1) · [sampling](http://127.0.0.1:60815/quality?run=3223e9a2c668a6e839ff8d73dc9573fb)
- [Phase 4C report](SPEECH_PHASE4C_REPORT.vi.md), [usage guide](SPEECH_CORPUS_GUIDE.vi.md),
  [ADR 0040](SPEECH_PHASE4C_DESIGN.md), [integration plan awaiting Owner approval](PHASE4_INTEGRATION_PLAN.vi.md).

217 offline cases verified PASS / 5 opt-in skips (200 final full-run PASS + 17 long-temp failures rerun
with short temp all PASS); 4 targeted PASS and 8 browser PASS,
including duplicate-key UI regression. Final runtime/cache-task reload and preservation evidence in report.
Storage growth cap has ~95.2 MiB left; new import/study reservations may be BLOCKED_STORAGE; no cap changes.
Custom human voice BLOCKED_INPUT; training NOT_AUTHORIZED/NOT_RUN. Official Turbo preprocessing schema
validated as a readiness report only. Commercial voice rights remain PENDING. Qwen ARCHIVED/NOT_SELECTED,
VoxCPM2 DEFERRED. Earlier sections below are historical.

---
# Phase 4B — Corpus Manager and Turbo studies (2026-12-01)

Branch `feature/vieneu-custom-voice`, inherited `92da07e`; main remains `0a6cf2c`. No push/merge.
Corpus UI extends the existing library: multi-file/deduplicated import, editable silence suggestions,
versioned recuts, manual transcript/style/language/speaker review, approved unique duration, immutable
reviewed snapshots and verified portable JSON/JSONL/WAV ZIP export. Generic corpus stays engine-independent.
STT NOT_INTEGRATED after source/license/resource survey; manual editing works. Future training/LoRA/
checkpoint contract prepared; training NOT_RUN. Consented custom human voice remains BLOCKED_INPUT,
with unchanged 3 GiB enrollment / 2 GiB Turbo RAM guards; GPU custom enrollment research only.

Actual local Turbo Ngoc Huyen: **4 new sampling WAVs**, one model load (5.247 s), worker wall 35.450 s,
RTF 1.642, peak RAM 1373237248 B, GPU false. Separate **2 pause A/B exports** reuse the same retained raw
PCM (86.91 vs 86.22 s). All six are available in Quality Lab; no default change or winner selected.
Validation: 213 offline PASS/5 opt-in skips; 8 browser PASS; live read-only playback/SHA checks PASS;
Ruff/changed-file Prettier/TypeScript/build PASS. Final preservation: 1606/1606 old WAVs unchanged,
34 new paths (1640 total), zero old database rows changed/deleted; .env/staging match; SQLite integrity ok.

- [Voice Library / Corpus Manager](http://127.0.0.1:60815/voices)
- [Pause A/B](http://127.0.0.1:60815/quality?run=20b2b655a23ad6db579abf236935fcb1)
- [New sampling audio](http://127.0.0.1:60815/quality?run=3223e9a2c668a6e839ff8d73dc9573fb)
- [Phase 4B report](CORPUS_PHASE4B_REPORT.vi.md), [ADR 0039](CORPUS_PHASE4B_DESIGN.md),
  [recording guide](CUSTOM_VOICE_RECORDING_GUIDE.vi.md), [training contract](TRAINING_READINESS_CONTRACT.md).

Qwen ARCHIVED/NOT_SELECTED, VoxCPM2 DEFERRED. Earlier sections below are historical.

---
# Phase 4A.1 — Custom Voice Enrollment (2026-12-01)

Branch `feature/vieneu-custom-voice`, inherited `21a1f83`; canonical main remains `0a6cf2c`, no push/merge.
All four pinned enrollment assets installed and SHA-verified (116287748 bytes), CPU SDK import PASS.
Existing workflow now supports explicit enrollment, one-load/four-text preview batches, reviewed default
references, direct corpus playback/review, language metadata and readiness statistics. No automatic approval.
Actual custom human voice remains **BLOCKED_INPUT**. Technical encoder smoke was **BLOCKED_RESOURCE**
before weights loaded (3003203584 available < 3221225472 required); guards unchanged. Real Turbo preset
smoke PASS: 2.24 s WAV, RTF 1.822, sampled peak RAM 1151033344 B, no GPU. GPU custom NOT_INTEGRATED.
Validation: 209 offline PASS/5 opt-in skips, final custom 18 PASS, backend guard 6 PASS, browser 7 PASS;
Ruff/changed-file Prettier/TypeScript/build PASS (11 untouched baseline formatting warnings). All prior WAV/data protected; see detailed preservation caveat/report.
Voice Library: **http://127.0.0.1:60815/voices**. Qwen ARCHIVED/NOT_SELECTED; VoxCPM2 DEFERRED.
[Phase 4A.1 report](CUSTOM_VOICE_PHASE4A1_REPORT.md), [ADR 0038](CUSTOM_VOICE_ENROLLMENT.md).

The Phase 4A section below is historical and superseded where Phase 4A.1 differs.

---

# Phase 4A - VieNeu custom voice and corpus foundation (2026-12-01)

`feature/vieneu-custom-voice` starts from canonical main `0a6cf2c`, which is not pushed/merged or reset.
Owner selected VieNeu Turbo; Nano remains the light preset preview engine. Qwen is ARCHIVED / NOT_SELECTED,
VoxCPM2 DEFERRED; all R4 audio/evidence/history and branches are retained. No new TTS models or training.
Phase 4A extends the existing registry/library/production/Quality Lab with consented audio import, QC,
versioned references, manual corpus transcripts and immutable snapshots. Owner confirmed no consented
recording is available: actual custom cloning/listening is BLOCKED_INPUT; reference encoder assets are
also not installed. Fixture engineering validation and real preset regression are reported separately.
Validation: 201 offline PASS / 5 opt-in skips; final custom suite 12 PASS; relevant browser flows,
Ruff/TypeScript/build PASS. Real Nano PASS, real Turbo resource-skipped with guard intact. Overall real
custom-voice readiness is PARTIAL (BLOCKED_INPUT/BLOCKED_BACKEND), not voice-quality approval.
Owner UI: http://127.0.0.1:60815/voices.
See [Phase 4A report](CUSTOM_VOICE_PHASE4A_REPORT.md) and [ADR 0037](CUSTOM_VOICE_PHASE4A_DESIGN.md).

---

# Repository consolidation candidate — 2026-11-30

`integration/voice-stable-20261130` preserves the 12 engineering commits through `62b860a`;
Owner approval pending before merge/publication. Current checks: 191 offline PASS, 15 mock browser
PASS / 4 opt-in skipped, migration/build/quality gates PASS. Main remains `7c5af173`; no push/merge
or new CPU/GPU/model execution. Phase 3C/VoxCPM2 stays separate and DEFERRED; see the
[integration audit](REPOSITORY_CONSOLIDATION_AUDIT.md) and [alternatives](VOICE_ALTERNATIVES_CLOSEOUT.md).

---

# Historical project state — Kaggle live closeout, 2026-11-30 (Asia/Bangkok)

Branch `compute/phase3b`: **Engineering PASS for one authorized private/free Kaggle GPU smoke and local
Quality Lab import. Voice Quality Approval PENDING Owner listening.** Local commits only, no push/merge;
canonical main `7c5af173` and existing Owner servers unchanged.

Kaggle token authenticated as `nguynhuanhti` using CLI 2.2.5 / SDK 0.1.38 and the existing OS-priority
dotenv loader. One private notebook v1 completed on **Tesla T4 / CUDA 12.8**. All model parameters verified
CUDA; Turbo FP32 backbone/acoustic with CPU ONNX codec, original pinned revision/Ngọc Huyền identity,
one load/two authored segments. Native SHA/QC/segment identity validated; both jobs succeeded once.
Only the minimal source/pins/synthetic request were uploaded. No paid compute, Modal, training, new model,
production story, Gemini call or credential transfer. Quota after: 218.76/108,000 s used, zero reserved,
pay-to-scale false. **Zero authorized sessions remain**; no automatic dispatch or rerun.

Cold initialization 9.001 s (broader scope than CPU load); first/warm inference 2.226/1.697 s, 4.64 s raw
audio, combined RTF 0.846. Torch peak VRAM 515,592,192 B; sampled whole-device peak 711,983,104 B;
host OS peak RSS 1,998,209,024 B. Tiny smoke shows no meaningful speedup versus retained CPU baseline.
Remote setup 179.720 s, observed submit-to-Quality-Lab 627.840 s includes polling/orchestration and first
historical recovery scan. Recovery is now scoped per transfer. Duplicate collect/import 0.211/10.338 s,
no new attempts/versions/audio; these are not replacement fresh-first-import measurements.

Final gates: **191 offline PASS**, **15 isolated browser PASS + 1 real GPU-playback browser PASS**;
Ruff (entire repository), Prettier, TypeScript and Vite PASS. Real GPU inference/import PASS. Prior Nano
integration retained, not rerun this turn. All **1,488** start-of-session WAV hashes/mtimes preserved;
**1,499** current paths include download/staging/native/export copies of two new segments. SQLite integrity
`ok`, unrelated records/ratings/dictionaries/cache/credentials preserved. `.env` ignored/unchanged,
private source/history/artifact scans found zero secret leaks. Resource guards unchanged.

Review: **http://127.0.0.1:7869/quality?run=5c9004643fe5f95e979811d4d46cf7d8** and
**http://127.0.0.1:7869/settings**. Export is 4.84 s including pause. Twelve other GPU study transfers /
88 items remain local. No sustained/long-form GPU or voice-quality approval is claimed.
See [full measured closeout and audio paths](PHASE3B_REPORT.md), [operator guide](GPU_RUNNER_GUIDE.md),
[ADR 0026](KAGGLE_LIVE_EXECUTION.md) and [sanitized validation](evidence/kaggle-live/validation.json).

The following pre-live checkpoints are historical and superseded where this closeout differs.

---

# Project state — 2026-11-30 (Asia/Bangkok)

Phase 3B (ADR 0025): **local portable transport/recovery Engineering PASS; overall GPU delivery PARTIAL.
Voice Quality Approval PENDING Owner listening.** Work is on `compute/phase3b`, preserving all five
quality commits at `eb63428`. Main remains unchanged at `7c5af173`; no push or merge.
Final gates: **181 offline PASS**, **14 isolated + 1 cached-real browser PASS**, Ruff/Prettier/TypeScript/
Vite PASS, **1 installed Nano integration PASS**. Review preview: **http://127.0.0.1:7867/quality**.

Manual Kaggle runner/notebook, pinned Linux dependency metadata, safe local CUDA/safetensors loader with
ONNX CPU codec, per-segment resume, strict result import and separate GPU cohorts are implemented.
Thirteen input ZIPs / 90 total items are prepared locally, including a two-item authored smoke.
No Linux installation, weight download, GPU inference, remote upload/dispatch or paid compute occurred.
Kaggle remains **EXPERIMENTAL**; Local GPU/Modal/Colab **NOT_READY**. Owner-imported metrics are unattested,
never an automatic GPU READY signal. Original CPU studies/baselines are not mixed with GPU cohorts.

Actual CPU cold/warm batches passed: Nano load 1.615 s, first/warm inference 1.175/1.550 s; Ngọc Huyền
Turbo load 3.858 s, first/warm 1.905/1.717 s, worker-tree sampled peak 1,154,097,152 bytes. Both batches
reuse 2/2 validated receipts without launching a worker. Normal Nano production integration passed.
After RAM availability increased, all three existing studies completed under unchanged guards:
**14 real exports** across sampling, nine-category storytelling A–E and older A–E; all technical QC PASS.
Storytelling exports are 86.22–88.19 s; longer-trial worker peak reaches 1,645,826,048 bytes. Repeating the
completed studies creates zero jobs/attempts and preserves all export hashes/mtimes; no listening winner.
Short diagnostics do not establish sustained long-form performance or expressive quality.

Owner's one additional synthetic Gemini Direction generation succeeded: **969 tokens, 2.744 s**, schema
and cache validated. The temporary cap was explicitly restored to 5/rolling24h while all six attempt events
were retained. Default local limits remain 1 RPM / 16,000 reserved TPM / 5 attempts; actual Gemini quota
is unknown. No key rotation, paid fallback or real-story transfer. Settings makes local caps explicit.

All pre-phase audio content, approved dictionary/feedback and legacy source data are checked against the
Phase 3B snapshot/backups; authorized study progress and health telemetry are tracked separately.
The original 517 WAV baseline is included in the larger 1,109-file pre-phase audit. No database reset,
audio deletion or Owner application shutdown. One byte-identical Nano cache file had a timestamp refresh
from the explicit integration test. Secrets remain backend-only; `.env` remains ignored.
Final snapshot: 1,109 pre-phase WAV hashes preserved / 1,488 current files including cache/attempt copies;
assets 6,086,863,464 bytes, free 31,398,035,456 bytes, phase-3 growth 2,282,138,075/3,221,225,472 bytes.

See [current results, gates and blockers](PHASE3B_REPORT.md), [portable contract](REMOTE_EXECUTION.md),
[manual GPU smoke procedure](GPU_RUNNER_GUIDE.md) and sanitized [validation evidence](evidence/phase3b/validation.json).
The records below describe earlier checkpoints and are superseded by the Phase 3B evidence above.

## Prior Storytelling Prosody checkpoint — 2026-11-29

Storytelling Prosody / Voice Director Lite (ADR 0024): **Engineering acceptance PARTIAL;
Voice Quality Approval PENDING Owner listening.** Source-bound contextual plans, explicit supported
realization, Quality Lab editing/segment regeneration/structured feedback, nine-category synthetic corpus
and manual-host batch/resume runner are implemented in the existing sprint worktree. No push/merge.
Final gates: **162 offline PASS**, **12 isolated + 1 real cached-Gemini browser PASS**, lint/format/build PASS;
real Nano normal worker + four-item batch PASS. Direction Gemini live/Turbo A–E/GPU remain unvalidated below.
Prior validated Sprint 01 checkpoint is local commit `a1fac38`; main deployment remains `7c5af173`.

SDK 3.8.5 source was traced and matches upstream `2e3532fd65c00fc1862cf8ba89f309899453b4f7`.
Turbo has no verified general emotion/emphasis/direct pace control; `style` is ignored. Nano native speed
changes duration. Four real short Nano WAVs pass technical QC: speed .92/1/1.08 → 2.22/2.05/1.90 s;
model load 5.954 s, worker-tree peak 414.60 MiB. Warm repeat was slower in this run; no long-form inference.
All four batch receipts reused without launching a worker. Separate installed Nano production integration
PASS (129.64 s). Historical 517 WAV hashes/mtimes and old rows preserved; SQLite integrity `ok`.

New Ngọc Huyền storytelling A–E run `2ef4cfcc71584aaef6c2e4191ddb90f4` is **BLOCKED by unchanged RAM
guard** (802/2048 MiB at dispatch); no new Turbo WAV or voice winner. New Gemini Direction is **not live
validated**: unchanged five-attempt local ledger is exhausted, so fixed authorized sample falls back Local
with zero new inference. Actual provider quota remains unknown, independently of the local cap.
GPU is **NOT READY**: upstream PyTorch tokenizer/codec uses `trust_remote_code=True`; safe local loaders,
reviewed Linux/CUDA lock/artifacts and explicit provider dispatch authorization remain necessary.
No guard lowered, new model/dependency downloaded, remote/paid compute, training or real-story transfer.
Post-evidence assets: 5,738,855,901 bytes; free 31,850,524,672 bytes; phase-3 growth 1,934,130,512/3 GiB.

See [sprint report and test evidence](STORYTELLING_PROSODY_REPORT.md),
[capability matrix](TTS_CAPABILITY_MATRIX.md), [GPU readiness](GPU_READINESS.md) and
[design](VOICE_DIRECTOR_DESIGN.md). The records below are prior checkpoints, not new-sprint acceptance.

Environment/Gemini extension (ADR 0023): **Engineering PASS** with backend dotenv autoload (OS priority),
credential filtering, placeholder-only example and Settings Configured/Authenticated/Ready states.
The Owner `.env` remains ignored and unchanged; 20 credential values checked with no source/history/
bundle/log/artifact findings. Only one fixed numbered key was used; no rotation or paid fallback.
Live synthetic Gemini `gemini-3.5-flash-lite` smoke succeeded: **538 tokens, 4.319 s, valid JSON**;
repeat and real-browser use were cache hits with **0 external requests/0 new tokens**.
Validation: **143 offline tests**, **9 isolated browser tests**, **1 real cached-Gemini browser test**,
and **1 installed Nano worker integration** after environment filtering. Four development HTTP400
schema-state refusals are retained; final wire schema is simplified with strict local bounds preserved.
Only the fixed synthetic sample is authorized. Actual stories remain blocked pending separate Owner consent.
The local development ledger retains all five generation attempts; cache/Local remain available while
new requests are locally capped. Kaggle/Modal/CLI dispatch stays disabled; missing credentials are safe.
See [environment/Gemini report](ENV_GEMINI_REPORT.md) and [ADR 0023](ENV_GEMINI_DESIGN.md).

Original Sprint 01 snapshot below predates the Gemini authorization; ADR 0023 above supersedes its
Gemini-disabled statements.

Voice Quality Sprint 01 is implemented in isolated branch **`quality/voice-quality-sprint-01`**, worktree
`E:\Projects\AI\AI-Content-Studio\.local\voice-studio\quality-sprint-01\repo`, from reviewed main `7c5af173`.
No push/merge; main deployment/source remain unchanged. Preview: **http://127.0.0.1:7865/quality**.

Sprint offline/browser **Engineering PASS**: 127 offline tests, Ruff lint/format, TypeScript/Vite build,
5 existing + 2 new isolated browser tests and 1 real existing-audio A/B browser playback test.
Turbo engine inference validation is **SKIPPED/BLOCKED** by unchanged 2 GiB available-RAM guard;
saved A–E/sampling studies have no measured new audio results yet. Owner indicated RAM cleanup;
last observed availability was still below the guard. No model downloads or external LLM/remote compute.

Exact `7510c13d` baseline and actual .35 s pause verified/frozen. Raw-preserving adaptive assembly gives
264.17 → 260.17 s, with A SHA identical to the original. Pronunciation Lab adds compatible scoped candidates,
explicit approval and selective diff/reapply; local/manual JSON only. Production defaults unchanged.
All 517 original WAV hashes/mtimes and old project/draft/voice rows preserved; SQLite integrity `ok`.
Final audit: assets 5,732,911,923 bytes; E free 31,949,381,632 bytes; phase-3 growth 1,928,186,534/3 GiB.
Exact baseline listening run: `90e51553a218d2b23db965b7697e5ad7`.
**Voice Quality Approval remains PENDING Owner listening; no winner or verified pronunciation inferred.**
See [Sprint report and artifact locations](VOICE_QUALITY_SPRINT_01.md), [ADR 0022](VOICE_QUALITY_DESIGN.md)
and [provider survey](QUALITY_PROVIDER_SURVEY.md).

GitHub origin: `https://github.com/AnhTaizz/AI-Voice-Studio.git`; branch **main**.
Initial source publication was explicitly authorized by the Owner on 2026-11-29.
The source snapshot excludes models, audio, databases, environments, cache and secrets;
Voice Quality Approval remains pending Owner listening.

Repository layout refactor: development entry is now **`E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio`**,
inside the multi-project workspace. It links to the sole physical repository at `E:\AI-Content-Studio\AI-Voice-Studio`.
Shared assets remain in place. Prior phase staging/cache and the obsolete workspace copy are archived in
the parent's `.local/voice-studio/archive/20261129`. Only Voice Studio is in scope; no Storytelling changes.
Layout refactor **Engineering PASS**: 110 offline tests; lint/format/frontend build PASS; launchers and
bootstrap reuse verified; all three engines remain READY; existing web sessions respond; Git and all
517 pre-change WAV hashes/mtimes preserved. SQLite integrity `ok`; no models/environments moved or reinstalled.
Validation: [ADR 0021 / layout report](REPOSITORY_LAYOUT.md).

Web redesign **Engineering PASS** (ADR 0020): React/TypeScript interface at **http://127.0.0.1:7864/create**.
Quick creation, long-project editor, voices/compare, dictionary, history/settings, autosave/conflict recovery,
durable tasks and native export are available. Old pages 7860/7863 retained for unsaved text.
Final deployed offline regression: **110 passed**; browser E2E **6 passed** (5 isolated mock/layout + 1 real Nano).
Lint/format/build/dependencies PASS. Real integration **4 passed, 1 skipped**: Turbo lacked 39.60 MiB for
its unchanged 2 GiB guard. Nano/Piper and both real worker/application death + retry tests PASS.
All 179 pre-change WAV hashes and mtimes preserved. No model downloads, paid compute or Git publication.
Assets 4.978 GiB; E free 30.165 GiB; Phase 3 growth 1.435/3 GiB (including web test tooling).
Workspace SQLite v2 (backup before migration), registry v3. Engine/provider contracts unchanged.
Voice Quality Approval remains **PENDING_OWNER_REVIEW**.
See [implementation report and evidence](WEB_UI_REPORT.md), [user guide](USER_GUIDE.md), [ADR 0020](WEB_UI_DESIGN.md).

UX fix 2026-11-29: unnamed forms auto-title from script/file; Vietnamese inline validation preserves drafts; advanced fields collapsed; creation is the default tab. Six new form tests PASS and real Gradio form callbacks PASS (no TTS generated). Existing four-output production_create API preserved; form uses production_create_form. Fixed UI temporarily running at http://127.0.0.1:7863 to preserve the Owner's unsaved browser draft on 7860. [Evidence](evidence/ux-fix-20261129/ui.json).

Phase 3: **P0 Engineering PASS; extended scope Engineering PARTIAL**.
Voice Quality Approval Pending; Production Readiness Pending.

- Workspace/segmentation/dictionary/profile snapshots/segment generation/edit/regenerate/recovery and native WAV/SRT bundles implemented.
- Final 99 tests PASS, 0 skipped, lint/format/dependencies PASS; real callback UI workflow PASS.
- Long actual 675.646 s / 35 segments; medium 155.47 s. Edited 2 segments, preserved 33 SHA/mtime.
- 102 pre-checkpoint WAV files preserved; 3 engines/37 existing previews remain valid.
- Phase 3 growth 0.326/3 GiB; E free 31.31 GiB.
- Browser E2E blocked (host unavailable), MP3/resampling/normalization/advanced polish deferred.
- No weights/dependencies installed, no remote/paid compute/training/push/merge/AI-Storytelling changes.

[Phase 3 report](PHASE3_REPORT.md), [test evidence](PHASE3_TEST_EVIDENCE.md), [Vietnamese user guide](USER_GUIDE.md),
[ADRs](PHASE3_DECISIONS.md). The Phase 2 acceptance below remains historical.

Canonical root: `E:\AI-Content-Studio\AI-Voice-Studio`. Assets: `E:\AI-Content-Studio\AI-Assets\voice-studio`.

**Phase 2A/2B/2C Engineering PASS. Voice Quality Approval: PENDING_OWNER_REVIEW.**

- 3 real CPU engines, 37 verified IDs/previews: Nano 11, Turbo 25, Piper 1. No automated Owner score.
- Library filters/favorites/review history/provenance, selected-voice production, <=5-voice comparison,
  eight-category corpus, CSV/JSON exports. 40/40 configured benchmark cases produced valid WAV.
- SQLite v3 migration preserves jobs. Shared atomic/recovery/cache/worker core; native rates/capabilities,
  file integrity separate from actual engine READY. Nano identities/cache preserved.
- 87 tests passed, 0 skipped; lint/format/3-env dependency gates and live UI PASS.
- Bootstrap twice skipped all installers; no network for valid models; 19 pre-existing WAV hashes/mtime preserved.
- Assets 3.538 GiB logical; Phase 2 growth 0.947/5 GiB; E free 31.65 GiB.
- Owner freed RAM; Turbo passed unchanged 2 GiB guard. Historical Phase 1B resource block explained in report.
- Piper local experiment works; commercial synthetic voice identity NOT_CLEARED. quangdung remains gated;
  KhanhTTS survey only, no download. No remote/paid API/training/push/merge/AI-Storytelling changes.

Read [Phase 2 report](PHASE2_REPORT.md), [ADRs 0015–0017](PHASE2_DECISIONS.md), [MODEL_CATALOG](MODEL_CATALOG.md),
[contracts](CONTRACTS.md) and [quality evidence](evidence/phase2/quality-gate.json).
Phase 1B's [57-test report](PHASE1B_REPORT.md) remains historical; original 0/1A records are retained.

UI `http://127.0.0.1:7860`; restart `scripts/Start-Studio.ps1`.
Preview index: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase2\previews\index.html`.
CSV benchmark: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase2\benchmark-all.csv`.

Next: Owner listening/favorites and Phase 3 segment production with a real 5–10 minute pilot.
Short corpus performance is not long-form validation. Whole-request retry max 3 attempts remains;
no checkpoint/mid-word resume or automatic retries. Commercial clearance and listening approval are separate.
