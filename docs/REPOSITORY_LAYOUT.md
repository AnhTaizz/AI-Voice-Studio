# ADR 0021 — AI-Content-Studio child-project workspace

2026-11-29 (Asia/Bangkok). Owner requested a parent AI-Content-Studio containing independent Voice,
Storytelling, Image and Video projects. This session changes only Voice Studio and the parent overview.
No Storytelling source is accessed. Planned projects and shared CLI/API/GPU/media/monitoring hubs are not
implemented or scaffolded as functioning services by this layout change.

## Final layout

```text
E:\Projects\AI\AI-Content-Studio\
  README.md / AGENTS.md / .gitignore
  AI-Content-Studio.code-workspace    opens Voice Studio now; add future projects when present
  .vscode/settings.json              hides local history, avoids parent/drive Git discovery
  AI-Voice-Studio\                   junction to sole live repo, with its existing .git
    src/voice_studio\
    frontend\
    tests\
    scripts\
    config\
    docs\
  AI-Assets\                        junction to existing external assets container
    voice-studio\                   unchanged models, environments, audio, SQLite and cache
  .local/voice-studio\               ignored local history/tools
    archive/20261129\               prior .bootstrap/.phase*/.uxfix/.webui/root caches
      previous-workspace-copy\      obsolete source copy, preserved rather than overwritten
    refactor\                       migration snapshots, staged review edits and verification
```

Each child owns its own Git and environment configuration. The parent is an overview/development workspace,
not a newly initialized monorepo. The workspace file opens Voice Studio only, so its own interpreter/test
configuration applies; other projects can later use their own environments.

## Physical paths and running-app compatibility

The sole physical Voice repo remains `E:\AI-Content-Studio\AI-Voice-Studio`. Windows refused an attempted
whole-directory relocation because running applications hold the directory. The final design exposes that
repo at the desired workspace path using an NTFS junction, avoiding copies and server shutdowns. Both
paths refer to the same files and Git metadata. `git rev-parse --show-toplevel` may print the physical path.

The shared assets container remains `E:\AI-Content-Studio\AI-Assets`; the workspace's `AI-Assets` points
there. Moving Python environments would invalidate their embedded paths, so none were moved or recreated.
`Resolve-StudioAssets.ps1` normalizes the assets-container junction for all four launch/setup scripts.
Physical executable paths, pinned SDK/model revisions, cache identities and resource limits stay unchanged.
`.env.example` remains documentation; no implicit dotenv loader was added.

Source cache/engine/provider/job contracts are unchanged. No Docker, Redis, external service, GPU backend,
model installation, training or paid API was introduced. Existing servers/unsaved browser pages remain.

## Git and everyday use

```powershell
cd E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio
git status
# Same physical repo as E:\AI-Content-Studio\AI-Voice-Studio
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\Invoke-Studio.ps1 doctor
```

Commit/push inside the child repo only. Existing Git metadata is preserved; the refactor does not commit,
push, add a remote, initialize parent Git or modify `E:\.git`. Parent `.gitignore` excludes independent
children, linked assets and local history. Child `.gitignore` excludes models/audio/SQLite/envs/caches.

The current web session is `http://127.0.0.1:7864/create`; use the running session. To launch another session,
choose a free port with `scripts/Start-Studio.ps1 -Port <port>`. A fresh clone can use ordinary sibling
directories instead of junctions, or explicitly supply `-AssetsDir`.

## Preservation and rollback

Before changes: checksums for 269 source/Git/build files and 517 WAV files, plus SQLite backup API snapshots
for registry and workspace. Evidence lives in external assets at `evidence/layout-refactor/20261129`.
Archived staging and the previous workspace copy are not deleted. Historical execution reports retain their
original paths as historical evidence; active guides describe the new workspace entry.

The before/after file inventory records exactly which operational docs/launchers were edited. Physical
source, models and databases were never moved or replaced. To stop using the workspace layout, open the
physical Voice repo directly; no database restore is needed. Do not restore old databases over new work.

## Engineering validation

| Check | Result |
| --- | --- |
| Offline regression from workspace child path | 110 passed, 5 opt-in integration deselected; 187.62 s |
| Python quality gates | Ruff check PASS; 46 files formatted |
| Frontend | TypeScript + Vite production build PASS; current JS/CSS hashes remain unchanged |
| PowerShell | All launcher/setup scripts parse; workspace/physical/default/explicit assets paths resolve identically |
| Frontend bootstrap | Locked dependencies READY; installer skipped; managed node_modules junction reused |
| Python bootstrap | App, VieNeu and Piper exact locks READY; all installers skipped |
| Model/runtime identity | Nano, Turbo and Piper remain READY under the existing runtime/artifact proof |
| Existing web sessions | HTTP 200 on 7860, 7863 and 7864; no server was restarted or browser refreshed |
| Playback/artifacts | Existing Nano WAV preview returns valid RIFF; 517 pre-existing WAV SHA/mtime preserved |
| SQLite | Workspace schema 2 and registry schema 3; integrity checks `ok` |
| Git/source | Existing .git byte-for-byte preserved; no unexpected source edits; no remote/commit/push change |

`after.json` records edited operational docs/launchers and three obsolete generated bundles removed by
Vite's normal clean rebuild. Their original files remain in `before-dist`; no handwritten source was lost.
Full evidence: `before.json`, SQLite backups, `changed-source.json`, `after.json`, `runtime.json`,
`offline.xml`, `before-source/` and `before-dist/` under `assets/evidence/layout-refactor/20261129`.

Voice Quality Approval remains PENDING_OWNER_REVIEW; no fresh speech benchmark or listening approval is
claimed by this filesystem refactor. No model installation or generation was needed for these checks.
