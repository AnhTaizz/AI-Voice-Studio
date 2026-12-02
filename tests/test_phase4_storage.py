import hashlib
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from voice_studio import resources

GIB = 1024**3


@pytest.fixture
def approved_storage(settings, monkeypatch):
    settings = replace(settings, storage_budget=25 * GIB)
    settings.prepare()
    history = {}
    for phase in (2, 3):
        path = settings.assets / f"state/phase{phase}-budget.json"
        path.write_text(json.dumps(dict(baseline_assets_bytes=0, additional_limit_bytes=GIB)))
        history[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    grant = dict(
        schema_version=1,
        phase="4",
        authorization_id="owner-phase4-integration-release-20261202",
        historical_ledgers=history,
        previous_ceiling_bytes=GIB,
        activation_assets_bytes=1000,
        additional_limit_bytes=4 * GIB,
        minimum_free_bytes=10 * GIB,
    )
    path = settings.assets / "state/phase4-budget.json"
    path.write_text(json.dumps(grant))
    monkeypatch.setattr(resources.shutil, "disk_usage", lambda _: SimpleNamespace(free=20 * GIB))
    return settings, path, grant


def test_phase4_adds_bounded_allowance_preserves_history_and_does_not_renew(approved_storage):
    settings, path, _ = approved_storage
    before = {p.name: p.read_bytes() for p in path.parent.glob("phase*-budget.json")}
    result = resources.preflight(settings, 2 * GIB)
    assert result["active_budget_phase"] == "4"
    assert result["phase4_ceiling_bytes"] == 5 * GIB
    assert result["phase4_remaining_bytes"] < 5 * GIB
    assert before == {p.name: p.read_bytes() for p in path.parent.glob("phase*-budget.json")}
    with pytest.raises(OSError, match="Phase 4"):
        resources.preflight(settings, 5 * GIB)


def test_phase4_keeps_absolute_cap_and_enforces_ten_gib_even_if_settings_is_lower(
    approved_storage, monkeypatch
):
    settings, _, _ = approved_storage
    with pytest.raises(OSError, match="budget"):
        resources.preflight(replace(settings, storage_budget=GIB), 2 * GIB)
    resources.preflight(settings, 0)
    monkeypatch.setattr(resources.shutil, "disk_usage", lambda _: SimpleNamespace(free=10 * GIB + 100))
    with pytest.raises(OSError, match="reserve"):
        resources.preflight(settings, 101)
    with pytest.raises(OSError, match="reserve"):
        resources.preflight(replace(settings, min_free=11 * GIB), 0)


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", 2),
        ("schema_version", True),
        ("authorization_id", "self-renewed"),
        ("historical_ledgers", {}),
        ("previous_ceiling_bytes", 2 * GIB),
        ("activation_assets_bytes", -1),
        ("additional_limit_bytes", 4 * GIB + 1),
        ("additional_limit_bytes", True),
        ("minimum_free_bytes", 10 * GIB - 1),
    ],
)
def test_phase4_rejects_invalid_or_expanded_grant(approved_storage, field, value):
    settings, path, grant = approved_storage
    grant[field] = value
    path.write_text(json.dumps(grant))
    with pytest.raises(ValueError, match="authorization"):
        resources.preflight(settings, 0)


def test_phase4_rejects_missing_or_changed_history_and_removal_restores_old_guard(approved_storage):
    settings, path, _ = approved_storage
    historical = path.with_name("phase3-budget.json")
    original = historical.read_bytes()
    historical.write_bytes(original + b"\n")
    with pytest.raises(ValueError, match="authorization"):
        resources.preflight(settings, 0)
    historical.unlink()
    with pytest.raises(ValueError, match="preserved"):
        resources.preflight(settings, 0)
    historical.write_bytes(original)
    path.unlink()
    with pytest.raises(OSError, match="Phase 2"):
        resources.preflight(settings, 2 * GIB)
    assert not path.exists()


@pytest.mark.parametrize("expected", [-1, True, float("nan")])
def test_storage_reservation_requires_known_integer_size(settings, expected):
    with pytest.raises(ValueError):
        resources.preflight(settings, expected)
