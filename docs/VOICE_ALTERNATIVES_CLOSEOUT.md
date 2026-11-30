# Vietnamese voice alternatives — 2026-11-30

**Keep the installed Ngọc Huyền Turbo identity as baseline. No new candidate currently has evidence
for every requested criterion.** Naturalness, softness, expression and identity stability below are
evaluation targets, not listening results. No weights, audio demos or new environments were downloaded;
no inference, remote job or commercial clearance was performed. Research fetched public text/metadata.

Prefer an explicit safetensors/ONNX allowlist covering the **whole** inference chain, including codec,
speaker encoder and vocoder. A safe main file or Apache metadata badge alone is insufficient. Pin code,
config, tokenizer and dependencies; reject remote-code/pickle/implicit downloads. These are the existing
project gates, not new exceptions. Full metadata/file hashes for the five refreshed releases are in
[alternative-metadata.json](evidence/consolidation/alternative-metadata.json).

## Prioritized shortlist

| Priority / candidate | Female / expression / identity | Safe artifacts and commercial position | Kaggle GPU assessment / next evidence |
|---|---|---|---|
| 1. **Existing VieNeu v3 Turbo**, same pinned release; broaden listening among already installed female presets | Existing Ngọc Huyền baseline; other female presets can be auditioned later. Reference conditioning and experimental inline cues; installed adapter has no calibrated emotion/style scalar or Voice Design. Keep preset/reference identity fixed. | Existing reviewed safetensors + ONNX chain. Author explicitly permits commercial bundled presets/output and asserts speaker consent. Current card says reading-style parameter is ignored. No new security exception needed for the existing reviewed path. | Only candidate here with retained actual T4/import evidence in this project. Phase 3B smoke is short, not long-form or quality acceptance. First action can be listening to existing WAVs, with zero new compute. [Author card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/61b85e3d937fbbacb387714180e8182823512523/README.md). |
| 2. **ShiniChien/Qwen3-TTS-12Hz-1.7B-Vietnamese**, newly found | Vietnamese instruction/style fine-tune; 30 named speakers. Female suitability/softness and stable identity untested. CustomVoice instruction is not proof of arbitrary Voice Design. | Selected final `checkpoint-epoch-4` has model and speech-tokenizer safetensors, 4,515,900,412 bytes combined. Card advertises Apache-2.0, but TTSDistil datasets/teacher-output terms and individual voice provenance are not established. Vendored runtime needs review. **Rights/runtime review pending.** | Example uses BF16 + FlashAttention 2; do not copy onto T4. Review a supported FP16/FP32 + SDPA path, resource envelope, full vendor source and frozen codec first. H200 is the training host, not an inference requirement. No measured Kaggle compatibility. [Author card](https://huggingface.co/ShiniChien/Qwen3-TTS-12Hz-1.7B-Vietnamese/blob/59bffd579f797c244a23a99f1e3c69c9893a0ffb/README.md). |
| 3. **dolly-vn/Vira-TTS**, newly found | Vietnamese Qwen2-0.5B adaptation; 3–12 s reference cloning offers a fixed-voice hypothesis. No documented free-form design or explicit emotion control; mild female delivery depends on consented reference and listening. | Main safetensors 1,310,858,672 bytes, Apache-2.0 card. External codec/SR loader formats, licenses and voice/data rights are not fully reviewed. Native output is 16 kHz; 48 kHz uses FlashSR. **Not yet an end-to-end safe inference bundle.** | Card recommends CUDA with 6 GB+ VRAM; that is an author recommendation, not our measurement. Review `lmdeploy`, `ncodec`, `fastaudiosr` and disable hidden downloads; isolate optional SR. No security exception proposed. [Author card](https://huggingface.co/dolly-vn/Vira-TTS/blob/e02c6c66be27a93093e6b3eeb333d6e60fb5848a/README.md). |
| 4. **dinhthuan/neutts-air-vi**, newly found | Vietnamese 0.5B reference cloning; no documented Voice Design or native emotion scalar. Fixed reference/transcript can be tested for identity, not assumed stable. | Main safetensors 1,105,860,992 bytes; repo also contains training `.pth/.pt/.bin` which must be excluded. Apache card; codec access/terms and reference/data provenance need review. Demo uses disallowed `trust_remote_code=True`; a reviewed built-in loader path is required. | Model is small enough to investigate for 16 GB GPUs, but BF16 example is unsuitable for unreviewed T4 execution. No measured inference or complete frozen safe runtime. [Author card](https://huggingface.co/dinhthuan/neutts-air-vi/blob/df61981b9af962dd56b55c7580e86ff7aee450b2/README.md), [codec publisher](https://huggingface.co/neuphonic/neucodec). |

The new candidates are **RESEARCHED**, not TESTED, GPU_VERIFIED or PRODUCTION_READY. A source/runtime
review may establish a policy-compliant path; this report grants no approval to download or execute.
Weights-only size is not peak VRAM. T4 dtype compatibility, codec residency, setup space, KV/activation
memory and actual runtime must be measured in a future separately authorized study.

## Existing shortlist retained with explicit exclusions

| Candidate | Current disposition |
|---|---|
| **VoxCPM2** | **DEFERRED**. Offline RCA could not select the failing architecture check from retained r2 logs. Official VAE remains `.pth`; main BF16/T4 and full runtime still unverified. No new CPU/GPU run or conversion exception. Research branch only. |
| **KhanhTTS-OmniVoice** | Vietnamese/reference-cloning research comparator. Card's Apache badge does not resolve the base pretrained CC-BY-NC constraint or its own research-use language. Existing pins/locks may support a future noncommercial study; commercial acceptance fails. [Author card](https://huggingface.co/kjanh/KhanhTTS-OmniVoice), [base license section](https://huggingface.co/k2-fsa/OmniVoice/blob/main/README.md#license). |
| **OmniVoice base** | Safetensors/voice-design comparator, but pretrained weights explicitly CC-BY-NC. Prior pinned parser rejects Northern Vietnamese accent and arbitrary happy/sad attributes; voice-design metadata is not an expressive Vietnamese listening result. Keep noncommercial research only. [Publisher card](https://huggingface.co/k2-fsa/OmniVoice/blob/main/README.md#license). |
| **G-OmniVoice** | Vietnamese cloning/design claims, but gated assets and inherited base/codec rights remain unresolved. Prior pinned OmniVoice parser rejects the example's Northern Vietnamese accent. No independent listening or fully hashed accepted inference bundle. [Publisher card](https://huggingface.co/g-group-ai-lab/g-omnivoice). |
| **ViFast Ngọc Huyền** | Existing pinned card/license `f596bd4d139471463d1eb9c85d73307fe0e864d4` restricts weights/voice to noncommercial research. One voice, no Voice Design. Retain prior Phase 3C evidence; not a commercial replacement. [Pinned license](https://huggingface.co/dvchd/vifasttts-ngochuyen-small/blob/f596bd4d139471463d1eb9c85d73307fe0e864d4/LICENSE.md). |
| **IndexTTS2 Vietnamese**, newly reviewed | Stronger emotion/reference/duration controls on paper, but required `gpt.pth`, `s2mel.pth` and other `.pt` files violate the current policy. Card explicitly says commercial use requires IndexTTS-author permission despite Apache metadata. **Exclude from immediate trials.** [Pinned author card](https://huggingface.co/dinhthuan/index-tts-2-vietnamese/blob/4bbf2dea317dc2b6f1abfb526da373efc980745b/README.md). |
| **Official Qwen3-TTS VoiceDesign / Chatterbox multilingual** | Qwen's official ten-language list does not include Vietnamese; do not substitute it for the community Vietnamese fine-tune. Chatterbox's published multilingual list also omits Vietnamese. Neither is an immediate Vietnamese candidate. [Qwen publisher](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign), [Chatterbox publisher](https://github.com/resemble-ai/chatterbox#supported-languages). |

## Recommended decision

Use the reviewed Turbo path and existing audio for the nearest-term female-voice selection. Keep a
fixed preset ID/revision and same-text listening comparisons; do not change the default automatically.
For new model research, prioritize the Vietnamese Qwen fine-tune's provenance/vendor/dtype review,
then Vira's complete codec/runtime/license review. A failure to clear either gate is a valid exclusion.
Do not replace the commercial requirement with a noncommercial OmniVoice pilot.

A later authorized test should bind source/runtime/voice/reference hashes, compare the same Vietnamese
passages, keep Owner scores blank until listening, and measure omissions, names, emotional restraint and
identity drift. Only after a promising short comparison should 5/15/30-minute stability trials be
proposed. No new session, model download, consent claim or quality winner is implied here.
