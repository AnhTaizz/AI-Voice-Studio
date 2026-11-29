# Candidate model audit — 2026-11-28

Phase 2 update (technical readiness and measured counts: [PHASE2_REPORT.md](PHASE2_REPORT.md)):

| Engine / reviewed bundle | Immutable revision | Required inference files | Presets and controls | Rights boundary |
|---|---|---|---|---|
| Nano | `aba295eb96a6fa6003ebe417cc1f2802a7adc1dc` | Existing 281,771,889 bytes; no duplicate download | 11 SDK presets; seed, speed; 24 kHz CPU | Apache-2.0 declaration; upstream preset-consent assertion; Owner listening pending |
| Turbo fp32 | `61b85e3d937fbbacb387714180e8182823512523` | 520,302,154 bytes total / 11 allowlisted files incl. codec/cards | 25 actual SDK 3.8.5 presets; no seed/speed/emotion control exposed; 48 kHz CPU | Apache-2.0 declaration; upstream consent assertion is not independent audit |
| Piper VAIS1000 medium | `613b6e5ad36ddca4e70e171957291483dc244d9f` | 63,228,719 bytes: ONNX, config, card; no training checkpoint | 1 actual config speaker, unknown gender; speed via length_scale; 22.05 kHz CPU | Runtime GPL-3.0; weights repo MIT; card dataset CC-BY-4.0; commercial voice identity NOT_CLEARED |

Turbo's decoder-only MOSS Nano ONNX dependency is pinned separately to
`ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae` (Apache-2.0 card). Only `decode_full.onnx` and
`decode_shared.data` are needed; no encoder, streaming codec, Torch, denoiser or cloning resources downloaded.
Manifests: `src/voice_studio/data/models/`; exact separate runtime: `config/piper.lock.txt` (7 packages).
Turbo reuses the existing `engine.lock.txt` / VieNeu 3.8.5 environment, not a second SDK install.
Discovery validates the installed SDK preset hash or Piper config against these manifests. The SDK Turbo
list has 25 presets even though older card text says 23. Preset descriptions/gender remain upstream metadata.

The requested [quangdung Piper checkpoint](https://huggingface.co/quangdung/Piper_checkpoint) remains gated
at the inspected revision below. No account disclosure/conditions acceptance/download occurred. The public
[rhasspy VAIS1000 alternative](https://huggingface.co/rhasspy/piper-voices/tree/613b6e5ad36ddca4e70e171957291483dc244d9f/vi/vi_VN/vais1000/medium)
was chosen for a bounded experiment, with rights distinctions preserved. Other public Vietnamese voices
with unknown or noncommercial dataset terms were not installed.

KhanhTTS OmniVoice survey only: main safetensors 2,450,344,144 bytes plus audio tokenizer 805,665,628
bytes (3,256,009,772 bytes before dependencies/cache). Upstream documents Torch/CUDA/FP16 inference;
it gives no verified minimum VRAM for this machine. Fit on the local 4 GiB GPU is unverified; no hardware
minimum is invented. Card Apache-2.0 does not establish dataset or reference-speaker commercial consent.
Integration would need a separate runtime/model allowlist, same TTSEngine/worker contract, explicit rights
review and a budget/hardware pilot in a later approved phase. No weights, Torch or remote compute were used.

The following table is the historical Phase 1A audit, retained for context; its deferred/installed decisions
refer to that phase. Current Phase 2 evidence supersedes those decisions for Turbo and public Piper only.

Primary sources were inspected without running repository scripts. Full Hugging Face metadata and SDK source
review evidence are outside Git at `AVS_ASSETS_DIR/evidence/upstream`. Only Nano's selected preset inference
bundle was downloaded. Hardware suitability claims below are upstream claims or explicit engineering
estimates; only the installed Nano path is measured locally.

| Candidate / primary source | Revision inspected | Checkpoints and dependencies | License / rights distinction | 1A decision |
|---|---|---|---|---|
| [VieNeu source](https://github.com/pnnbao97/VieNeu-TTS) | `2e3532fd65c00fc1862cf8ba89f309899453b4f7` | SDK 3.8.5 wheel reviewed; ONNX Runtime, sea-g2p, NumPy, soundfile; Torch optional | Source Apache-2.0; model/dataset/voice assertions must be checked independently | Chosen SDK, isolated environment |
| [VieNeu Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) | `61b85e3d937fbbacb387714180e8182823512523` | ONNX fp32/int8, safetensors and GGUF exist; additional codec artifacts required; CPU/GPU paths differ | Card Apache-2.0; retains third-party codec notices; dataset collection not independently audited | Deferred: larger dependency/artifact surface; no local measurement |
| [VieNeu Nano](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Nano) | `aba295eb96a6fa6003ebe417cc1f2802a7adc1dc` | 4 preset inference ONNX graphs + config/constants; 281,771,889 bytes including card; 24 kHz CPU | Card and SDK source Apache-2.0; upstream FAQ states preset consent/commercial output permission; corpus pipeline undisclosed | Installed, pinned and hash-checked; preview limitations retained |
| [Piper checkpoint](https://huggingface.co/quangdung/Piper_checkpoint) | `ac466f27429985d3444febcb9ecc13d3cec32fd5` | ONNX voices ~63.5 MB each; larger .ckpt files; gated access; compatible config/phonemizer needs validation | Card MIT, gating conditions require user acceptance; dataset and individual voice rights not independently verified; current Piper runtime has separate GPL-3.0 license | Deferred; no acceptance/account action or downloads |
| [KhanhTTS OmniVoice](https://huggingface.co/kjanh/KhanhTTS-OmniVoice) | `20d056b8ea5d8d578b4cbaf1f703012fa3798a84` | Main safetensors 2.45 GB + audio tokenizer 0.81 GB; OmniVoice/PyTorch path; do not load random_states pickle | Card Apache-2.0; corpus/preset/reference consent not established by that label | Deferred; 4 GiB GPU suitability unmeasured, unsafe to assume fit |
| [F5-TTS Vietnamese](https://github.com/nguyenthienhy/F5-TTS-Vietnamese) | `e74db9d5a5e521bb930490e7cd7912438bf7ae84` | Fine-tuning pipeline; README links demo, Torch/torchaudio + FFmpeg/SoX; optional reference ASR may load a large Whisper | Source MIT does not settle F5 base/fine-tuned weights or training/reference data terms; exact production checkpoint not pinned in this audit | Deferred pending checkpoint/license/runtime review |
| [Dia Vietnamese](https://github.com/TuananhCR/Dia-Finetuning-Vietnamese) | `83ced6d731e5c6fa7340fa4d618e54ca40d18b08` | README links cosrigel/dia-finetuning-vnese, gated weights; Dia 1.6B, GPU, upstream guide asks 150 GB free | Source Apache-2.0; linked weights/data/voice permissions separate, not fully verified | Deferred; guide conflicts with current 25 GiB envelope; no weight download |
| [ViFastTTS small](https://huggingface.co/dvchd/vifasttts-ngochuyen-small) | `f596bd4d139471463d1eb9c85d73307fe0e864d4` | acoustic ONNX 31.6 MB + vocoder 54.2 MB; .pt and custom bundles also present; runtime/config compatibility not tested | Card CC-BY-NC-4.0; code/dataset/voice permissions require separate review; no inference rights inferred beyond card | Deferred; no checkpoint execution |
| [v-tts](https://github.com/tronghieuit/v-tts) | `e22eef3267869375e40a096b376cde94aa41e610` (dev) | README claims 74.8M, CPU, zero-shot; Torch app/source path; standalone EXE not executed | GitHub reports NOASSERTION/Other; exact license scope, weights/data/voice terms unresolved | Deferred pending complete artifact/license audit |

Nano manifest: `src/voice_studio/data/model.lock.json` contains exact sizes and SHA-256 per installed file,
SDK version and preset JSON hash. Current SDK 3.8.5 has 11 preset voices and defaults to Minh Quân;
the card mentions 6/11 voices and Adam in older examples. It also contains outdated cloning text. The
installed adapter exposes only tested Vietnamese preset inference and speed, not cloning/emotion/training.
Long or unusual sentences can drop/garble syllables according to the card; audio needs human review.

License provenance is not a legal certification. Code license, model weights, dataset terms and voice
identity permissions remain separate fields. Do not extrapolate source MIT/Apache to all artifacts or use
an uploaded voice without the needed rights. Favor ONNX/safetensors; no `.ckpt`, `.pt`, `.pkl` was loaded.
