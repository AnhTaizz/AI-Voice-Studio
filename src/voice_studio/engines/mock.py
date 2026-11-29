import math
import sys
import wave
from array import array


class MockEngine:
    id = "mock"

    def synthesize(self, request, model, voice, target):
        samples = array("h", (int(4000 * math.sin(2 * math.pi * 440 * i / 24000)) for i in range(12000)))
        if sys.byteorder != "little":
            samples.byteswap()
        with wave.open(str(target), "wb") as stream:
            stream.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            stream.writeframes(samples.tobytes())
        return {
            "engine": "mock",
            "synthetic_test_tone": True,
            "inference_seconds": 0.0,
            "load_seconds": 0.0,
            "peak_worker_rss_bytes": None,
        }
