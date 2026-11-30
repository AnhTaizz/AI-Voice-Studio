from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Capabilities:
    languages: tuple[str, ...]
    devices: tuple[str, ...]
    min_vram_mib: int
    min_ram_mib: int
    voice_cloning: bool
    fine_tuning: bool
    multi_speaker: bool
    speed_control: bool
    emotion_control: bool
    max_input_chars: int
    audio_formats: tuple[str, ...]
    code_license: str
    weights_license: str
    voice_rights: str
    training_data_rights: str


@dataclass(frozen=True)
class Model:
    id: str
    engine: str
    revision: str
    source: str
    capabilities: Capabilities
    runtime_version: str


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    speaker_identity: str
    style: str
    model_id: str
    model_revision: str
    reference: str
    version: str
    language: str = "vi"
    favorite: bool = False


@dataclass(frozen=True)
class SynthesisRequest:
    text: str
    voice_id: str
    language: str = "vi"
    provider: str = "local"
    parameters: dict = field(default_factory=dict)
    audio_format: str = "wav"
    execution: dict | None = None

    def validate(self, model: Model, voice: Voice):
        from .dotenv import reject_credentials

        reject_credentials(self.text)
        if self.execution is not None:
            from .remote_contract import validate_execution

            validate_execution(self.execution)
            if self.provider not in ("kaggle", "modal", "colab", "local-gpu"):
                raise ValueError("Explicit remote/GPU execution needs a compatible provider")
        cap = model.capabilities
        if not self.text.strip() or len(self.text) > cap.max_input_chars:
            raise ValueError(f"Text must contain 1..{cap.max_input_chars} characters")
        if self.language not in cap.languages or self.language != voice.language:
            raise ValueError("Unsupported language for this model/voice")
        if self.audio_format not in cap.audio_formats:
            raise ValueError("Unsupported audio format")
        if voice.model_id != model.id or voice.model_revision != model.revision:
            raise ValueError("Voice/model revision mismatch; migration must be explicit")
        allowed = {"seed"} if model.engine in ("mock", "vieneu-nano") else set()
        if cap.speed_control:
            allowed.add("speed")
        if model.engine == "vieneu-turbo":
            allowed.add("experiment")
        if set(self.parameters) - allowed:
            raise ValueError(f"Unsupported parameters: {sorted(set(self.parameters) - allowed)}")
        if "experiment" in self.parameters:
            from .quality_settings import turbo_experiment

            turbo_experiment(self.parameters["experiment"])
        if "speed" in self.parameters and (
            type(self.parameters["speed"]) not in (int, float) or not 0.75 <= self.parameters["speed"] <= 1.25
        ):
            raise ValueError("speed must be a number in 0.75..1.25")
        seed = self.parameters.get("seed", 0)
        if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
            raise ValueError("seed must be a uint32")

    def resolved_parameters(self, engine=None):
        if engine == "vieneu-turbo" and "experiment" in self.parameters:
            from .quality_settings import turbo_experiment

            return {"experiment": turbo_experiment(self.parameters["experiment"])}
        return (
            {"seed": 0, **self.parameters}
            if engine in (None, "mock", "vieneu-nano")
            else dict(self.parameters)
        )


class TTSEngine(Protocol):
    id: str

    def synthesize(self, request: SynthesisRequest, model: Model, voice: Voice, target: Path) -> dict: ...


class ComputeProvider(Protocol):
    id: str

    def execute(
        self, engine: TTSEngine, request: SynthesisRequest, model: Model, voice: Voice, target: Path
    ) -> dict: ...


def serialize(value):
    return asdict(value)
