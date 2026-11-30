# Kaggle GPU operator guide — verified live path

2026-11-30: **Kaggle GPU READY on actual Tesla T4 / CUDA 12.8 audio imported into local Quality Lab**.
Engineering acceptance covers the completed two-item synthetic smoke only. Voice Quality Approval pending.
Owner authorized one free/private session and it is **consumed**. Do not rerun the notebook, create a new
version/session, reset/delete the reservation or upload a production story without new authorization.

## Current local workflow

Use **http://127.0.0.1:7869/settings**, Kaggle live execution panel. Credentials belong only in backend
`.env`: `KAGGLE_API_TOKEN`, `KAGGLE_USERNAME`; OS values take precedence. Do not paste them into a notebook,
browser form, command argument or request manifest. The local isolated CLI/SDK environment is pinned by
`config/kaggle-cli.lock.txt`; `.env.example` documents the optional `AVS_KAGGLE_PYTHON` path override.

1. **Verify authentication & quota** is an explicit read-only account check; startup does not call Kaggle.
   Configured means credentials exist, Authenticated means verified now, READY requires real CUDA/native
   import evidence. A failed explicit auth check clears the current authentication/Ready claim. Historical
   audio stays available even when auth/quota later fails. Provider quota is separate from local authorization.
2. **Submit smoke** accepts only the exact authored request bound to durable Owner authorization. It is
   disabled now because the one session already exists. Repeated calls return the reservation; they do
   not submit again. An ambiguous acknowledgement must be recovered on the same notebook/version.
3. **Refresh notebook** polls the acknowledged version/source/privacy. It never calls push/save again.
   The panel polls every ten seconds only for a known active session; no fake segment percentage.
4. **Download & import** verifies delivery manifest and all sizes/SHA-256, resumes Range downloads,
   atomically promotes valid partials, retains corrupt partials, validates model/voice/segment/runtime
   identity, then uses native audio QC/claims/finalization/export. Completed local recollect reuses evidence
   without an SDK call. A partial transfer/import can be explicitly retried without remote regeneration.
5. **Listen in Quality Lab** opens the imported smoke and existing feedback workflow. Browser playback
   success does not provide a human voice-quality judgement.

Notebook: [private version 1](https://www.kaggle.com/code/nguynhuanhti/avs-turbo-smoke-181970e3-20261130).
Quality Lab: http://127.0.0.1:7869/quality?run=5c9004643fe5f95e979811d4d46cf7d8

Output root: `AVS_ASSETS_DIR/transfers/kaggle-live/181970e3460dbe2ef526f3547cbab2ba/download/`.
Final audio: `AVS_ASSETS_DIR/productions/431f0e60ee5bc94554c5b8ca7ff5bc31/exports/5c1c29146ac549dc91afb7cf169a14a2/narration.wav`.
Raw logs/telemetry, result bundle/receipts and delivery SHA manifest are retained; credentials are absent.
Do not edit request/receipts, mix cohorts or infer CPU checkpoint equivalence from a shared model name.

## Runtime and diagnosis

Live bootstrap pins standalone Python 3.11.18 even though the Kaggle base image runs 3.13. It verifies
`config/kaggle-bootstrap.json`, all wheel hashes, seven public model assets and SDK sources. Frozen install
uses `--no-deps` intentionally: the reviewed upstream lock overrides NCCL. Do not re-resolve/upgrade/relax
hashes or use the older unbounded manual setup for this live flow. Runtime and model remain in `/tmp`;
only output artifacts are published privately. GPU backend is CUDA FP32 acoustic/backbone plus CPU codec.

Timeouts are provider 1,800 s / outer child 1,650 s / setup 1,200 s / inference 300 s, with unchanged
4 GiB free host RAM / 3 GiB free VRAM guards. A failure retains safe diagnostics and never starts a second
session. Inspect `bootstrap.json` stage, `setup.log`, `inference.log`, `cuda-proof.json`,
`gpu-telemetry.json` and `process-metrics.json`. Share only sanitized evidence.

If download stops, retry collection for the same acknowledged version; valid files are reused, checked
partials resumed when supported. If import stops, retry the same validated `result.zip`; existing jobs,
audio and versions are reused. Conflicting/stale identity is refused and artifacts retained. Import now
recovers only jobs in that transfer; global startup recovery still audits the complete registry.
Duplicate native import can refresh staging timestamps/project update metadata, never committed WAVs.

Measured first E2E was 627.840 s for 4.64 s raw audio, largely setup/polling and historical local recovery;
warm inference 1.697 s versus CPU 1.717 s is insufficient speedup evidence. No sustained GPU benchmark.
See [full measurements, preservation, gates and limitations](PHASE3B_REPORT.md) and
[authorization/recovery contract](KAGGLE_LIVE_EXECUTION.md).

The manual runner documentation below is retained as historical preparation/provenance. Its original
no-authorization/no-live-validation statements describe the earlier checkpoint. The bounded live flow
above and ADR 0026 supersede them for the completed smoke only; manual examples authorize no new run.

---

# Manual Kaggle GPU runner — Phase 3B

Status: **EXPERIMENTAL; no real GPU synthesis or Linux installation validated yet.**
Offline transport/recovery tests use labeled mock sessions. A successful dry run is not GPU readiness.
Use the final Phase 3B preview at `http://127.0.0.1:7867/settings`; older servers are historical snapshots.
No remote session, upload or spending has been authorized by preparing these files.

## 1. Review the exact input locally

Settings → Compute lists locally prepared transfers. Production → Compute can prepare another Turbo
project with a new cohort, preserving its source. Quality Lab → “Chuẩn bị cohort GPU mới” prepares a
separate baseline for a saved A–E/sampling study. Nothing is submitted from these controls.

Start with the authored two-sentence smoke, transfer `181970e3460dbe2ef526f3547cbab2ba` (two identical
short items, Ngọc Huyền, default Turbo settings). Its local input is under
`AVS_ASSETS_DIR/transfers/181970e3460dbe2ef526f3547cbab2ba/input.zip`.
CPU comparison evidence: `evidence/phase3b/turbo-cold-warm.json`.
Inspect `request.json` before approving its transfer; approved Gemini sample scope does not authorize
uploading any production story to Kaggle. Input ZIP contains only this manifest and its canonical SHA-256.

Download the curated code from `http://127.0.0.1:7867/api/v1/compute/runner.zip`.
It contains source, profile, hash lock and notebook; no credentials, databases, environment or weights.
Verify each entry against `source-checksums.json` after unpacking into your chosen code directory.
Use `examples/kaggle/vieneu_gpu_runner.ipynb`. The example kernel metadata is a template, not a submission.

## 2. Prepare a reviewed Linux environment manually

Owner must first approve the specific input upload and free GPU session, check actual account allowance,
and choose a private notebook. There is no known account quota in Studio. The official
[Kaggle CLI documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md) states that
`kernels push` uploads and runs; `--no-run` still uploads. Neither command was run in this phase.
Available accelerators depend on the account; do not assume every listed accelerator is free/available.

Use isolated **Linux x86_64 / Python 3.11 / PyTorch 2.8.0+cu128 / CUDA 12.8**. The current Kaggle base
environment is not assumed compatible. `config/gpu-linux.lock.txt` exports the pinned upstream CUDA
dependency graph with hashes and platform markers, plus the reviewed VieNeu/psutil releases.
`config/gpu-runtime/{pyproject.toml,uv.lock}` are upstream provenance, not a Studio install directory.
Linux Transformers resolves to **4.57.6**, not the Windows 5.7.0 marker branch.

Example **manual setup**, only after reviewing storage and dependency preparation on the chosen host:

```bash
python3.11 -m venv /kaggle/working/voice-env
/kaggle/working/voice-env/bin/python -m pip install --no-deps --require-hashes --only-binary=:all: \
  --extra-index-url https://download.pytorch.org/whl/cu128 \
  -r /kaggle/input/voice-studio-code/config/gpu-linux.lock.txt
```

For offline sessions, prepare a hash-verified Linux wheelhouse separately and install with
`--no-index --find-links /path/to/wheelhouse` instead of the extra index. This installation has **not**
been executed. If no compatible pinned wheel exists, stop and record the blocker; do not relax hashes,
upgrade packages silently, install into the Owner's existing environment, or use another model.

## 3. Prepare only the pinned public GPU assets

`config/gpu-profile.json` is the allowlist: same Turbo repository revision/presets, separate safetensors
checkpoint, pinned tokenizer and ONNX CPU codec. Total reviewed asset bytes are **293,062,698**.
No weight download happened in Phase 3B. After separate manual download approval, on the chosen host:

```bash
export PYTHONPATH=/kaggle/input/voice-studio-code/src
export AVS_DOTENV=0
/kaggle/working/voice-env/bin/python -m voice_studio.gpu_assets \
  /kaggle/working/reviewed-gpu-assets --download-reviewed-public-assets
```

The helper validates existing files and reuses them, refuses corrupt/unrecognized files, supports the
reviewed download core's Range resume and verifies exact bytes/SHA-256 before publication. It reserves
10 GiB disk and enforces a 25 GiB resource cap. Without the download flag, missing assets fail explicitly.
It can copy the checksum-matched installed SDK preset. Keep assets outside the source repository.
For an Internet-disabled notebook, prepare this directory beforehand and attach only the reviewed assets
with appropriate upload authorization. Never transfer `.env` or authenticated host caches.

## 4. Execute the smoke explicitly

Set SOURCE, PYTHON, REQUEST_ZIP, ASSETS and OUTPUT in the notebook. It checks the input member list and
canonical request SHA, then performs a dry run. `OWNER_APPROVED_RUN` defaults **False**.
After Owner approval, the notebook executes the following equivalent command in a child process:

```bash
/kaggle/working/voice-env/bin/python -m voice_studio.gpu_runner \
  /kaggle/working/voice-request/request.json \
  --assets /kaggle/input/reviewed-vieneu-gpu-assets \
  --output /kaggle/working/voice-output --execute
```

Without `--execute`, it validates and prints PREPARED_NOT_READY without loading CUDA. Runtime/source
fingerprints, artifact hashes, CUDA presence, 4 GiB available host RAM and 3 GiB free VRAM are required.
These conservative GPU thresholds are unvalidated policy, never a proven minimum. CPU guards are unchanged.
Backend `pytorch-cuda-fp32-onnx-codec-v1` uses CUDA backbone/acoustic generation and CPU codec; batch size
one, sequential items, model loaded once per invocation. No CPU fallback or hidden downloads/installation.

The 1,800 s runner budget is checked between items; the notebook's 1,850 s subprocess timeout also bounds
a hung item. Credentials are removed from the child environment. Inference is offline.

## 5. Resume and import

Retain the entire output directory, including `state.json`, `runtime.json`, item WAV/receipt pairs and
benchmark evidence. Restore it from saved notebook output if the session changes. Re-run the **same**
request with the same output directory: completed validated items are skipped, remaining items run with
one new model load. At most three explicit attempts per item; no automatic retry. Never edit receipts.
An orphan or corrupt artifact is retained and refused for explicit review.

To package a committed subset without inference, use the same command with `--pack-only` instead of
`--execute`. Download `result.zip` manually, select its transfer in Settings/Production and import it.
Studio validates the entire submitted subset before committing production artifacts. Native 48 kHz mono
PCM16, duration, non-silence, checksums, exact job/input/config/runtime/cohort must match. Duplicate import
does not duplicate audio versions; a different output for an already completed job is refused.
Interrupted local imports can be re-imported from the same bundle. Source CPU productions remain intact.

After study imports, Quality Lab assembles A–E using existing export/QC, reuses A raw audio for B, and
offers the existing listening/feedback workflow. No winner or Voice Quality Approval is generated.
Imported GPU telemetry is **Owner-supplied, unattested**, so import alone never promotes a provider READY.

## 6. Record the real benchmark

Keep cold model load, first-item inference, later warm items, batch size, audio duration, peak Torch
allocated VRAM, total process wall, inference RTF and generation-wall throughput. Use `nvidia-smi` sampling
to supplement Torch allocation with whole-device peak; do not confuse the two.
Record session setup, upload, download and local import wall separately. E2E RTF is total observed wall /
audio duration; transfer overhead and E2E fields stay null until measured, rather than assuming zero.
Interrupted multi-session runs need the sum of session walls, not only the last invocation's benchmark.
The short smoke is not long-form proof. Compare compatible CPU/GPU cohorts by identical text/voice and
resolved parameters; sampling and checkpoint/codec numerics can still produce different audio.
Current CPU G2P is 0.11.0 while the reviewed Linux upstream lock selects 0.9.1; verify phoneme traces and
keep cohorts separate rather than attributing all runtime differences to the GPU device.
