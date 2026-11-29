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
| 3B Remote Inference | At least one explicit free-compatible provider; same identity/result contract; quota/cost observability | Transfer hash/compatibility, interruption, quota exhaustion, no paid fallback | Planned; no remote calls yet |
| 4 Benchmark & QC | Shared corpus, quality measurements, human reviews, omission/repetition/order/silence/clipping/cutoff/timbre signals | Known-error fixtures; ASR uncertainty; bounded retries→review | Basic signal subset only |
| 5 Voice Cloning | Consented references, validation, versioned clones with provenance | Rights metadata, reference validation, before/after listening/benchmark | Planned; disabled in 1A adapter |
| 6 Fine-tuning Platform | Dataset validation, model-specific adapter/full-state distinctions, compatible resume/transfer, rollback | Small training resume with optimizer/RNG/data cursor, benchmark before/after | Planned; no training |
| 7 Director & Channel Profiles | Per-channel voice/model/language/speed/dictionary/style/output/compute settings | Profile round trip, dictionary precedence, no original-script mutation | Planned |
| 8 Long-form Production | Stable 30–60+ minute outputs, full export package and robust recovery | Sustained runs, checksum/provenance audit, listening and export validation | Planned |
| 9 Integration API | Versioned local integration contract for video tools | API schema/versioning, artifact import/export and failure cases | Planned |

Every PASS must link to an actual run. Feature presence alone is not acceptance evidence.
Gradio's local generation endpoint is an implementation detail, not the Phase 9 stable integration API.
