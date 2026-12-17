import pytest

from sweetfades.relationship import (
    DIMENSION_WEIGHTS,
    classify_relationship,
    compare_fingerprints,
    top_related,
)


def fingerprint(track_id, *, genre=None, timbre=None, energy=None, rhythm=None, tempo=None,
                confidence=1.0):
    dimensions = {}
    for name, features in {
        "genre_style": genre,
        "timbre": timbre,
        "energy": energy,
        "rhythm": rhythm,
        "tempo": tempo,
    }.items():
        if features is not None:
            dimensions[name] = {
                "features": features,
                "confidence": confidence,
                "method": f"{name}-test-v1",
                "available": True,
            }
    return {"track_id": track_id, "fingerprint_version": "test-v1",
            "dimensions": dimensions}


def test_weights_total_one():
    assert sum(DIMENSION_WEIGHTS.values()) == pytest.approx(1.0)


def test_identical_fingerprints_score_one_hundred_and_are_symmetric():
    a = fingerprint("a", genre=["dub techno", "ambient"], timbre=[0.2, 0.8],
                    energy=[0.3, 0.7], rhythm=[0.2, 0.8], tempo=120)
    b = fingerprint("b", genre=["dub techno", "ambient"], timbre=[0.2, 0.8],
                    energy=[0.3, 0.7], rhythm=[0.2, 0.8], tempo=120)
    ab = compare_fingerprints(a, b)
    ba = compare_fingerprints(b, a)
    assert ab["relationship_score"] == 100
    assert ab == ba
    assert ab["status"] == "usable"


def test_numeric_feature_similarity_is_bounded_and_weighted():
    a = fingerprint("a", genre=["ambient"], timbre=[0.0, 1.0], energy=[0.0, 1.0])
    b = fingerprint("b", genre=["ambient"], timbre=[1.0, 0.0], energy=[0.0, 1.0])
    result = compare_fingerprints(a, b)
    assert result["dimensions"]["timbre"]["similarity"] == 0
    assert result["dimensions"]["energy"]["similarity"] == 1
    assert 0 <= result["relationship_score"] <= 100


def test_categorical_similarity_uses_jaccard():
    a = fingerprint("a", genre=["ambient", "dub techno"])
    b = fingerprint("b", genre=["ambient", "techno"])
    result = compare_fingerprints(a, b)
    assert result["dimensions"]["genre_style"]["similarity"] == pytest.approx(1 / 3)


def test_missing_dimensions_are_not_zero_similarity():
    a = fingerprint("a", genre=["ambient"])
    b = fingerprint("b", genre=["ambient"], timbre=[0.1, 0.9])
    result = compare_fingerprints(a, b)
    assert "timbre" not in result["dimensions"]
    assert result["status"] == "insufficient_data"
    assert "relationship_score" not in result
    assert result["dimensions"]["genre_style"]["similarity"] == 1
    assert result["coverage"] == pytest.approx(0.2)


def test_insufficient_coverage_returns_no_numeric_score():
    a = fingerprint("a", genre=["ambient"])
    b = fingerprint("b", genre=["ambient"])
    result = compare_fingerprints(a, b)
    assert result["status"] == "insufficient_data"
    assert "relationship_score" not in result
    assert result["coverage"] == pytest.approx(0.2)


def test_low_confidence_status():
    a = fingerprint("a", genre=["ambient"], timbre=[0.2, 0.8],
                    energy=[0.2, 0.8], rhythm=[0.1, 0.9], tempo=120, confidence=0.7)
    b = fingerprint("b", genre=["ambient"], timbre=[0.2, 0.8],
                    energy=[0.2, 0.8], rhythm=[0.1, 0.9], tempo=120, confidence=0.7)
    result = compare_fingerprints(a, b)
    assert result["status"] == "low_confidence"


def test_tempo_accounts_for_half_and_double_time():
    a = fingerprint("a", tempo=120)
    b = fingerprint("b", tempo=60)
    assert compare_fingerprints(a, b)["dimensions"]["tempo"]["similarity"] == 1


def test_invalid_feature_values_are_rejected():
    a = fingerprint("a", timbre=[-0.1, 1.2])
    b = fingerprint("b", timbre=[0.0, 1.0])
    with pytest.raises(ValueError, match="between 0 and 1"):
        compare_fingerprints(a, b)


def test_same_track_cannot_be_compared_to_itself():
    a = fingerprint("same", genre=["ambient"])
    with pytest.raises(ValueError, match="itself"):
        compare_fingerprints(a, a)


def test_top_related_ranks_candidates_and_skips_insufficient_data():
    base = fingerprint("base", genre=["ambient"], timbre=[0.2, 0.8],
                       energy=[0.2, 0.8], tempo=120)
    close = fingerprint("close", genre=["ambient"], timbre=[0.2, 0.8],
                        energy=[0.2, 0.8], tempo=120)
    distant = fingerprint("distant", genre=["metal"], timbre=[0.9, 0.1],
                          energy=[0.9, 0.1], tempo=180)
    unknown = fingerprint("unknown")
    result = top_related(base, [distant, unknown, close], limit=2)
    assert [item["track_b"] for item in result] == ["close", "distant"]


def test_classification_boundaries():
    assert classify_relationship(90) == "extremely_related"
    assert classify_relationship(80) == "highly_related"
    assert classify_relationship(65) == "related"
    assert classify_relationship(45) == "loosely_related"
    assert classify_relationship(44.99) == "dissimilar"



def test_different_method_versions_are_compared_symmetrically():
    a = fingerprint("a", genre=["ambient"])
    b = fingerprint("b", genre=["ambient"])
    a["dimensions"]["genre_style"]["method"] = "tags-v1"
    b["dimensions"]["genre_style"]["method"] = "embedding-v2"
    assert compare_fingerprints(a, b) == compare_fingerprints(b, a)
    assert compare_fingerprints(a, b)["dimensions"]["genre_style"]["confidence"] == pytest.approx(0.8)


def test_mismatched_feature_types_are_rejected():
    a = fingerprint("a", genre=["ambient"])
    b = fingerprint("b", genre=[0.1, 0.9])
    with pytest.raises(ValueError, match="Unsupported or mismatched"):
        compare_fingerprints(a, b)


def test_top_related_uses_candidate_id_for_ties_when_base_sorts_last():
    base = fingerprint("z-base", genre=["ambient"], timbre=[0.2, 0.8],
                       energy=[0.2, 0.8], tempo=120)
    candidate_b = fingerprint("b", genre=["ambient"], timbre=[0.2, 0.8],
                              energy=[0.2, 0.8], tempo=120)
    candidate_a = fingerprint("a", genre=["ambient"], timbre=[0.2, 0.8],
                              energy=[0.2, 0.8], tempo=120)
    result = top_related(base, [candidate_b, candidate_a])
    assert [item["track_a"] for item in result] == ["a", "b"]
