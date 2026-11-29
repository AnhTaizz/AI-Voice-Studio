import time

import psutil

from .resources import exclusive_lock, preflight


class ResourceLimitError(MemoryError):
    def __init__(self, available, required):
        self.snapshot = {
            "available_ram_bytes": available,
            "required_ram_bytes": required,
            "reason": "available_ram_below_engine_manifest_minimum",
        }
        super().__init__(
            f"Insufficient available RAM: {available / 1024**2:.0f} MiB available, {required / 1024**2:.0f} MiB required; guard unchanged"
        )


class LocalComputeProvider:
    id = "local"

    def __init__(self, settings):
        self.settings = settings

    def execute(self, engine, request, model, voice, target):
        if request.provider != self.id or "cpu" not in model.capabilities.devices:
            raise ValueError("Unsupported provider/device; there is no automatic fallback")
        with exclusive_lock(self.settings.assets / "locks" / "local.lock"):
            preflight(self.settings, 64 * 1024**2)
            available = psutil.virtual_memory().available
            if available < model.capabilities.min_ram_mib * 1024**2:
                raise ResourceLimitError(available, model.capabilities.min_ram_mib * 1024**2)
            started = time.perf_counter()
            metrics = engine.synthesize(request, model, voice, target)
            return {
                **metrics,
                "provider": self.id,
                "generation_wall_seconds": time.perf_counter() - started,
                "available_ram_before_bytes": available,
                "estimated_cost": 0,
                "actual_cost": 0,
                "cost_currency": None,
                "cost_scope": "provider_fee_only; electricity excluded",
                "gpu_used": False,
            }
