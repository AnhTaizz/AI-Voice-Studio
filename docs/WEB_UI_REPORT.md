# Web interface implementation — 2026-11-29

Owner-approved presentation redesign, ADR 0020. Rollout URL: **http://127.0.0.1:7864/create**.
Old pages on 7860/7863 remain running to protect the Owner's unsaved text.
**Web UI Engineering PASS. Voice Quality Approval PENDING_OWNER_REVIEW.**

## Delivered

- Light Vietnamese React/TypeScript interface: Create, Projects, paragraph editor, Voice Library,
  Compare, Pronunciation, History and Settings. Single persistent audio player; desktop voice panel,
  compact voice selector and settings dialog on narrow screens. Native WAV/SRT/ZIP downloads.
- One click saves a durable task, reserves a project ID, segments text, generates and assembles audio.
  Optional names auto-title. Supported controls only; no unsupported emotion/MP3 controls.
- SQLite drafts with optimistic revisions and IndexedDB recovery. Conflicts preserve text; recover as
  a separate draft. Paragraph edits also retain a browser recovery copy and expected-original checks.
- Inline edit, per-paragraph regeneration, version playback/download and safe stop/manual resume.
  Valid unaffected audio is reused. Failed or interrupted work is never silently auto-retried.
- Existing 37 voices, explicit favorites/Owner scores, shared-text comparison (up to five), CSV/JSON.
  Human-readable dictionary scopes and channel profile snapshots. Existing engine/provider identities,
  resource caps, cache identities and retry limits remain authoritative.
- Local FastAPI `/api/v1`, one executor, durable SQLite task ownership. Origin/header checks, validated
  media IDs, artifact integrity checks and allowlisted downloads. Gradio `/legacy` and API aliases retained.
- Start-Studio defaults to new UI; `-Legacy` preserves standalone old UI. Frontend lock plus repeatable
  Setup-Web script; dependencies/cache/browser tooling stored in assets outside source control.

## Validation

| Gate | Evidence |
| --- | --- |
| Existing offline baseline | 100 passed, 5 integration deselected before changes |
| Final offline regression on deployed source | 110 passed, 5 integration deselected; 112.26 seconds |
| Python lint and formatting | Ruff check PASS; 46 files formatted |
| Frontend | Strict TypeScript and production Vite build PASS |
| Final browser E2E, isolated mock data | 5 passed in 47.3 seconds, Chromium 159; actual DOM/navigation/download/media loading, tablet/mobile keyboard checks |
| Deployed browser with real Nano | 1 passed in 107.97 seconds; generated and loaded native WAV, legacy API metadata retains four outputs |
| Tablet/mobile and keyboard | 1 passed in 9.7 seconds on deployed server; 900/390 px, named navigation, dialog Escape dismissal, no horizontal overflow |
| Coverage of browser workflows | Auto-title/generation/WAV download; edit one paragraph preserving others; two-tab conflict recovery; library favorite/search/compare; dictionary/profile; six mobile routes without horizontal overflow and settings dialog |
| Dependencies | App 58, VieNeu 82, Piper 7 packages compatible using bundled `uv pip check`; exact environment lock audit |
| Frontend bootstrap twice | Both runs printed `Frontend locked dependencies READY; skipping installer`; same build hashes |
| Final real integration | 4 passed, 1 skipped in 721.71 seconds: Nano, Piper, worker death/retry and application death/retry PASS; Turbo RAM guard skip |
| Recovery fixture regression | 11 passed after fixture change; API tests 10 passed, including CSV voice name/engine preservation |

Browser fixture emits test tones and uses isolated data. It does not validate speech or write Owner ratings
into the live registry. A separate Gradio Client call to `/production_create` also returned the original four
outputs, without generating audio. Live presets remain 37: Nano 11, Turbo 25, Piper 1.

The real Nano browser sample is 4.93 seconds, 24 kHz mono: model load 27.214 s, inference 25.727 s,
RTF 5.219, total generation wall 69.657 s, sampled peak worker RSS 426.61 MiB, RAM available before generation
1501.83 MiB. It used CPU/two threads, seed 0/speed 1, no cache hit and no paid provider. This is one short
smoke sample under current machine load, not a long-form or warm-inference benchmark. Technical QC found
no structure/peak/RMS/clipping findings; speech content and listening quality remain unverified.

Audit preserved **179 pre-existing WAV files**, including their SHA-256 and mtime. SQLite integrity checks
returned `ok` for workspace v2 and registry v3. Exact environment locks have no mismatches or unexpected
packages. Git candidate-file inspection found no audio, model, database, cache or environment files.

Final storage snapshot (`audit.json`): assets **4.978 GiB**, E free **30.165 GiB**; Phase 3 growth
**1.435/3 GiB**, Phase 2 accounting **2.387/5 GiB**, total below 25 GiB and free space above 10 GiB.
Existing model bundles total 865,317,648 bytes, with no additional weights downloaded.
Web dependencies occupy 152,736,538 bytes, npm cache 251,516,225 bytes and pinned Playwright tooling
778,811,104 bytes, all outside Git. Browser tooling is for verification; the deployed UI needs only static
frontend assets and the existing app Python environment. No model environments or locks were reinstalled.

Initial real integration run: Nano/Piper passed; Turbo skipped at 2,047,877,120 bytes available versus its
unchanged 2,147,483,648-byte RAM guard. The crash tests did not observe a worker within the fixture's 45 s
startup window. The real fixture unnecessarily constructed/reconciled ProductionService twice. It now
constructs it once and allows 180 s for startup/worker observation, matching the driver window. All original
worker-death, retry-count, artifact and orphan-process assertions remain. Initial JUnit is retained as
`integration-initial.xml`; final rerun evidence is `integration.xml`.
Final Turbo skip: 2,105,958,400 bytes available versus 2,147,483,648 required (39.60 MiB short).
No resource threshold was lowered. Turbo's previous readiness evidence is retained; it was not freshly
validated by this run. The two final real crash cases each kept the same job ID, succeeded on attempt two,
left no orphan worker and did not generate another output on a subsequent retry.

Deployment synchronization was corrected to include subsequent changes to newly added files. The final
deployed source is compared byte-for-byte against staging in `deployment.json`; final offline gates run on
the deployed repository. The live `/create` and legacy `/config` return HTTP 200. No old Owner page was refreshed.

Evidence under `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\web-ui`:
`offline.xml`, `browser-final/results.json`, `browser-real/results.json`, `real-smoke.json`,
`browser-responsive/`, `audit.json`, and before-change backups. Browser screenshots accompany each flow.

## Architecture and rollback

Workspace SQLite migrates v1 → v2 with `production.sqlite3.v1.backup`. Registry remains v3. Additional
before-change production/registry snapshots and source backups are in `assets/evidence/web-ui/before`.
Prior projects, audio versions and exports remain unchanged. Default launch requires a built frontend;
run `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/Setup-Web.ps1` on Windows if script execution
is disabled. This affects only that process. Runtime serves static files and needs no Node server.

For a presentation rollback, start `Start-Studio.ps1 -Legacy -Port <free-port>`. Do not restore an old database
over newer work. Neither source control publication nor model downloads are part of this change.

## Limits and listening approval

Engineering verification and **Voice Quality Approval are separate**. All unreviewed live voices/segments
remain pending Owner listening; no synthesized quality/style ratings or commercial clearance were assigned.
One voice per project, segment-level SRT, native PCM16 WAV. Existing long-form Phase 3 results remain
historical evidence; this UI smoke run does not establish new long-form performance. No remote GPU,
fine-tuning, paid API, Docker/Redis/microservices or changes to AI-Storytelling.

Suggested next work: Owner usability/listening feedback on a real project, then Voice Library expansion
within the existing resource/rights constraints. Preserve this presentation/domain boundary.
