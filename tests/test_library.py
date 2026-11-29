from dataclasses import replace
from pathlib import Path

import pytest

from voice_studio.library import RATING_FIELDS, VoiceLibrary
from voice_studio.production import ProductionService


def test_all_presets_no_invented_scores_and_filters(service):
    library = VoiceLibrary(service)
    service.registry.record_discovery(
        "nano-my-duyen", {"gender": "female", "upstream_description": "author label"}
    )
    rows = library.rows()
    assert len(rows) == 11 and all(row["owner_rating"] is None for row in rows)
    assert [r["id"] for r in library.rows(gender="female")] == ["nano-my-duyen"]
    assert len(library.rows(engine="vieneu-nano", language="vi", status="NOT_INSTALLED")) == 11
    assert library.rows(engine="not-installed-engine") == []
    assert library.details("nano-my-duyen")["upstream_metadata"]["upstream_description"] == "author label"


def test_owner_reviews_append_favorites_persist_sort_and_no_commercial_approval(service, settings):
    library = VoiceLibrary(service)
    service.registry.set_favorite("nano-my-duyen", True)
    library.save_review("nano-my-duyen", dict.fromkeys(RATING_FIELDS, 4), "Owner entered", ["romcom"])
    library.save_review("nano-my-duyen", dict.fromkeys(RATING_FIELDS, 2), "Second review", ["story"])
    reopened = VoiceLibrary(ProductionService(settings))
    reviews = reopened.registry.reviews("nano-my-duyen")
    assert len(reviews) == 2 and reviews[0]["scores"]["naturalness"] == 2
    assert reviews[1]["scores"]["naturalness"] == 4
    assert all(not review["commercial_rights_approval"] for review in reviews)
    assert reopened.rows(favorites=True, sort="rating")[0]["owner_rating"] == 2
    assert reopened.rows(query="story")[0]["id"] == "nano-my-duyen"


@pytest.mark.parametrize("value", [None, 0, 6, 2.5, True])
def test_review_requires_explicit_five_valid_owner_scores(service, value):
    library = VoiceLibrary(service)
    with pytest.raises(ValueError):
        library.save_review("nano-my-duyen", dict.fromkeys(RATING_FIELDS, value))
    assert library.registry.reviews("nano-my-duyen") == []


def test_preview_reuses_existing_job_and_regenerates_corrupted_artifact(service, settings):
    # A second mock model lets this test exercise the same public library API without weights.
    model = replace(service.registry.model("mock-v1"), id="mock-library")
    service.registry.add_model(model)
    voice = replace(service.registry.voice("mock-tone"), id="mock-library-voice", model_id=model.id)
    service.registry.add_voice(voice)
    library = VoiceLibrary(service)
    first = library.preview(voice.id, "Xin chào")
    count = len(service.registry.jobs())
    second = VoiceLibrary(ProductionService(settings)).preview(voice.id, "Xin chào")
    assert second["preview_reused"] and second["job_id"] == first["job_id"]
    assert len(service.registry.jobs()) == count
    Path(first["audio"]).write_bytes(b"bad")
    for p in Path(first["audio"]).parent.glob("attempts/*/narration.pending.wav"):
        p.write_bytes(b"bad")
    result = library.preview(voice.id, "Xin chào")
    assert result["job_id"] != first["job_id"] and result["quality"]["duration_seconds"] == 0.5


def test_voice_ids_are_unique_across_model_references(service):
    old = service.registry.voice("nano-my-duyen")
    with pytest.raises(ValueError, match="Immutable"):
        service.registry.add_voice(replace(old, name="different identity"))
