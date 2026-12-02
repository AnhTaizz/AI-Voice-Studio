# Phase 4B — Future training contract (execution disabled)

This extends ADR 0037's training survey. No trainer, adapter loader, GPU dispatch or training endpoint is
implemented. Exporting an Owner-reviewed corpus inventory grants neither legal training clearance nor
production approval. Generic corpus metadata is independent from VieNeu and language.

## Required immutable run binding

| Field | Required meaning before a future training run |
|---|---|
| corpus_version | Full SHA-256 of the exact immutable reviewed snapshot |
| dataset_manifest_sha256 | Canonical manifest digest plus file SHA; verify every WAV and transcript |
| split_manifest_sha256 | Frozen group assignments, seed/version, no raw recording/overlapping derivative/exact PCM across splits |
| rights_receipt | Explicit scope, speaker/source/evidence, Owner training authorization bound to this corpus; pending declarations block execution |
| model_identity | Engine family, exact model revision and source, weights/config/tokenizer/codec hashes, language support |
| runtime_identity | Pinned dependency URLs/hashes, safe-loader implementation, target platform and tested device |
| training_configuration | Exact approved method, LoRA rank/alpha/targets/dropout, optimizer/scheduler/lr, steps, batch/accumulation, seed, dtype, device and budget |
| evaluation_corpus_version | Frozen held-out prompts, language/names/dialogue/inner-monologue/style categories, baseline audio and parameters |
| output_identity | Separate model/adapter ID, parent model revision, corpus/split/config/runtime identities and artifact checksums |

Current portable export splits by original recording SHA, uniting groups sharing exact clip PCM. It
removes identical audio+labels from training rows and rejects conflicting labels. Fewer than three
independent groups leaves validation/test empty and reports INSUFFICIENT_INDEPENDENT_SOURCES.
Recording-session correlations still need human grouping review; this simple split is not a proof of
statistical independence. Do not split adjacent clips randomly to fabricate validation coverage.

Portable `manifest.json` and UTF-8 `metadata.jsonl` retain speaker, language, style, manual transcript,
source time bounds/SHA, review receipt, native derivative SHA/rate/duration and QC uncertainty. Source
filename and engine-specific phonemes/codes are not required by this generic dataset format. Adapting
this manifest to a trainer is a separate, pinned, verifiable step; no automatic phonemizer is run here.

## Adapter registry contract

Future adapter entries are append-only artifacts in existing external storage, with immutable adapter ID,
parent engine/model revision, LoRA configuration SHA, corpus/split/runtime/evaluation versions, safetensors
SHA and training-rights receipt. Status progression is RESEARCH → EVALUATED → OWNER_APPROVED; promotion
requires an explicit listening decision. Archive/rollback selects an older immutable identity and preserves
all audio. An adapter must never overwrite the base model or share its production cache identity.

CPU ONNX base graphs cannot automatically load a PyTorch LoRA. A merged model/export is a new revision
with its own safe-loader/runtime/codec equivalence gate. GPU PyTorch custom-reference support remains
unimplemented; existing preset GPU evidence does not certify adapter or custom inference.

## Checkpoint and resume contract

Distinguish `adapter_weights`, `merged_weights` and `full_state_checkpoint`. A weights-only safetensors
file has `resume_capable=false`. A future full-state checkpoint must pin and validate model/adapter,
optimizer, scheduler, scaler if used, global step, RNG states, sampler/shuffle/data cursor, split/config and
runtime. Use reviewed non-executable serialization; never enable pickle or trust_remote_code to obtain
resume. Strict safe loading and a real interrupted/resumed equivalence trial are required before the
registry may advertise resume_capable=true. No such result is claimed in Phase 4B.

## Evaluation and execution gates

Use the same held-out text, model/voice identity and effective sampling/pause/dictionary settings as the
baseline. Keep raw audio and feedback keyed to checksum. Assess intelligibility, omissions/repetitions,
Vietnamese tones, names, timbre consistency and long-form failures by listening; ASR/QC are signals.
Do not automatically select a winner or infer emotion-control support from style labels.

A future compute request additionally needs explicit Owner authorization, exact payload hash, one-session
reservation, latest start, runtime/cost ceiling and artifact collection authorization. Phase 4B authorizes
none of that. Current export sets training_authorized=false, training_ready=false and null training/model
configuration fields intentionally. There is no hidden runnable recipe in the package.