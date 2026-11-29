# Project state — 2026-11-29 (Asia/Bangkok)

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
