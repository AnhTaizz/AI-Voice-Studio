import sqlite3
from dataclasses import replace

import pytest

from voice_studio.config import Settings
from voice_studio.contracts import SynthesisRequest
from voice_studio.model_manager import verify_bundle
from voice_studio.registry import Registry
from voice_studio.resources import exclusive_lock, preflight


def test_registry_rejects_silent_revision_replacement(service):
    model = service.registry.model("mock-v1")
    with pytest.raises(ValueError, match="Immutable"):
        service.registry.add_model(replace(model, revision="2"))
    with pytest.raises(ValueError, match="revision"):
        service.registry.add_voice(
            replace(service.registry.voice("mock-tone"), id="other", model_revision="2")
        )


def test_favorite_search_and_restart(service, settings):
    service.registry.set_favorite("nano-minh-quan", True)
    from voice_studio.production import ProductionService

    reopened = ProductionService(settings)
    assert [v.id for v in reopened.registry.voices("Minh Quân", True)] == ["nano-minh-quan"]
    assert len(reopened.registry.voices()) == 12


def test_future_schema_is_not_overwritten(tmp_path):
    path = tmp_path / "future.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version=99")
    with pytest.raises(ValueError, match="schema"):
        Registry(path)


def test_storage_budget_and_disk_reserve(settings):
    with pytest.raises(OSError, match="budget"):
        preflight(replace(settings, storage_budget=1), 2)
    with pytest.raises(OSError, match="reserve"):
        preflight(replace(settings, min_free=10**18), 0)
    with pytest.raises(ValueError):
        preflight(settings, -1)


def test_process_lock_rejects_overlapping_work_and_releases(settings):
    path = settings.assets / "locks/local.lock"
    with exclusive_lock(path):
        with pytest.raises(RuntimeError, match="active"):
            with exclusive_lock(path):
                pytest.fail("overlapping local work was permitted")
    with exclusive_lock(path):
        pass


def test_missing_model_is_never_downloaded_during_inference(settings):
    with pytest.raises(ValueError, match="install-model"):
        verify_bundle(settings)
    assert not (settings.assets / "models").exists()


@pytest.mark.parametrize(
    "parameters", [{"speed": 0}, {"speed": float("nan")}, {"speed": True}, {"seed": True}, {"seed": 2**32}]
)
def test_engine_specific_parameter_bounds(service, parameters):
    voice = service.registry.voice("nano-minh-quan")
    with pytest.raises(ValueError):
        SynthesisRequest("Xin chào", voice.id, parameters=parameters).validate(
            service.registry.model(voice.model_id), voice
        )


def test_assets_cannot_live_in_repository(monkeypatch):
    from voice_studio import config

    monkeypatch.setenv("AVS_ASSETS_DIR", str(config.Path(config.__file__).resolve().parents[2] / "models"))
    with pytest.raises(ValueError, match="outside"):
        Settings.from_env()


def test_gradio_build_has_real_voices_and_generation_endpoint(service):
    from voice_studio.ui import build_app

    app = build_app(service)
    config = app.get_config_file()
    assert any(item.get("api_name") == "generate" for item in config["dependencies"])
    assert any(item["type"] == "audio" for item in config["components"])
