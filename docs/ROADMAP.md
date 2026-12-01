# Roadmap, acceptance and test plan

| Phase | Acceptance criteria | Test plan | Actual status |
|---|---|---|---|
| 0 Architecture & Foundation | Existing content inspected; docs/contracts/ADRs; independent repo, external config/storage; test base | Filesystem/Git inventory, hardware evidence, offline foundation suite | Implemented baseline; see PROJECT_STATE for execution evidence; owner ratification pending |
| 1A Initial vertical slice | Model/voice registries, mock E2E, local contract, one pinned real Vietnamese engine/WAV, measured resources, minimal UI | Offline tests, real ONNX test, UI endpoint smoke | See PROJECT_STATE; no listening approval implied |
| 1B Model & Engine hardening | Validate install metadata, interruption recovery policy, job inspection, engine health/version checks, reproducible setup | Killed-worker/restart cases, corrupt bundle, offline start and fresh setup smoke | Engineering PASS; Voice Quality Approval pending; see PHASE1B_REPORT.md |
| 2A Voice Library | 11 Nano presets, filters/favorites/previews, Owner reviews/provenance | Persistence/UI tests, immutable identity, preview reuse/corruption | Engineering PASS; Owner listening pending; see PHASE2_REPORT.md |
| 2B Multi-engine | Nano + Turbo + Piper, reviewed pins/rights/native capabilities, real smoke | WAV/RAM/VRAM/load/inference/RTF; regression; guard tests | Engineering PASS: 3 real CPU engines, 37 preview presets; quangdung gated, KhanhTTS survey only |
| 2C Voice Comparison | <=5 explicit voices, same text, 8-category corpus, Owner sorting, CSV/JSON | Live UI endpoints; configured corpus; no inferred scores or substitution | Engineering PASS: 40/40 WAV from five configured voices; see PHASE2_REPORT.md |
| 3 Playground & Segment Production | Script segmentation, regenerate only rejected segment, preserve approved hashes, resume/batch; real 5–10 minute pilot | Inject failure mid-script, restart, edit one segment, compare approved hashes; listen to pilot | P0 Engineering PASS; expanded scope PARTIAL. Actual 675.646 s pilot, incremental/recovery + native WAV/SRT verified; browser E2E pending. See PHASE3_REPORT.md |
| 3B Remote Inference | One approved free provider, pinned identity, actual CUDA proof/native import and recovery | 191 offline, 15 isolated + 1 real GPU-playback browser; lint/type/build; one private Tesla T4 smoke | Engineering PASS for bounded free Kaggle smoke/import; 2 segments, one model load, no meaningful tiny-sample speedup. Owner listening and sustained GPU benchmark pending; authorization consumed. See PHASE3B_REPORT.md and GPU_RUNNER_GUIDE.md |
| Voice Quality Sprint 01 | Immutable Ngọc Huyền baseline; raw-preserving adaptive A/B, pronunciation approval/diff, controlled A–E and local/manual intelligence | Original 127 offline/8 browser passes; later Phase 3B regression and actual CPU study/resume evidence | Offline/browser Engineering PASS; original baseline preserved. Phase 3B resolved the saved CPU A–E/sampling RAM blocker; Voice Quality Approval remains pending. See VOICE_QUALITY_SPRINT_01.md and PHASE3B_REPORT.md |
| Environment/Gemini extension | OS-priority dotenv, backend credentials, explicit provider states, free synthetic Text Intelligence and approval-safe knowledge/cache | 143 offline, 9 isolated browser, real cached-Gemini browser + Nano worker, actual live JSON/usage/cache and credential scan | Engineering PASS; Gemini 538 tokens/4.319 s valid live response. Real-story transfer and remote GPU/CLI remain disabled. See ENV_GEMINI_REPORT.md |
| 4 Benchmark & QC | Shared corpus, quality measurements, human reviews, omission/repetition/order/silence/clipping/cutoff/timbre signals | Known-error fixtures; ASR uncertainty; bounded retries→review | Basic signal subset only |
| Storytelling Prosody / Director Lite | Context plans and actual realization, nine-category A–E, structured feedback, safe manual-host runner | Source/probe matrix, offline/browser recovery, real cold/warm Nano/Turbo, saved studies, authorized-only Gemini | Phase 3B: all 3 saved CPU studies completed (14 QC-valid exports), zero duplicate generation on repeat; live Direction PASS (969 tokens, 2.744 s). One short GPU smoke/import now PASS; sustained GPU storytelling comparison remains unvalidated; Owner listening/voice approval pending. See PHASE3B_REPORT.md |
| 5 Voice Cloning | Consented references, validation, versioned clones with provenance | Rights metadata, reference validation, before/after listening/benchmark | Planned; disabled in 1A adapter |
| 6 Fine-tuning Platform | Dataset validation, model-specific adapter/full-state distinctions, compatible resume/transfer, rollback | Small training resume with optimizer/RNG/data cursor, benchmark before/after | Planned; no training |
| 7 Director & Channel Profiles | Per-channel voice/model/language/speed/dictionary/style/output/compute settings | Profile round trip, dictionary precedence, no original-script mutation | Lite contextual plans/explicit realization implemented; richer style/channel control remains planned |
| 8 Long-form Production | Stable 30–60+ minute outputs, full export package and robust recovery | Sustained runs, checksum/provenance audit, listening and export validation | Planned |
| 9 Integration API | Versioned local integration contract for video tools | API schema/versioning, artifact import/export and failure cases | Planned |

Every PASS must link to an actual run. Feature presence alone is not acceptance evidence.
Gradio's local generation endpoint is an implementation detail, not the Phase 9 stable integration API.


## Current Owner-directed sequence (2026-12-01)

| Phase | Scope | Status |
|---|---|---|
| 4A | VieNeu Turbo custom reference voice, existing registry/library workflow, manual corpus and immutable inventory | Foundation retained; superseded by Phase 4A.1 below; see CUSTOM_VOICE_PHASE4A_REPORT.md |
| 4A.1 | Pinned CPU enrollment assets, cached reference reuse, default versions, reviewed corpus and batch previews | Assets + SDK import verified; preset smoke PASS; 209 regression/18 custom/7 browser PASS. Actual human custom BLOCKED_INPUT, encoder BLOCKED_RESOURCE; see CUSTOM_VOICE_PHASE4A1_REPORT.md |
| 4B | Engine-independent Corpus Manager, reviewed portable exports, future training contract; controlled Turbo production studies | Corpus workflow implemented, 213 regression/8 browser PASS; 4 new one-load sampling WAVs + 2 raw-preserving pause A/B exports. STT not integrated; custom human input pending; see CORPUS_PHASE4B_REPORT.vi.md |
| 4C | Local STT corpus workflow and baseline Turbo long-form pilot | CPU INT8 Vietnamese/auto inference PASS, review-safe task/cache/timestamps; 356.47 s real Ngoc Huyen WAV/SRT, resume/regenerate/history/QC PASS. Base accuracy needs manual correction; custom human BLOCKED_INPUT, training NOT_RUN. See SPEECH_PHASE4C_REPORT.vi.md; integration awaiting Owner approval |
| 4C.1 | Natural narration / speech repair on retained Turbo pilot | PARTIAL: raw/assembly RCA, 3 retained-PCM A/B pairs, read-only ASR signals and timestamp/segment feedback delivered. No naturalness winner; C/D complete candidates BLOCKED_RESOURCE; no V2. See NARRATION_REPAIR_REPORT.vi.md |
| 4C.2 | Resume speech candidates and explicit selective repair | 4 complete real candidates, 4/4 new TTS calls valid; Owner listening pending. Native select/restore/export-SRT workflow verified, original pilot/default pause unchanged. 221 regression / 9 browser PASS. ~60.95 MiB storage left; V2 not created. See SPEECH_REPAIR_PHASE4C2_REPORT.vi.md |
| 4D | Single-speaker LoRA, safe loader, grouped splits, explicit training consent and verified checkpoints | Contract/research only; no training or compute authorization |

Turbo is primary, Nano is the light preset preview. Qwen ARCHIVED / NOT_SELECTED, VoxCPM2 DEFERRED.
No further model shortlist expansion in this development round. Historical roadmap entries remain history.
