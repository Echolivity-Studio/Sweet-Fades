"""Deterministic pairwise musical relationship scoring.

This module compares precomputed fingerprints. It does not extract audio features
and does not predict transition quality.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

MODEL_VERSION = "relationship-v1"
DIMENSION_WEIGHTS: dict[str, float] = {
    "genre_style": 0.20,
    "timbre": 0.20,
    "energy": 0.15,
    "rhythm": 0.15,
    "mood": 0.10,
    "tempo": 0.10,
    "harmony": 0.05,
    "structure": 0.05,
}
MINIMUM_COVERAGE = 0.50
USABLE_COVERAGE = 0.75


def _validate_unit(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number between 0 and 1.")
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{label} must be a finite number between 0 and 1.")
    return result


def _vector_similarity(left: Any, right: Any, dimension: str) -> float:
    if dimension == "tempo":
        if (isinstance(left, bool) or isinstance(right, bool)
                or not isinstance(left, (int, float))
                or not isinstance(right, (int, float))
                or not math.isfinite(float(left)) or not math.isfinite(float(right))
                or left <= 0 or right <= 0):
            raise ValueError("Tempo features must be positive BPM numbers.")
        octave_distance = abs(math.log2(float(left) / float(right)))
        octave_distance = min(octave_distance % 1.0, 1.0 - (octave_distance % 1.0))
        return math.exp(-4.0 * octave_distance)

    if isinstance(left, list) and isinstance(right, list):
        left_strings = all(isinstance(item, str) for item in left)
        right_strings = all(isinstance(item, str) for item in right)
        if left_strings and right_strings:
            if not left or not right:
                raise ValueError(f"{dimension} categorical features cannot be empty.")
            a_set, b_set = set(left), set(right)
            union = a_set | b_set
            return 1.0 if not union else len(a_set & b_set) / len(union)

    def numeric_vector(value: Any) -> list[float] | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return [_validate_unit(value, f"{dimension}.features")]
        if isinstance(value, list) and all(
            isinstance(item, (int, float)) and not isinstance(item, bool) for item in value
        ):
            return [_validate_unit(item, f"{dimension}.features") for item in value]
        return None

    a, b = numeric_vector(left), numeric_vector(right)
    if a is not None and b is not None:
        if len(a) != len(b) or not a:
            raise ValueError(f"{dimension} numeric feature vectors must have equal non-zero length.")
        return max(0.0, 1.0 - math.fsum(abs(x - y) for x, y in zip(a, b)) / len(a))
    raise ValueError(f"Unsupported or mismatched feature representation for {dimension}.")


def _dimension_result(left: Mapping[str, Any], right: Mapping[str, Any],
                      dimension: str) -> dict[str, Any] | None:
    if dimension not in left or dimension not in right:
        return None
    a, b = left[dimension], right[dimension]
    if not isinstance(a, Mapping) or not isinstance(b, Mapping):
        raise ValueError(f"{dimension} fingerprint entries must be objects.")
    confidence_a = _validate_unit(a.get("confidence"), f"{dimension}.confidence")
    confidence_b = _validate_unit(b.get("confidence"), f"{dimension}.confidence")
    if not isinstance(a.get("available", True), bool) or not isinstance(b.get("available", True), bool):
        raise ValueError(f"{dimension}.available must be a boolean.")
    if not a.get("available", True) or not b.get("available", True):
        return None
    confidence = min(confidence_a, confidence_b)
    if confidence <= 0:
        return None
    if "features" not in a or "features" not in b:
        return None
    similarity = _vector_similarity(a["features"], b["features"], dimension)
    method_a, method_b = a.get("method", "unspecified"), b.get("method", "unspecified")
    if not isinstance(method_a, str) or not method_a or not isinstance(method_b, str) or not method_b:
        raise ValueError(f"{dimension}.method must be a non-empty string.")
    if method_a != method_b:
        confidence *= 0.8
    return {
        "similarity": similarity,
        "confidence": confidence,
        "method": str(method_a) if method_a == method_b else "|".join(sorted((str(method_a), str(method_b)))),
        "available": True,
    }


def classify_relationship(score: float) -> str:
    if score >= 90:
        return "extremely_related"
    if score >= 80:
        return "highly_related"
    if score >= 65:
        return "related"
    if score >= 45:
        return "loosely_related"
    return "dissimilar"


def compare_fingerprints(track_a: Mapping[str, Any],
                          track_b: Mapping[str, Any]) -> dict[str, Any]:
    """Return a symmetric relationship result for two versioned fingerprints."""
    id_a, id_b = track_a.get("track_id"), track_b.get("track_id")
    if not isinstance(id_a, str) or not id_a or not isinstance(id_b, str) or not id_b:
        raise ValueError("Both fingerprints require non-empty track_id values.")
    if id_a == id_b:
        raise ValueError("Cannot compare a track with itself.")
    dimensions_a = track_a.get("dimensions", {})
    dimensions_b = track_b.get("dimensions", {})
    if not isinstance(dimensions_a, Mapping) or not isinstance(dimensions_b, Mapping):
        raise ValueError("Fingerprint dimensions must be objects.")

    results: dict[str, Any] = {}
    weighted_scores: list[float] = []
    weighted_confidences: list[float] = []
    for name, weight in DIMENSION_WEIGHTS.items():
        result = _dimension_result(dimensions_a, dimensions_b, name)
        if result is None:
            continue
        results[name] = result
        weighted_scores.append(weight * result["confidence"] * result["similarity"])
        weighted_confidences.append(weight * result["confidence"])

    coverage = math.fsum(weighted_confidences) / math.fsum(DIMENSION_WEIGHTS.values())
    base = {
        "schema_version": 1,
        "model_version": MODEL_VERSION,
        "track_a": min(id_a, id_b),
        "track_b": max(id_a, id_b),
        "coverage": round(coverage, 6),
        "dimensions": results,
    }
    if coverage < MINIMUM_COVERAGE:
        return {**base, "status": "insufficient_data"}
    score = 100.0 * math.fsum(weighted_scores) / math.fsum(weighted_confidences)
    status = "usable" if coverage >= USABLE_COVERAGE else "low_confidence"
    return {
        **base,
        "status": status,
        "relationship_score": round(score, 3),
        "classification": classify_relationship(score),
    }


def top_related(track: Mapping[str, Any], candidates: Iterable[Mapping[str, Any]],
                *, limit: int = 10) -> list[dict[str, Any]]:
    """Score candidate tracks on demand and return the highest relationships."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer.")
    ranked: list[tuple[float, str, dict[str, Any]]] = []
    for candidate in candidates:
        if candidate.get("track_id") == track.get("track_id"):
            continue
        result = compare_fingerprints(track, candidate)
        if result["status"] != "insufficient_data":
            ranked.append((result["relationship_score"], str(candidate["track_id"]), result))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in ranked[:limit]]
