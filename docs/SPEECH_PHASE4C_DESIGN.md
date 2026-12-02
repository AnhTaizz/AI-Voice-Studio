# ADR 0040 — Local corpus STT and retained Turbo long-form pilot

2026-12-01. Owner Phase 4C; inherits `2198017`, canonical main stays `0a6cf2c`.

Use one ASR engine: faster-whisper 1.2.1, multilingual Whisper Base converted to CTranslate2,
revision `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`, CPU INT8, two CPU threads. This is STT,
not another TTS engine. OpenAI Whisper code/weights, faster-whisper and CTranslate2 declare MIT.
Base fits the existing storage budget; the larger Small conversion plus its environment did not.
Original PyTorch Whisper would add Torch/residency and checkpoint-loader review without benefit here.
Vietnamese accuracy on this machine remains an explicit listening/manual-correction limitation.

## Install and security boundary

`config/stt-windows.lock.txt` pins the 24-package Windows x64 CPython 3.11 closure by wheel URL/SHA-256.
`data/stt-model.lock.json` pins four native model/tokenizer/config files (147882941 bytes), reviewed SDK
sources/native CT2 extension, options, minimum RAM and runtime versions. Native CT2 `model.bin` is not
Python pickle. Do not use torch.load, trust_remote_code, arbitrary Hub repositories or implicit downloads.

The local STT environment shares only byte-compared existing pinned dependencies via a single reviewed
`studio-shared-runtime.pth` path to the VieNeu environment: ONNX Runtime, numpy, tokenizers, hf-xet and
huggingface-hub. Engine lock SHA, path, versions and STT loader hashes are checked. Original environment
files are unchanged. Duplicated files created for STT were removed only after full content comparison;
this reduces actual storage, not resource accounting. The full STT lock still declares the entire closure.
A clean install may keep all wheels separately only when preflight permits that full size. Never silently
substitute another Python environment. No package resolution/install/download occurs during transcription.

All model loads are local/offline in `-I -B` credential-filtered subprocesses. Hub/Transformers offline,
no implicit token, CUDA hidden. The existing local executor lock excludes simultaneous TTS/STT loads.
The STT guard requires 2 GiB available, like Turbo; enrollment remains 3 GiB. No cap or guard is reduced.
GPU STT is NOT_INTEGRATED/NOT_VERIFIED; selected CPU dependencies are not CUDA runtime approval.
PyPI vulnerability metadata was reviewed for all 24 selected pins; no entries were reported at review.
This is not a claim of an exhaustive independent vulnerability audit.

## Candidate, cache and review contract

The existing durable StudioTasks executor handles `corpus_stt`, at most 32 active clips per request,
at most 120 seconds each. Explicit language or auto; segment/word timestamps and detected-language
probability are retained. Receipt/progress per clip precede the next clip. Stop takes effect between
clips; parent monotonic timeout preserves validated partial receipts. Restart never automatically retries.
Explicit resume reuses sealed receipts/cache and processes missing clips. Worker/fatal/per-item exceptions
and tracebacks stay in local diagnostics; the child has no application credentials or whole-env dump.

Subject = audio checksum + model revision + dependency/source fingerprint + language + effective options.
Cache JSON and worker receipts carry content hashes; audio/model/duration/timestamp bounds are validated.
Missing/corrupt identity fails explicitly. Transcript candidates never grant QC, Owner or training approval.
An empty editable transcript may be filled as AUTOMATIC/OWNER_REVIEW_REQUIRED. Existing manual text,
approved text and concurrent edits win; compare-and-swap metadata versions prevent late overwrites.
Explicit candidate adoption remains review-required. Manual edits record origin and invalidate any implied
alignment; timestamps are ASR estimates, never forced alignment or proof of word/content accuracy.

Corpus-only profiles require explicit storage/processing rights and cannot enroll/clone/approve production
voices. The existing custom-reference workflow still requires clone rights. Corpus snapshots/export preserve
ASR provenance and timestamps alongside engine-independent language/speaker/source fields. Existing
reviewed-only export gates remain. A training-readiness endpoint compares snapshots to the pinned official
Turbo schema; it does not preprocess, encode, train, grant rights or create adapters/checkpoints.

## Production pilot and retained artifacts

Reuse the baseline Ngoc Huyen preset and existing portable runner/Workspace/Quality Lab. Authored text,
25 segments, real kill after three receipts, explicit resume, checksum preservation, one-segment regeneration,
segment cache and native WAV/SRT export. No rerender of the Phase 4B studies, no default sampling/pause,
pitch, rate or dictionary changes and no inferred emotion/quality winner.

Forced regeneration now appends a job/version while keeping an already valid global cache artifact intact.
The old implementation replaced that valid cache WAV; a targeted regression proves old SHA/mtime remain.
One completed native export is registered through the existing bounded `QualityStudio.save` metadata
contract (1 MiB reservation), with no duplicate export/audio copy or new study execution. `prepare` for a
new two-export A/B study still reserves 128 MiB and may be blocked by storage; that guard is unchanged.
All listening and production approval remains Owner-controlled. No remote compute, paid services,
training, source copy, push or merge is authorized by this ADR.