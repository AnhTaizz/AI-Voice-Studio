# Phase 4A — VieNeu Turbo Custom Voice & Corpus Foundation

2026-12-01, Asia/Bangkok. Work is on `feature/vieneu-custom-voice`, based on stable main
`0a6cf2ca2cc5320a77efb1d275ca70dd02eda36b`. No research implementation was merged into main.

## Outcome and honest readiness

The existing React/FastAPI Voice Library, Registry, ProductionService, providers, local worker, durable
tasks and Quality Lab are extended. This is not a second voice registry or benchmark framework.
Owner confirmed no consented source recording is available. Real custom voice cloning/listening is
**BLOCKED_INPUT**, and enrollment also has **BLOCKED_BACKEND** until its four pinned ONNX assets
are installed. No custom human voice is invented, borrowed from a preset, or marked approved.
The report's validation section distinguishes fixture Engineering evidence from actual voice inference.

Owner selected VieNeu Turbo over Qwen in R4. **Qwen ARCHIVED / NOT_SELECTED**, **VoxCPM2 DEFERRED**;
Turbo is the primary engine, Nano remains the lighter preset preview engine. A Turbo custom reference
is always previewed on Turbo; it is never silently rerouted to Nano. Model/provider abstractions remain.
R4's 30 Qwen WAV + 4 Ngọc Huyền WAV, all diagnostics/manifests and all research branches/history are
retained. R4's separate immutable localhost listening artifact remains available.

## Capability audit against exact installed versions

Base model: `pnnbao-ump/VieNeu-TTS-v3-Turbo@61b85e3d937fbbacb387714180e8182823512523`.
SDK: existing `vieneu==3.8.5`, exact engine wheel/dependency lock unchanged. Base CPU engine is the
existing FP32 ONNX adapter with a 48 kHz MOSS decoder. GPU PyTorch/T4 preset inference was verified
historically in R4; **custom-reference GPU transport is not implemented or claimed** in Phase 4A.

Official current upstream was inspected at GitHub commit
`2e3532fd65c00fc1862cf8ba89f309899453b4f7`, separately from installed SDK/model pins.
Downloaded audit material is small source/documentation only, kept under the ignored local evidence
folder with URL/SHA-256; no upstream script is executed and no SDK/model is upgraded.

| Capability | Upstream / installed SDK evidence | Studio Phase 4A | Actual validation boundary |
|---|---|---|---|
| Audio-based clone | `V3TurboVieNeuTTS.encode_reference/add_voice`; `OnnxV3LiteEngine.prepare_reference` | Consented reference workflow and isolated enrollment adapter | Technical fixture; real human reference BLOCKED_INPUT |
| Speaker embedding | 192-dimensional ONNX speaker encoder | Numeric JSON, bounded finite validation, hash-bound to model/runtime/reference | Contract/cache checks; actual encoder weights not installed |
| Reference codes | MOSS encoder, `(T,16)` integer codes; 12.5 frames/s | Cached once per immutable reference version; subsequent preview/inference reuses verified codes | Fixture reuse and corruption refusal; no real enrollment claim |
| Custom voice registration | SDK can persist speaker embedding/codes | Existing `voices` records; stable profile identity, distinct immutable reference records | Fixture preview → explicit Owner approval → production workspace reuse |
| Reference requirements | Installed SDK caps at 8 seconds; upstream recommends 3–8 s clean speech | Explicit 3–8 s selected segment, mono PCM16 48 kHz derivative; no silent truncation | Actual WAV/MP3 decoding, checksum/QC tests |
| Reference transcript | Turbo uses audio, not a mandatory reference transcript | Optional reference transcript; manual corpus transcript required for snapshot | Manual transcript persistence/version checks |
| Style | SDK `style` argument is deprecated/ignored; reference carries reading character | Owner style label + another same-speaker reference version | No guaranteed emotion/style control; needs human A/B |
| CPU ONNX | Speaker/fbank and MOSS reference encoder support torch-free CPU | Same pinned SDK through offline isolated local worker | Base preset regression separated from missing enrollment assets |
| GPU PyTorch | Official SDK accepts embedding/reference codes | Architecture retained; no new GPU route or dispatch | Historical preset GPU proof only |
| LoRA | Official single-speaker fine-tune/merge pipeline | Phase 4D contract below; no training UI pretending to run | NOT_RUN |
| Adapter inference | Official merge produces a new PyTorch model cohort | Future separate pinned model/adapter identity | CPU ONNX base graphs cannot accept the LoRA automatically |

Official primary references:

- [SDK custom voices and reference enrollment](https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu/v3turbo.py).
- [Pinned base model card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/61b85e3d937fbbacb387714180e8182823512523/README.md).
- [Pinned official fine-tuning guide](https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/finetune/README.md).
- [Actual training script](https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/finetune/train_lora.py),
  [adapter implementation](https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/finetune/vieneu_lora/lora.py).

Code and base weights declare Apache-2.0. Those declarations do not establish rights to a particular
speaker identity or recording. Preset consent statements are upstream assertions, not independently
verified clearance. New references require explicit source, speaker, consent evidence and permission
to store/clone. Commercial and training permissions remain separate declarations with **PENDING**
review; listening approval does not grant either. No voice scraping, automatic collection or synthetic
training corpus was used.

## Registry, lifecycle and storage

An additive `voice_assets` metadata table lives in **existing `registry.sqlite3`**, leaving existing
immutable `voices`, jobs, presets, ratings and model rows intact. Registry `user_version=3` remains;
unknown schema versions still fail. A one-time SQLite backup precedes table creation, in addition
to the full Phase 4A pre-change local backups. Owner display rename/archive affects the metadata
profile, not immutable synthesis identity or old cache keys. Archive hides new selections; historical
WAVs and jobs remain readable. It does not delete files or speaker versions.

Stable profile `cv-<uuid>` identifies a speaker; `cv-<uuid>-r0001` identifies a registered immutable
reference version. A new reference never overwrites another. The custom model cohort
`vieneu-turbo-reference-v1` is an explicit adapter identity over the same pinned base assets;
no base preset model identity or weight files are modified or copied. Future `fine_tuned` voices must
register a distinct model/adapter cohort; they are not enabled by metadata alone.

Under `AVS_ASSETS_DIR`:

```text
voices/<voice_id>/
  metadata.json                 current metadata mirror; SQLite authoritative
  metadata.vNNNNNN.json         immutable metadata history
  rights.json                   original Owner declaration
  raw_audio/                    original uploads + separate normalized derivatives
  references/rNNNN/             selected PCM16 WAV, provenance, cached numeric enrollment
  corpus/<clip_id>/             clip WAV, original metadata and transcript version records
  datasets/<hash-prefix>/       immutable manifest carrying full SHA-256 version
  adapters/                     reserved, empty; no training
  evaluations/                  preview receipts bound to job/WAV/reference hashes
```

All metadata includes speaker/source lineage; clips record original source SHA, source audio ID,
start/end, transcript, language, style label, duration/rate, QC, rights and dataset version. Source
checksums identify recording groups for a future split. New files can be appended to the same voice.
Cross-voice audio IDs are refused; no default dataset combines speakers. A corpus snapshot deep-copies
clip versions/rights and pins the base model, has a content hash, and is never rewritten after transcript
edits. Its purpose is corpus inventory, **training_authorized=false**. It is not a training checkpoint.

Windows long temporary paths use the extended Win32 path form for atomic JSON writes. Dataset directory
names use 24 hex characters while full 64-character version and collision checks remain in the manifest.
Raw/audio publication, storage/RAM guards, existing local OS lock and bounded worker timeouts remain.

## Working UI/API flow

Voice Library exposes **Built-in Voices / My Voices / Add Voice / Archive**, metadata/details,
source playback/download, QC, numeric start/end selection, reference playback, manual transcript,
corpus transcript edits, snapshot download, preview status and explicit listening approval.
WAV/MP3/FLAC/OGG/M4A/AAC are accepted through the existing installed FFmpeg/ffprobe, not a new dependency.
Upload is streamed with a 64 MiB cap. One audio stream, <=600 seconds, forced local demux, protocol
restriction, decoder timeout and no shell are enforced. A separate derivative is mono PCM16 48 kHz;
no unrequested loudness normalization or denoising is performed. Raw bytes/checksum remain unchanged.
Reference QC rejects clipping, near silence and >50% silent samples. QC cannot verify speaker count,
consent, transcription, background music or vocal similarity; Owner review remains necessary.

Preview is a durable task in the existing executor. Enrollment uses only preverified local assets;
missing/corrupt files or pinned SDK mismatch fail visibly. Numeric JSON replaces any unsafe pickle
voice cache. Enrollment binds raw selected-reference SHA, reference version, voice, base model,
runtime fingerprint and source hashes. Production cache identity includes the registered voice/model/
reference/version. Corrupt enrollment is refused even on a synthesis cache hit. A successful preview
does not approve production. Only explicit Owner listening approval, tied to a valid preview job and
WAV checksum, makes that reference selectable in production. Rename cannot silently re-encode or
substitute the reference; archive blocks further custom generation without removing history.

The enrollment add-on manifest pins 4 files (116,287,748 bytes, about 110.9 MiB) from the same model
and codec revisions: speaker encoder, denoiser, MOSS encoder ONNX and its external data. Metadata hashes
were checked against official Hub LFS metadata. They are **NOT DOWNLOADED/NOT_INSTALLED** in this phase;
there is no automatic install or inference-time download. Existing base model and decoder are reused.
No safe-loader policy was relaxed. Adapter source/frontend hashes are recorded separately from models.

## Quality Lab experiment

The four authored R4 texts are reused in `examples/custom-voice-listening.vi.json`: narration, dialogue,
inner monologue and Japanese names. The existing QualityStudio accepts a `custom_reference` study:
A = explicit installed Turbo preset, B = custom reference, C = optional second reference of **the same
speaker**. Source text, immutable configuration, pronunciation mapping and metrics are pinned.
Existing project/segment production, player, blind labels/reveal, Owner review and native export are reused.
Duration, inference/load/RTF and worker memory come from existing receipts; no voice quality score is
fabricated. Real custom A/B/C and voice consistency are **BLOCKED_INPUT/BLOCKED_BACKEND**. Tone-based
contract tests do not establish quality, pronunciation, speaker similarity or style controllability.

## Phase 4D contract only — no training executed

Pin the base model revision above, a reviewed training-code commit, dataset manifest/version/clip hashes,
source recording groups, exact runtime dependencies and explicit training consent. Current official input
is `metadata.csv` with `file_name|text`, one speaker, clean 3–15 s clips. The pinned preparer emits
`train.parquet`: `file_name,text,phones,codes,speaker_embedding,duration`. One LoRA represents one voice;
current official training conditions on phonemes + speaker embedding without in-context reference codes.
Do not substitute stale web excerpts describing a multi-speaker pipeline.

Official defaults: rank 16, alpha 32, dropout 0.05, backbone attention/MLP projections, learning rate 2e-4,
3 epochs, effective batch 16. These are research documentation, not an executed/preset training recipe.
No BF16 default is approved for a T4. Dtype/device and safe loading need their own future gate.

Split **by source recording checksum/session before segmentation**, with disjoint train/validation/test
recordings and speaker identity fixed. The upstream shuffled-row eval split is insufficient to prevent
leakage across cuts of one recording; Phase 4D must supply the grouped split and persist it.

Store adapter safetensors/config, extra trainables, base revision, dependency/code hashes and evaluation
receipts under `adapters/<run_id>/`. A merged model is a new model/version; it never overwrites base
assets. Official intermediate `checkpoint-*` folders save adapters, not demonstrated optimizer,
scheduler/RNG/dataloader full state; no resume flag/full-state resume was found in the pinned trainer.
Do not label them full-state checkpoints or promise exact resume. Full-state safe resume needs explicit
optimizer/scheduler/RNG/step/data-cursor state and verification before a later training run.

The pinned trainer uses `trust_remote_code=True` and a hub loading helper; it is **not approved to run
unchanged** under Studio's safe-loader policy. Phase 4D needs a reviewed local safe loader with pinned
architecture, tokenizer and safetensors, without that flag or pickle. Kaggle/Modal portability is only
an artifact contract: immutable input, authorization, resource budget, outputs, hashes and partial recovery;
no dispatch, provider setup or training session is created here. Reevaluate the same four authored texts,
held-out source recordings and extended narration, blind with Owner feedback and no automatic winner.
Never train on all historical TTS WAVs or assume preset/synthetic audio grants training consent.

## Validation and remaining blockers

Actual commands/results and URLs are completed in the ignored local evidence folder
`.local/voice-studio/phase4a-20261201/closeout.json` after verification. The full offline suite passed
201 tests / 5 opt-in skips at the first regression checkpoint. Build/TypeScript and Ruff passed.
The real Nano smoke passed; real Turbo smoke was resource-skipped (850,800,640 bytes available,
2,147,483,648 required), with the guard intact. Further final targeted/browser results are recorded
in the closeout; a skipped real test is never runtime PASS.

No paid/remote compute, training, new TTS model exploration, research push/merge or cross-project work.
All historical audio, SQLite/dictionaries/ratings, `.env` and staging WIP are checked against the Phase 4A
baseline. The live Voice Library URL and final preservation counts are recorded in the final closeout.

### Final technical verification

- Whole offline regression checkpoint: **201 PASS, 5 opt-in SKIPPED**. Final dedicated custom suite:
  **12 PASS**, including real MP3 decode, silent-reference refusal, immutable snapshot tamper detection
  and end-to-end QualityStudio A/B/C with a synthetic tone/mock enrollment in disposable data.
- Browser: custom import/QC/source playback/raw checksum/reference/manual transcript/snapshot/readback/
  archive/mobile flow PASS; existing Quality Lab and production workspace/browser scenarios PASS.
  Initial accessibility/pending-save/mobile layout issues were fixed and the affected flow rerun.
- Ruff lint/format, TypeScript and production Vite build PASS. No dependency/SDK or model weight download.
- Installed Nano actual CPU inference PASS. Turbo actual smoke was **SKIPPED_RESOURCE_GUARD**, not PASS:
  850,800,640 bytes available vs 2,147,483,648 required. No guard reduction or CPU/GPU/provider fallback.
- Real custom human voice: **BLOCKED_INPUT** as confirmed by Owner; local reference encoder add-on:
  **BLOCKED_BACKEND**. Thus the technical workflow is verified; overall real custom-voice delivery remains
  **PARTIAL**, not an unqualified cloning/quality Engineering PASS.

Owner preview: **http://127.0.0.1:60815/voices**. Use Add Voice only with consented input; My Voices
starts empty in live data. Technical fixtures were kept in disposable test assets, not registered as
Owner voices. R4 listening/evidence remains at its separate local Lab. All source changes remain on
`feature/vieneu-custom-voice`; canonical `main` ref remains `0a6cf2c`.

The preservation evidence counts every historical WAV and existing row against the baseline. The real
Nano deterministic cache refresh wrote identical bytes with a new mtime; its original mtime was restored
after verifying the original size/SHA, without modifying audio bytes. Its new output/job is retained.
A Nano engine-validation receipt may be refreshed by the successful real smoke; original registry backup
and original job/audio remain. No Owner dictionary/rating/listening feedback is rewritten.


Preservation audit detail: inherited startup reconciliation marked 36 **unexecuted remote pending**
job slots interrupted. Their only changed fields were status/error, with zero attempts, no claim or
result. A guarded transaction restored only those two fields from the pre-task backup after verifying
all other columns and expected transition. No remote dispatch/reservation or attempt was created.
The final audit has zero changes to old jobs/Owner data. The successful Nano smoke adds one local job/
attempt and refreshes one engine-validation receipt; all old audio, feedback, dictionary and rating
records remain. This is a local preservation correction, not a change to generic recovery/provider policy.

Final asset audit: **1,602 pre-task WAV paths unchanged** (size/mtime/SHA); 1,604 paths after the single
Nano smoke, with two new output/attempt copies of one sample. SQLite integrity is `ok`; `.env` and
staging WIP match the baseline. All 11 research/preserved-WIP refs are retained. Publication scan checks
29 changed/new source/docs/test files: no credentials, large artifacts, model weights or audio committed.
