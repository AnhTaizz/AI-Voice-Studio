# Manual-host inference readiness — 2026-11-29

Historical checkpoint. Phase 3B adds a pinned safe hybrid GPU loader, manual transport and new cohorts;
real GPU execution still remains unvalidated. See [current report](PHASE3B_REPORT.md) and
[runner guide](GPU_RUNNER_GUIDE.md) for the superseding implementation and acceptance boundaries.

**Local ONNX batch runner implemented. Kaggle/Modal GPU execution NOT READY / NOT DISPATCHED.**
No remote provider was enabled, account upgraded, paid compute started or model downloaded.
The same runner entry point is prepared for an Owner-started notebook/container; this is not a tested
Linux environment or a functioning GPU provider. Keep those acceptance boundaries explicit.

## Lifecycle and resource audit

Production still uses one OS lock and a parent-liveness-guarded isolated worker per synthesis request.
This releases model memory when the worker exits; shortening text does not eliminate the model residency
floor. Turbo guard stays 2 GiB available RAM, Nano 768 MiB. No model sharing across production processes,
automatic retries or simultaneous heavy model residency was added. Timeout/cancel/job recovery remain intact.
Historical Ngọc Huyền model loading summed 101.360 s over 19 requests (18.7% of provider wall time);
that motivates a batch experiment, not a measured production speedup.

The research worker reuses one model for sequential items, writes audio to `.pending.wav`, fsyncs and
renames, then commits a per-item `.receipt.json`. On restart, hash + request identity + WAV inspection
determine completed items. Missing/corrupt/ambiguous receipts fail without overwriting successful WAVs.
The study lock prevents duplicate runs; the shared local lock prevents overlap with production.
Manual retries reserve at most three dispatch attempts per pending item, including attempts interrupted
before that item's inference; this is deliberately conservative. No automatic retry loop exists.
Already committed items consume no new attempt. Partial pending audio is never READY/COMPLETED.

## Prepared invocation

Use the existing installed app/engine environments and verified model bundle. Set `AVS_ASSETS_DIR` and
`AVS_ENGINE_PYTHON` to **local paths on the manually selected host**. Set `PYTHONPATH` to the reviewed
source `src` directory. Keep models/output/state outside Git. Do not copy `.env` into a notebook or dataset.
The runner needs no Gemini/Kaggle/Modal credential; TTS child environments are scrubbed and HF is offline.

```text
python -m voice_studio.portable_inference manifest.json --run-id <32-hex-id>
python -m voice_studio.portable_inference manifest.json --run-id <same-id> --execute
```

Default is dry-run: validate model revision, bundle checksums, dependency versions, preset and item
identities; report remaining/completed counts without loading a model. `--execute` is an explicit local
action **inside the selected host**, not a provider dispatch. Reusing the same ID/manifest resumes only
pending whole items. Input accepts 1–80 unique safe IDs, bounded text and validated engine parameters.
No model/path supplied by an arbitrary manifest is executed; identities resolve through the registry.

Manifest shape (fill revision/runtime from the existing registry, not a floating upstream alias):

```json
{
  "version": 1,
  "backend": "onnx-cpu",
  "voice_id": "nano-minh-quan",
  "model_revision": "aba295eb96a6fa6003ebe417cc1f2802a7adc1dc",
  "runtime_version": "3.8.5",
  "items": [{"id": "sample-01", "text": "Mai nhìn dòng sông.", "parameters": {"seed": 42, "speed": 1.0}}]
}
```

`examples/manual-host-runner.py` invokes the same entry point for a Kaggle notebook shell or an already
running Modal container. It has no `.remote()`, API submission, dependency installation or download code.
Receipts and `study.json` live under `assets/evidence/portable/<run-id>`; retain this directory plus the exact
manifest when resuming. Identity excludes host path names, includes pinned dependency lock, worker source,
voice/preset/model revision, backend and every item. Cross-backend transfer is refused; GPU needs a separate
study identity. No cross-platform bit-exact claim is made.

## Remaining GPU gates

1. Review a local tokenizer/codec loading implementation that avoids upstream `trust_remote_code=True`;
   preserve model/voice/reference identity and review all code dependencies. Current constructor is refused.
2. Review exact PyTorch/CUDA/Linux wheels and required safetensors/codec artifacts with sizes/SHA-256.
   The current hash locks are **Windows CPython 3.11**, not a reproducible Linux/CUDA lock. Nothing installed.
3. Independently verify GPU RAM, host RAM and storage needs; retain existing guards and establish a separate
   reviewed GPU resource manifest. GPU presence alone is insufficient. No unsupported ONNX CUDA substitution.
4. Owner explicitly chooses/authorizes provider/session and cost/free allowance before dispatch. Provider
   credentials being Configured do not mean Authenticated or Ready. Verify current provider terms then.
5. Run real one-item equivalence/QC, warm batch, interrupted-item resume and corpus listening; only then
   expose a remote provider in Settings. No arbitrary code pickles, paid fallback or hidden key rotation.

The portable API rejects `pytorch-cuda` with `GPU_NOT_READY` before loading a model or calling a provider.
Local batch test results and actual resource measurements are in [the sprint report](STORYTELLING_PROSODY_REPORT.md).
