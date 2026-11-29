import os
from dataclasses import dataclass
from pathlib import Path

GIB = 1024**3


@dataclass(frozen=True)
class Settings:
    assets: Path
    engine_python: Path | None = None
    storage_budget: int = 25 * GIB
    min_free: int = 10 * GIB
    threads: int = 2
    piper_python: Path | None = None

    @classmethod
    def from_env(cls):
        from .dotenv import load_project_env

        load_project_env()
        raw = os.environ.get("AVS_ASSETS_DIR")
        if not raw:
            raise ValueError("Set AVS_ASSETS_DIR to an external assets directory (see .env.example)")
        engine = os.environ.get("AVS_ENGINE_PYTHON")
        settings = cls(
            Path(raw).expanduser().resolve(),
            Path(engine).absolute() if engine else None,
            int(float(os.getenv("AVS_STORAGE_BUDGET_GIB", "25")) * GIB),
            int(float(os.getenv("AVS_MIN_FREE_GIB", "10")) * GIB),
            int(os.getenv("AVS_THREADS", "2")),
            Path(os.environ["AVS_PIPER_PYTHON"]).absolute() if os.environ.get("AVS_PIPER_PYTHON") else None,
        )
        if settings.storage_budget <= 0 or settings.min_free < 0 or not 1 <= settings.threads <= 8:
            raise ValueError("Invalid storage limits or thread count (1..8)")
        repo = Path(__file__).resolve().parents[2]
        if settings.assets == repo or repo in settings.assets.parents:
            raise ValueError("Assets must be outside the source repository")
        return settings

    def prepare(self):
        for name in ("models", "cache", "outputs", "state", "locks", "evidence"):
            (self.assets / name).mkdir(parents=True, exist_ok=True)
