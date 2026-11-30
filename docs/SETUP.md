# Windows setup and reproducibility

Backend dotenv autoload is now supported (ADR 0023). OS variables override `.env`; credentials stay backend-only.
Use `.env.example` as a placeholder catalog, remove unused placeholder settings, then restart the backend.
See [environment/Gemini report](ENV_GEMINI_REPORT.md) for path selection and provider readiness.

Development entry: `E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio`, inside the multi-project
AI-Content-Studio workspace. This is a junction to the sole physical repository at
`E:\AI-Content-Studio\AI-Voice-Studio`; assets are the linked sibling `AI-Assets\voice-studio`, physically
unchanged at `E:\AI-Content-Studio\AI-Assets\voice-studio`. Source, Git and environments are not duplicated.
Launchers normalize the shared assets-container junction so installed environment paths remain stable.
On a fresh clone, place the repo alongside `AI-Assets` or pass `-AssetsDir` explicitly.
No files in AI-Storytelling were accessed or changed. See [ADR 0021](REPOSITORY_LAYOUT.md).

Baseline uses CPython 3.11.9. The default `python` command was 3.14.2; application support is deliberately
3.11–3.12 to match scientific wheels, and installed environments use the available 3.11 interpreter.
uv 0.13.10 created the environments; its downloads hit DNS failures, so pip 26.0.1 installed the same
official PyPI packages. Exact installed versions are in `config/app.lock.txt` and `config/engine.lock.txt`.
Phase 1B added wheel SHA-256 and verified both environments by fresh offline rebuild. These locks target Windows CPython 3.11, not cross-platform resolution. Model hashes are
separately enforced. Portability to other OS/Python combinations remains untested.

On the bootstrapped machine, start UI with `scripts/Start-Studio.ps1`; no installation is needed.
To recreate compatible environments with existing Python 3.11 and uv:

```powershell
.\scripts\Setup-Environment.ps1 -UsePip -InstallModel
```

`-UsePip` reproduces the successful fallback in this session. Without it the script uses uv pip sync.
`-InstallModel` is explicit and optional: without it no model files are downloaded.
The script requires a conservative 3 GiB installation allowance inside the storage cap and disk reserve;
the model manager separately checks its exact allowlist size. Phase 1B inspects installed versions first and skips the installer when already exact; only an actual install needs a 1.5 GiB per-environment allowance. Tools can be supplied with `-UvExecutable`
and `-PythonExecutable`; `-AssetsDir` relocates the complete assets tree. Existing environments are reused,
not recursively removed. User-managed environments should not be placed under these dedicated paths.

If uv is missing, install its official pinned wheel into external tools, not the source repository:

```powershell
python -m pip install --index-url https://pypi.org/simple --only-binary=:all: --target E:\AI-Content-Studio\AI-Assets\voice-studio\tools\uv uv==0.13.10
```

This command was used during bootstrap. No global site-packages or system PATH was changed.
Portable MinGit 2.56.1 was installed externally only because Git was absent from PATH; its official release
archive was verified against GitHub's published SHA-256 before extraction. GitHub origin is `https://github.com/AnhTaizz/AI-Voice-Studio.git`, with branch `main`.
Publication requires an explicit Owner request.

For manual commands set `AVS_ASSETS_DIR`, `AVS_ENGINE_PYTHON`, `PYTHONUTF8=1` and add repository `src` to
`PYTHONPATH`. `.env.example` documents values but is not loaded automatically. Storage budget/free reserve
can be configured; the shipped defaults preserve the owner's 25/10 GiB policy. Do not raise them silently.

Validation using the app interpreter:

```powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$env:AVS_ASSETS_DIR = 'E:\AI-Content-Studio\AI-Assets\voice-studio'
$env:AVS_ENGINE_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\vieneu\Scripts\python.exe'
$env:PYTHONUTF8 = '1'
$appPython = Join-Path $env:AVS_ASSETS_DIR 'envs\app\Scripts\python.exe'
& $appPython -m pytest -q -m 'not integration'
$env:AVS_RUN_INTEGRATION = '1'
& $appPython -m pytest -q
& (Join-Path $env:AVS_ASSETS_DIR 'envs\app\Scripts\ruff.exe') check .
```

FFmpeg was not found on PATH. WAV generation/playback does not need it; MP3/SRT export is deferred.
Do not install a large GPU stack to solve this unrelated export dependency.
Real subprocess invocation uses Python `-I` so the SDK cannot be shadowed by the local adapter filename
and does not inherit the application's PYTHONPATH or user site packages.

Phase 1B commands: `model-status`, `jobs`, `recover`, `retry <job-id>` / `resume <job-id>`, `discover-voices`. Retry reruns the whole request under the existing identity, max 3 total attempts. See PHASE1B_REPORT.md for measured benchmark and preview locations.

Phase 2 launchers also set `AVS_PIPER_PYTHON=...\envs\piper\Scripts\python.exe`.
`Setup-Environment.ps1 -InstallPiper` creates/inspects the separately pinned Piper environment; an existing
Piper environment is inspected automatically on repeated bootstrap. Exact existing versions skip installers.
`-InstallModel -ModelId vieneu-turbo-fp32` or `piper-vais1000-medium` explicitly installs and registers the
reviewed bundle. Model installation alone does not make an engine READY. No command implicitly downloads
models during generation/discovery. Existing Nano setup commands keep their default model/voice behavior.

The Piper lock targets Windows CPython 3.11 and uses official binary wheels with SHA-256. Phase 2 installed
it offline using external `cache/wheelhouse-windows-py311` plus `cache/wheelhouse-phase2`; the latter contains
only the new Piper and pathvalidate wheels. Offline rebuild with existing uv and Python:

```powershell
$uv = Join-Path $env:AVS_ASSETS_DIR 'tools\uv\bin\uv.exe'
$piperPython = Join-Path $env:AVS_ASSETS_DIR 'envs\piper\Scripts\python.exe'
& $uv pip sync --offline --no-index --require-hashes --python $piperPython `
  --find-links "$env:AVS_ASSETS_DIR\cache\wheelhouse-windows-py311" `
  --find-links "$env:AVS_ASSETS_DIR\cache\wheelhouse-phase2" config\piper.lock.txt
.\scripts\Invoke-Studio.ps1 discover-voices --model piper-vais1000-medium
.\scripts\Invoke-Studio.ps1 compare --voices nano-my-duyen piper-vais1000-0 --text-file examples\preview.vi.txt
.\scripts\Invoke-Studio.ps1 compare-benchmark --config config\phase2-benchmark.json
```

The budget ledger `state/phase2-budget.json` also bounds growth to 5 GiB relative to the Phase 2 baseline,
in addition to the overall 25 GiB and 10 GiB disk reserve. No existing assets should be removed to evade
that accounting. Full corpus selection is explicit engineering configuration, not an Owner quality ranking.
