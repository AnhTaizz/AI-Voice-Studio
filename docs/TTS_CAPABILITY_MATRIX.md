# VieNeu capability research — 2026-11-29

Authoritative installed SDK: **3.8.5**, wheel SHA recorded in the existing model locks. All eight
inspected installed files are byte-identical to upstream commit
**`2e3532fd65c00fc1862cf8ba89f309899453b4f7`**. Evidence contains file SHA-256, byte counts,
function line ranges, original source snapshots and instrumented probes:
`AI-Assets/voice-studio/evidence/storytelling-prosody/research-source-probes.json`.
No checkpoint, model weights, extra dependency or speaker reference was downloaded for this research.

The matrix separates an implemented SDK data path from audible effectiveness. “Source verified” does
not mean the requested emotion, naturalness or similarity has passed human listening.

| Capability | Turbo ONNX CPU / upstream PyTorch GPU | Nano ONNX CPU | Installed Studio exposure / evidence |
|---|---|---|---|
| Emotion label/intensity | No general discrete emotion/intensity API verified. `style` resolves to the fixed natural token; high-level argument is deprecated/ignored | `style` accepted and ignored; no independent sadness/intensity scalar | **Unsupported**. Intention metadata only; never inserted into speech. [Turbo SDK][turbo], [Nano][nano], [ONNX][onnx] |
| Prosody / emphasis | No SSML or arbitrary emphasis-span realization found. Reference + phonemes + sampled acoustic codes influence output | Learned duration, style tokens and flow conditioning influence output | Additive pause, punctuation and segmentation implemented. **No verified emphasis control**. No equation between sampling temperature and emotion |
| Speaking rate | No speed path in the inspected Turbo infer implementations; extra kwargs are insufficient evidence | `exp(log_s) / speed` determines latent frame count before flow/codec; not simple sample-rate playback | Nano `.92/1/1.08` direction mapping within existing `.75..1.25` contract. Turbo refuses speed. Instrumented actual function: 109/100/93 frames; real audio results reported separately |
| Reference conditioning | Speaker embedding supplies an anchor; reference acoustic codes are appended in prompt. GPU enrolls reference with codec/encoder; CPU has lazy reference encoders | Speaker embedding enters duration/vector-field sessions; `[50,256]` float style tokens enter text and vector-field sessions | Existing registered preset only. New style/reference upload remains **unsupported**; required enrollment assets are not the reviewed preset bundle. Fixed identity is not a style slider |
| Speaker embeddings | 192-dimensional embedding transformed into an anchor, all-zero rejected | 192-dimensional x-vector enters graph feeds | Bundled identity already used. No embedding interpolation or automatic speaker switching. [ONNX][onnx], [Nano][nano] |
| Reference codes | Integer acoustic-code rows with reference conditioning; optional disabling exists in upstream | Parameter named `ref_codes` actually holds **float style tokens**, aliased to `style` | Not interchangeable. Adapter uses each engine's registered preset layout, never casts Nano style tokens as Turbo codes |
| Phoneme input | Low-level `infer(phonemes=...)` tokenizes the provided phone string into prompt rows | Low-level phone encoder maps known vocabulary characters, handles configured emotion token map | Studio internally phonemizes text; public phoneme override **not exposed**. IPA strings cannot be assumed compatible. [phonemizer][phones] |
| Non-verbal cues | Recognized cue parser preserves `<\|emotion_k\|>` tokens; trained/model-specific experimental path | Same text preprocessing; Nano maps configured tags to vocabulary characters | Actual parser probe: `[cười]`→1, `[thở dài]`→2, `[hắng giọng]`→3. `[buồn]`/`[nhấn mạnh]` unrecognized. **No new cue inserted; audible cues not validated**. Generic bracket text can be spoken |
| Sampling | NumPy CPU sampler applies repetition penalty, temperature, top-k then nucleus selection. GPU sampler/batching is a separate implementation | Steps/CFG/sway control flow integration; seeded initial Gaussian latent. Turbo temperature/top-k are not equivalent Nano controls; `_ignored` accepts some irrelevant kwargs | Turbo opt-in bounded `.65..1` temperature, top-k10..50, top-p.8..1, repetition1..1.3, frames128..300. Director uses fixed `.75` research profile. Nano Studio exposes only speed/seed; no invented temperature/emotion |
| Context awareness | Autoregressive KV cache is within one chunk; the inspected high-level chunk loop supplies current phonemes + fixed voice reference, not preceding/following narrative semantics | Current chunk text/style; no narrative history parameter | Director analyzes both neighbours; contextual segmentation chooses boundaries. **No native cross-segment emotional memory verified**. Metadata cannot extend the model's context window |
| Precision / devices | CPU uses explicit `CPUExecutionProvider`, fp32 reviewed here. GPU path uses PyTorch with CUDA/dtype resolution, separate codec and model loading | Inspected backend is ONNX **CPU-only** | Installed adapters expose CPU only; `CUDA_VISIBLE_DEVICES` cleared. No GPU acceleration can be inferred from a CUDA device being installed |
| Batch / streaming | SDK PyTorch static/continuous batching and streaming exist; CPU loop remains sequential. Streaming codec graphs are optional and absent from the decoder-only reviewed bundle | `infer_batch` loops texts; current helper can reuse one model sequentially | New manual research runner reuses one model per batch and commits each item. Production still isolates one worker/request. No production resident-worker change or GPU benchmark |

## Evidence beyond names/signatures

The Nano instrumented probe executes the installed `OnnxV3NanoEngine.infer` function with fake graph
sessions: speed changes latent T; speaker/style actually occur in graph feeds; equal seed recreates equal
noise. It does **not** execute model graphs or generate speech and is not an RTF/quality benchmark.
The cue probe executes the installed literal parser without loading weights. The source tracing follows
Turbo sampling into `_sample`, reference codes into `_build_rows`, speaker embedding into `_speaker_anchor`,
and Nano controls through graph inputs, duration and Euler integration. Source hashes are retained.

The old real Ngọc Huyền baseline verifies that fixed preset + current CPU path produces audio; it does not
verify arbitrary reference styles or emotion. Existing real A/B proves raw PCM preservation while reducing
added silence by four seconds. New speech experiments and limitations are in
[STORYTELLING_PROSODY_REPORT.md](STORYTELLING_PROSODY_REPORT.md).

## GPU differences and safety finding

The upstream GPU constructor calls `AutoTokenizer.from_pretrained(..., trust_remote_code=True)` and
`AutoModel.from_pretrained(..., trust_remote_code=True)` for the codec. This conflicts with the accepted
project contract. Safetensors backbone loading alone does not make the whole path reviewed/safe.
See [GPU constructor][gpu], [checkpoint loader][loader] and [GPU readiness](GPU_READINESS.md).
No GPU code was executed; no blanket claim that upstream is unsafe is made. A reviewed local codec/tokenizer
loader and a pinned Linux/CUDA environment are necessary before enabling that route under current contracts.

Primary model cards: [pinned Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/61b85e3d937fbbacb387714180e8182823512523/README.md),
[pinned Nano](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Nano/blob/aba295eb96a6fa6003ebe417cc1f2802a7adc1dc/README.md).
Model-card voice counts/cloning claims differ across revisions; installed preset assets and code are used
for this matrix. Upstream performance numbers are not measurements of this machine or long-form stories.

[turbo]: https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu/v3turbo.py
[nano]: https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu/v3nano.py
[onnx]: https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu/_v3_turbo_engine/onnx_runtime_lite.py
[phones]: https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu_utils/phonemize_text.py
[gpu]: https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu/_v3_turbo_engine/inference_v3_turbo.py
[loader]: https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/src/vieneu/_v3_turbo_engine/hub_load_v3_turbo.py
