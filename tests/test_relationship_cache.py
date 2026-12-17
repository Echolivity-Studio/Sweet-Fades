import pytest

from sweetfades.relationship import compare_fingerprints
from sweetfades.relationship_cache import RelationshipCache


def make_track(track_id, version="fp-v1"):
    return {
        "track_id": track_id,
        "fingerprint_version": version,
        "dimensions": {
            "genre_style": {
                "features": ["dub techno"],
                "confidence": 1.0,
                "method": "tags-v1",
                "available": True,
            },
            "timbre": {
                "features": [0.2, 0.8],
                "confidence": 1.0,
                "method": "timbre-v1",
                "available": True,
            },
            "energy": {
                "features": [0.3, 0.7],
                "confidence": 1.0,
                "method": "energy-v1",
                "available": True,
            },
        },
    }


def test_cache_round_trip_and_order_independent_lookup(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    a, b = make_track("a"), make_track("b")
    result = compare_fingerprints(a, b)
    cache.put(a, b, result)
    assert cache.get(a, b) == result
    assert cache.get(b, a) == result


def test_cache_misses_when_fingerprint_version_changes(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    a, b = make_track("a"), make_track("b")
    result = compare_fingerprints(a, b)
    cache.put(a, b, result)
    changed = make_track("a", version="fp-v2")
    assert cache.get(changed, b) is None


def test_cache_separates_model_versions(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    a, b = make_track("a"), make_track("b")
    result = compare_fingerprints(a, b)
    cache.put(a, b, result)
    assert cache.get(a, b, model_version="relationship-v2") is None


def test_invalidate_track_removes_only_related_pairs(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    a, b, c = make_track("a"), make_track("b"), make_track("c")
    cache.put(a, b, compare_fingerprints(a, b))
    cache.put(a, c, compare_fingerprints(a, c))
    cache.put(b, c, compare_fingerprints(b, c))
    assert cache.invalidate_track("a") == 2
    assert cache.get(b, c) is not None


def test_clear_model_removes_only_requested_model(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    a, b = make_track("a"), make_track("b")
    result = compare_fingerprints(a, b)
    cache.put(a, b, result)
    assert cache.clear_model("relationship-v1") == 1
    assert cache.get(a, b) is None


def test_cached_top_related_returns_ranked_results_and_reuses_rows(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    base = make_track("base")
    close = make_track("close")
    distant = make_track("distant")
    distant["dimensions"]["genre_style"]["features"] = ["metal"]
    first = cache.top_related(base, [distant, close], limit=2)
    second = cache.top_related(base, [close, distant], limit=2)
    assert [item["track_b"] for item in first] == ["close", "distant"]
    assert first == second
    with cache._connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM relationship_cache"
        ).fetchone()[0]
    assert count == 2


def test_cached_top_related_rejects_invalid_limit(tmp_path):
    cache = RelationshipCache(tmp_path / "relationships.sqlite")
    with pytest.raises(ValueError, match="positive integer"):
        cache.top_related(make_track("a"), [make_track("b")], limit=0)
