"""Experimental safe local loader: pinned CUDA model + pinned ONNX CPU codec.

No hub model code, pickle, high-level VieNeu constructor or automatic downloads.
CUDA generation uses the installed pinned SDK algorithm; codec placement is explicitly hybrid.
"""

import hashlib
import importlib.metadata
import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

from .remote_contract import verify_assets
from .remote_service import gpu_profile


def check_runtime():
    profile = gpu_profile()
    if sys.version_info[:2] != (3, 11):
        raise ValueError("Pinned GPU runtime requires Python 3.11")
    versions = {name: importlib.metadata.version(name) for name in profile["runtime_versions"]}
    # A CUDA build local suffix is recorded, but the reviewed upstream release must match.
    if any(versions[n].split("+")[0] != v for n, v in profile["runtime_versions"].items()):
        raise ValueError("GPU runtime versions differ from pinned profile")
    distribution = importlib.metadata.distribution("vieneu")
    for relative, expected in profile["sdk_source_sha256"].items():
        if hashlib.sha256(Path(distribution.locate_file(relative)).read_bytes()).hexdigest() != expected:
            raise ValueError("Pinned SDK source differs: " + relative)
    return profile, versions


class SafeTurboGPU:
    sample_rate = 48000

    def __init__(self, assets):
        self.profile, self.versions = check_runtime()
        root = Path(assets)
        verify_assets(root, self.profile)
        import numpy as np
        import onnxruntime as ort
        import torch
        from safetensors.torch import load_model
        from tokenizers import Tokenizer
        from vieneu._v3_turbo_engine.configuration_v3_turbo import VieNeuV3TurboConfig
        from vieneu._v3_turbo_engine.inference_v3_turbo import VieNeuTTSv3Turbo
        from vieneu._v3_turbo_engine.modeling_v3_turbo import VieNeuV3TurboForTTS

        if not torch.cuda.is_available():
            raise ValueError("CUDA unavailable; refusing CPU fallback")
        if torch.version.cuda != self.profile["cuda"]:
            raise ValueError("CUDA runtime differs from pinned 12.8 profile")
        torch.set_float32_matmul_precision("highest")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        free, _ = torch.cuda.mem_get_info()
        if free < self.profile["min_free_vram_mib"] * 1024**2:
            raise MemoryError("GPU VRAM guard refused inference")
        # Build local reviewed classes directly. Deliberately never call the upstream constructor.
        config = VieNeuV3TurboConfig(**json.loads((root / "gpu/config.json").read_text()))
        model = VieNeuV3TurboForTTS(config)
        missing, unexpected = load_model(model, str(root / "gpu/model.safetensors"), strict=False)
        if set(missing) - set(model._tied_weights_keys) or unexpected:
            raise ValueError("GPU checkpoint keys differ from reviewed model")
        model.tie_weights()
        model = model.float().to("cuda").eval()
        engine = object.__new__(VieNeuTTSv3Turbo)
        engine._lock = threading.RLock()
        engine.device, engine.dtype = torch.device("cuda"), torch.float32
        engine.config, engine.model, engine.babble_retries = config, model, 0
        engine.use_speaker_embedding = bool(config.use_speaker_embedding)
        tokenizer = Tokenizer.from_file(str(root / "graphs/tokenizer.json"))
        engine.tokenizer = SimpleNamespace(
            encode=lambda text, add_special_tokens=False: (
                tokenizer.encode(text, add_special_tokens=add_special_tokens).ids
            )
        )
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        codec = ort.InferenceSession(
            str(root / "codec/moss_audio_tokenizer_decode_full.onnx"),
            options,
            providers=["CPUExecutionProvider"],
        )

        def decode(codes):
            values = codes.cpu().numpy().astype(np.int32)[None]
            if not values.shape[1]:
                return np.zeros(0, np.float32)
            out = codec.run(
                None, dict(audio_codes=values, audio_code_lengths=np.array([values.shape[1]], np.int32))
            )
            return out[0][0].mean(0).astype(np.float32)

        engine._decode_codes = decode
        self.engine, self.tokenizer, self.torch = engine, tokenizer, torch
        self.presets = json.loads((root / "voices_v3_turbo.json").read_text(encoding="utf-8"))["presets"]

    def infer(self, item):
        import numpy as np
        from vieneu_utils.core_utils import gaps_to_silence, join_audio_chunks, max_expected_frames
        from vieneu_utils.phonemize_text import normalize_to_chunks_v3_with_gaps, phonemize_text_with_emotions

        from .quality_settings import TURBO_DEFAULTS, turbo_experiment

        parameters = item["request"]["parameters"]
        options = turbo_experiment(parameters["experiment"]) if parameters else TURBO_DEFAULTS
        if set(parameters) - {"experiment"}:
            raise ValueError("Unsupported GPU parameter")
        preset = self.presets[item["voice"]["name"]]
        chunks, gaps = normalize_to_chunks_v3_with_gaps(item["spoken"], max_chars=options["max_chars"])
        audio = []
        for chunk in chunks:
            phonemes = phonemize_text_with_emotions(chunk)
            budget = min(options["max_new_frames"], max_expected_frames(phonemes))
            if (
                len(self.tokenizer.encode(phonemes, add_special_tokens=False).ids)
                + 3
                + len(preset["codes"])
                + budget
                > self.engine.config.max_position_embeddings
            ):
                raise ValueError("GPU prompt/frame context budget exceeded")
            audio.append(
                self.engine.infer(
                    phonemes=phonemes,
                    speaker_emb=np.asarray(preset["speaker_emb"], np.float32),
                    ref_codes=np.asarray(preset["codes"], np.int64),
                    **{
                        k: options[k]
                        for k in ("temperature", "top_k", "top_p", "max_new_frames", "repetition_penalty")
                    },
                )
            )
        return join_audio_chunks(audio, self.sample_rate, silence_ps=gaps_to_silence(gaps))

    def close(self):
        self.engine = None
        self.torch.cuda.empty_cache()
