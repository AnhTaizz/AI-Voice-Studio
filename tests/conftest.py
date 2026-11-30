import pytest

from voice_studio.config import Settings
from voice_studio.production import ProductionService


@pytest.fixture(autouse=True)
def no_implicit_owner_dotenv(monkeypatch):
    monkeypatch.setenv("AVS_DOTENV", "0")


@pytest.fixture
def settings(tmp_path):
    return Settings(tmp_path / "assets", storage_budget=512 * 1024**2, min_free=0)


@pytest.fixture
def service(settings):
    return ProductionService(settings)
