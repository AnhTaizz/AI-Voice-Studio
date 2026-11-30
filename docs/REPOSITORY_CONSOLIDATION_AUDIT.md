# Research closeout and repository consolidation audit — 2026-11-30

**Integration candidate prepared; Owner approval required before merge/publication.**
`integration/voice-stable-20261130` starts at `compute/phase3b@62b860a` and contains the 12 stable
engineering commits listed below. New closeout changes on this branch are documentation/evidence only.
VoxCPM2 diagnostics remain on `research/voxcpm2-offline-closeout-20261130@c00e9e9`.
No merge, push, remote job, model load/download or production database migration occurred in this task.

## Repository identity and ancestry

The requested canonical entry `E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio` is an NTFS junction
to the only physical repository, `E:\AI-Content-Studio\AI-Voice-Studio`. The requested staging path
`E:\Projects\AI\AI-Content-Studio.local\voice-studio\quality-sprint-01\repo` does not exist.
The registered staging worktree is instead
`E:\Projects\AI\AI-Content-Studio\.local\voice-studio\quality-sprint-01\repo`.
`git worktree list --porcelain` and `rev-parse --git-common-dir` establish that both use the same
`E:\AI-Content-Studio\AI-Voice-Studio\.git`. There is no independent second history to merge or copy.
No new worktree/source copy was created; edits used the canonical entry.

At audit start, `main` and local `origin/main` both pointed to
`7c5af17301db3297433a10bf00c49f0c03848378`. No fetch was performed, so this is a local-ref observation,
not a claim about the current remote server. All 17 later local commits form one linear ancestry;
`main...compute/phase3b` is **0 behind / 12 ahead**, and `main...staging HEAD` is **0 / 17**.
No conflicting/divergent local commits were found. `git fsck --full --no-reflogs` found no corruption
or dangling commit; one dangling blob `d817ca9834cb29963dd84c7ac53c949d17bc2462` was retained.

Existing branches remain intact: `quality/voice-quality-sprint-01@eb63428`, `compute/phase3b@62b860a`,
`research/phase3c-expressive-voices@249778d`, and both
`research/phase3c1-voxcpm2-live` / `research/phase3c1-safe-loader-cpu-r2` at `fda19aa`.
Staging has **seven modified tracked files and one untracked `conversion-r2.json`**. Their bytes were
hashed before/after and preserved; none was reset, deleted, staged or committed in that worktree.
The r2 evidence was copied into the new research closeout commit for durable review.

## Complete commit disposition

PASS below means engineering behavior within the tested scope; it does not mean Owner voice approval.
PARTIAL means a broader acceptance goal still lacks evidence. EXPERIMENTAL remains research-only.

| Commit, ancestry order | Scope | Classification / disposition |
|---|---|---|
| `7c5af17` | Published production MVP | Existing baseline; retain unchanged |
| `a1fac38` | Quality Sprint, pronunciation, secure dotenv/Gemini | PASS engineering; first integrated checkpoint. Quality/real-story external transfer remain separate decisions |
| `1624989` | Guarded manual-host runner, receipt resume | PASS offline transport/recovery; host/GPU support not implied |
| `90a9c99` | Source-bound Voice Director and prosody studies | PASS engineering; expressive voice quality PARTIAL |
| `925fcd0` | Director edits and checksum-bound listening feedback | PASS engineering; Owner scores never auto-approved |
| `eb63428` | Quality Sprint/prosody closeout | PASS evidence checkpoint; broader voice quality remains PARTIAL |
| `6115e9c` | Production-bound remote jobs and separate cohorts | PASS offline identity/import/recovery |
| `a1d0aa2` | Honest compute readiness/manual import UI | PASS engineering; provider capability stays explicitly bounded |
| `c519e36` | Conflicting completion rejection | PASS security/recovery; include with transport |
| `c366396` | Phase 3B studies/evidence and limits | PASS evidence checkpoint; sustained GPU/long-form acceptance PARTIAL |
| `69b788c` | Pinned one-session Kaggle smoke transport | PASS within its exact historical authorization; general GPU delivery EXPERIMENTAL |
| `5b67c46` | Actual Kaggle identity and job-scoped recovery | PASS; required with the preceding live-transport commit |
| `62b860a` | Actual free T4 CUDA/import closeout | PASS for one two-segment smoke; wider performance/quality acceptance PARTIAL |
| `6de89b9` | Phase 3C expressive-model runner/Quality Lab extension | EXPERIMENTAL; exclude entire commit from integration |
| `249778d` | Phase 3C research/rights closeout | EXPERIMENTAL; exclude; no new-model inference acceptance |
| `14f41c9` | VoxCPM2 safe-loader survey/proposal | EXPERIMENTAL; exclude |
| `edfc1a4` | Restricted AudioVAE converter and exception | EXPERIMENTAL; failed conversion; exclude |
| `fda19aa` | Read-only runtime repair/blocked CPU evidence | EXPERIMENTAL; r2 later failed architecture validation; exclude |
| `c00e9e9` (new) | Offline VoxCPM2 RCA, bounded diagnostics, DEFERRED manifest | Research-only; 50 focused offline tests; exclude from stable integration |

The integration set is exactly the continuous range **`7c5af17..62b860a`**, preserving original commit
IDs. No cherry-pick/rebase/squash or merge was needed to prepare this branch. Keep the complete range:
later identity/import/recovery fixes depend on earlier transport work. Phase 3C's small frontend changes
are not extracted from its research backend/contract changes.

## Current verification

All checks ran against canonical entry at the integration base, with existing installed tools and
disposable assets. Build output is isolated at
`.local/voice-studio/research-closeout/integration-dist`, leaving the production frontend bundle intact.

| Gate | Current result |
|---|---|
| Offline regression | `python -m pytest -m 'not integration' -q`: **191 passed, 5 deselected**, 332.70 s; one expected adversarial duplicate-ZIP warning |
| Migration | Existing v1→v3 registry and v1→v2 workspace tests pass in full regression. Additional disposable quality-extension audit: exact pre-extension backup, all legacy rows retained, dictionary/profile/project preserved, feedback/approved pronunciation retained on reopen, idempotence, unknown schema refused without mutation. Workspace 2 / registry 3 unchanged |
| Frontend build | `npm run build -- --outDir <isolated path>`: TypeScript + Vite PASS |
| Browser regression | **15 isolated tests passed, 4 opt-in real/service checks skipped**, 76.15 s. Mock-only localhost fixture; no real engine, Gemini or Kaggle call |
| Python quality | Ruff check PASS; Ruff format check: 121 files already formatted |
| Frontend formatting | Installed Prettier 3.10.1 with `--end-of-line auto`: PASS. Default LF check flags Windows CRLF checkouts; no source reformat was needed |
| Whitespace | `git diff --check` PASS |
| Preservation | **1,532 WAV SHA-256/size/mtime tuples unchanged**. Both live DB logical snapshots (every table/row), dictionary/ratings included, unchanged; integrity `ok`; versions 2/3. `.env` hash and staging WIP bytes unchanged |
| Secret/artifact audit | 14 configured/inherited credential values checked privately; all reachable history blobs, both working trees and isolated build scanned; zero findings. `.env` ignored; only `.env.example` tracked. No tracked model/audio/database/private-key artifacts in candidate tree |

The initial browser launch used the default missing C-drive browser directory; it failed before page
execution. After setting the existing E-drive `PLAYWRIGHT_BROWSERS_PATH`, the final suite passed.
Failed traces/logs are retained under ignored local tooling; no browser was downloaded. App Python also
required the existing user runtime's execution permission; no Python/engine environment was installed.
An initial root-level npm formatting lookup was stopped; the final formatter ran directly from the
installed frontend dependency. No dependency installation was needed for any successful check.

Historical real-engine/CUDA evidence is retained, not rerun: Phase 3B's T4 test validates one authored
two-segment Turbo cohort with CPU ONNX codec, not sustained throughput, other candidates, general
Kaggle readiness or a listening winner. No model inference was needed for this closeout.

Evidence: [validation](evidence/consolidation/validation.json), [migration fixture](evidence/consolidation/migration.json),
[refreshed alternative metadata](evidence/consolidation/alternative-metadata.json).
Raw JUnit, browser results/traces, private snapshots and scan tooling remain under
`E:\Projects\AI\AI-Content-Studio\.local\voice-studio\research-closeout`.

## Owner-reviewable integration plan

1. Review `main..integration/voice-stable-20261130`, the 12-commit list and this evidence. Accept it as
   engineering integration only, keeping voice approval, long-form stability and broader GPU support
   explicitly pending. Review the real one-session Kaggle adapter as bounded/experimental functionality.
2. Only after Owner approval, recheck clean `main`, its expected baseline, candidate ancestry and current
   refs; refresh migration backup if a deployment is later requested. Use normal fast-forward integration
   if ancestry still permits it. No copying a staging directory over canonical, reset or history rewrite.
3. Deployment/server restart and any additional compute require their applicable separate authorization.
   Preserve current sessions/drafts; do not restore old databases over newer work. Rollback code, if needed,
   must retain the additive DB tables and all generated artifacts; no automatic database rollback.
4. Keep all Phase 3C/VoxCPM2 commits and staging WIP separate. A future model change needs safe formats,
   reviewed pinned runtime, commercial rights evidence and explicit evaluation scope before execution.
5. Re-run the private secret/artifact scan immediately before any later publication. Publication and
   remote updates remain unapproved; this branch was not pushed. No action in this report grants CPU/GPU
   time or revives historical consumed reservations.

## Research outcome and alternatives

VoxCPM2: **DEFERRED**, gate still `BLOCKED_ARCHITECTURE_VALIDATION`. Original child errors can arise at
executed converter lines 257/260/266/268/270; the child handler discarded the message and traceback, so
the exact condition is unknown. Official config/source bytes match the executed profile. Main BF16 does
not set VAE dtype: official AudioVAE is FP32 with an int32 SR-boundary buffer. No actual checkpoint
key/shape/dtype inventory was returned. New bounded diagnostics and synthetic tensor-protocol fixtures
live only in `c00e9e9`; no real-Torch or checkpoint compatibility is claimed. Offline investigation
started 12:09:59 UTC and the research commit completed before 12:20:58 UTC, below 45 minutes.

Detailed RCA is `docs/VOXCPM2_OFFLINE_RCA.md` on the research branch. The locally exported report is
available alongside this audit without changing `main`.

Alternative priority: reviewed Turbo presets/existing WAVs first; newly discovered Vietnamese
Qwen3-TTS style fine-tune for provenance/vendor/dtype review, then Vira-TTS for full codec/runtime review.
NeuTTS-Air Vietnamese is conditional on a built-in safe loader/codec review. OmniVoice derivatives retain
noncommercial/base-rights blockers; IndexTTS2 Vietnamese still requires pickle and commercial permission.
No new candidate satisfies every criterion today. See [full shortlist](VOICE_ALTERNATIVES_CLOSEOUT.md).
