import hashlib
import io

import pytest

from voice_studio.artifacts import write_json
from voice_studio.model_manager import bundle_dir, install_bundle, model_status, verify_bundle
from voice_studio.resources import exclusive_lock, process_identity


@pytest.fixture
def tiny_lock():
    data = b"onnx-fixture-not-an-executable" * 7000
    lock = {
        "id": "fixture",
        "source": "fixture/repository",
        "revision": "a" * 40,
        "runtime_version": "1",
        "files": [{"name": "model.onnx", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}],
    }
    return lock, data


class Response(io.BytesIO):
    def __init__(self, data, status=200, headers=None):
        super().__init__(data)
        self.status = status
        self.headers = headers or {}


def test_status_missing_corrupt_revision_and_no_redownload(settings, tiny_lock):
    lock, data = tiny_lock
    assert model_status(settings, lock)["status"] == "NOT_INSTALLED"
    directory = install_bundle(settings, lock=lock, opener=lambda *a, **k: Response(data))
    stamp = (directory / "model.onnx").stat().st_mtime_ns
    install_bundle(settings, lock=lock, opener=lambda *a, **k: pytest.fail("Redownloaded valid model"))
    assert (directory / "model.onnx").stat().st_mtime_ns == stamp
    assert model_status(settings, lock)["status"] == "READY"
    receipt = directory / "installation.json"
    write_json(receipt, {**lock, "revision": "b" * 40})
    assert model_status(settings, lock)["status"] == "CORRUPTED"
    install_bundle(settings, lock=lock, opener=lambda *a, **k: pytest.fail("Only receipt needed repair"))
    (directory / "model.onnx").write_bytes(b"broken")
    assert model_status(settings, lock)["status"] == "CORRUPTED"
    with pytest.raises(ValueError, match="install-model"):
        verify_bundle(settings, lock)
    (directory / "model.onnx").unlink()
    assert model_status(settings, lock)["status"] != "READY"


@pytest.mark.parametrize("range_supported", [True, False])
def test_interrupted_download_retains_partial_and_resumes_or_restarts(settings, tiny_lock, range_supported):
    lock, data = tiny_lock
    calls = []

    class Interrupted(Response):
        def read(self, size=-1):
            if self.tell() >= 65536:
                raise OSError("connection interrupted")
            return super().read(min(size, 65536))

    with pytest.raises(OSError, match="interrupted"):
        install_bundle(
            settings, lock=lock, opener=lambda *a, **k: Interrupted(data, headers={"ETag": '"pin"'})
        )
    directory = bundle_dir(settings, lock)
    partial = directory / "model.onnx.part"
    assert partial.stat().st_size == 65536
    assert not (directory / "model.onnx").exists()
    assert model_status(settings, lock)["status"] == "FAILED"

    def resume(request, **kwargs):
        calls.append(request)
        assert request.get_header("Range") == "bytes=65536-"
        assert request.get_header("If-range") == '"pin"'
        if range_supported:
            return Response(data[65536:], 206, {"Content-Range": f"bytes 65536-{len(data) - 1}/{len(data)}"})
        return Response(data)

    install_bundle(settings, lock=lock, opener=resume)
    assert len(calls) == 1
    assert (directory / "model.onnx").read_bytes() == data
    assert model_status(settings, lock)["status"] == "READY"
    assert not partial.exists()


def test_incorrect_range_never_appends(settings, tiny_lock):
    lock, data = tiny_lock
    directory = bundle_dir(settings, lock)
    directory.mkdir(parents=True)
    (directory / "model.onnx.part").write_bytes(data[:10])
    url = f"https://huggingface.co/{lock['source']}/resolve/{lock['revision']}/model.onnx"
    write_json(directory / "model.onnx.part.json", {**lock["files"][0], "url": url})
    with pytest.raises(ValueError, match="Content-Range"):
        install_bundle(
            settings,
            lock=lock,
            opener=lambda *a, **k: Response(
                data, 206, {"Content-Range": f"bytes 0-{len(data) - 1}/{len(data)}"}
            ),
        )
    assert (directory / "model.onnx.part").read_bytes() == data[:10]


def test_partial_is_never_ready_and_complete_partial_is_verified_before_publication(settings, tiny_lock):
    lock, data = tiny_lock
    directory = bundle_dir(settings, lock)
    directory.mkdir(parents=True)
    partial = directory / "model.onnx.part"
    partial.write_bytes(data)
    url = f"https://huggingface.co/{lock['source']}/resolve/{lock['revision']}/model.onnx"
    write_json(directory / "model.onnx.part.json", {**lock["files"][0], "url": url})
    assert model_status(settings, lock)["status"] != "READY"
    install_bundle(
        settings, lock=lock, opener=lambda *a, **k: pytest.fail("Completed partial was already valid")
    )
    assert model_status(settings, lock)["status"] == "READY"


def test_active_and_abandoned_download_states(settings, tiny_lock):
    lock, _ = tiny_lock
    settings.prepare()
    path = settings.assets / "state" / f"model-{lock['id']}-{lock['revision']}.json"
    write_json(path, {"status": "DOWNLOADING", "owner": process_identity()})
    with exclusive_lock(settings.assets / "locks/model-install.lock"):
        assert model_status(settings, lock)["status"] == "DOWNLOADING"
    assert model_status(settings, lock)["status"] == "FAILED"
    write_json(path, {"status": "DOWNLOADING", "owner": {"pid": 99999999, "created": 0}})
    assert model_status(settings, lock)["status"] == "FAILED"


def test_checksum_mismatch_never_publishes(settings, tiny_lock):
    lock, data = tiny_lock
    with pytest.raises(ValueError, match="checksum"):
        install_bundle(settings, lock=lock, opener=lambda *a, **k: Response(b"x" * len(data)))
    assert model_status(settings, lock)["status"] == "FAILED"
    assert not (bundle_dir(settings, lock) / "model.onnx").exists()
