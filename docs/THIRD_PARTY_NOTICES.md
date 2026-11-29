# Third-party notices and artifact rights

Installed model: VieNeu-TTS v3 Nano by Phạm Nguyễn Ngọc Bảo,
[source](https://github.com/pnnbao97/VieNeu-TTS),
[pinned model card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Nano/blob/aba295eb96a6fa6003ebe417cc1f2802a7adc1dc/README.md).
Upstream declares Apache-2.0 for source, graphs, configuration/constants and bundled preset assets, and
states that preset speakers/rightsholders consented to AI training and synthesis. These are attributed
upstream assertions, not an independent audit of the non-public training corpus.

The pinned model card is retained with the installed bundle. SDK license text is in its installed
distribution and the non-executed review extraction under `evidence/upstream`. Keep license and attribution
notices if redistributing. [Apache-2.0 text](https://www.apache.org/licenses/LICENSE-2.0).
The bundle and SDK preset fingerprints are in `src/voice_studio/data/model.lock.json`.

Dependencies retain their own licenses: Gradio, ONNX Runtime, sea-g2p, NumPy, soundfile/libsndfile and
all transitive packages. Portable MinGit and uv also retain their distributed notices under external tools.
Inspect installed package metadata/license files and frozen requirements before redistributing an environment;
the model's Apache-2.0 label does not relicense those components.

Only personal local testing was performed. Application source has no distribution license selected yet;
the owner must choose one before public redistribution. Future datasets and uploaded reference voices need
their own provenance and rights review. No source-code license automatically grants rights to a person's voice.

Phase 2 adds [VieNeu Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/61b85e3d937fbbacb387714180e8182823512523/README.md),
declared Apache-2.0, and a decoder-only subset of
[MOSS Audio Tokenizer Nano ONNX](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/blob/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae/README.md),
declared Apache-2.0. Both pinned cards are retained with the reviewed bundle. Preset gender/descriptions
come from the hash-pinned SDK asset, not an independent listening or consent audit.

[Piper runtime 1.8.0](https://pypi.org/project/piper-tts/1.8.0/) is GPL-3.0 (including its bundled
phonemizer obligations); do not apply the model's MIT label to the runtime. Review GPL redistribution
obligations before distributing the application/environment. The
[public Piper VAIS1000 model card](https://huggingface.co/rhasspy/piper-voices/blob/613b6e5ad36ddca4e70e171957291483dc244d9f/vi/vi_VN/vais1000/medium/MODEL_CARD)
identifies its dataset as CC-BY-4.0 and its HiFiTTS base speaker separately. The repository declares MIT
for weights. Keep attribution and provenance; these declarations do not establish individual synthetic
voice identity rights for commercial videos. This voice remains NOT_CLEARED for commercial use pending
Owner rights review. Local experimental permission and commercial identity clearance are separate fields.

No gated quangdung checkpoint conditions were accepted and no such checkpoint was downloaded.
KhanhTTS OmniVoice was surveyed by metadata/card only; no weights/runtime installed.
