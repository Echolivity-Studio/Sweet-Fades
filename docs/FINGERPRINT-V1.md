# Fingerprint v1 — Input Contract

The R0.3 relationship scorer consumes precomputed track fingerprints. It does not decode audio or pretend that missing features have been inferred.

## Shape

Each fingerprint contains a stable `track_id`, a `fingerprint_version`, and zero or more dimension records.

A dimension record contains:
- `features`: a numeric scalar, numeric vector, or categorical string array.
- `confidence`: extractor confidence from 0 to 1.
- `method`: stable extractor/method identifier.
- `available`: optional boolean; false marks an unavailable measurement.

All numeric feature values except tempo are normalized to [0, 1]. Numeric vectors must have the same non-zero length for a comparison. Categorical arrays use Jaccard similarity. Numeric scalar/vector values use mean absolute distance converted to similarity. Tempo is positive BPM and uses octave-equivalent (half/double-time) distance.

## Dimension representation

| Dimension | Expected representation |
|---|---|
| genre_style | Array of normalized genre/style strings |
| timbre | Numeric feature vector |
| energy | Numeric feature vector |
| rhythm | Numeric feature vector |
| mood | Numeric feature vector |
| tempo | Positive BPM number |
| harmony | Array of normalized key/chroma labels, or a numeric vector |
| structure | Array of normalized section labels, or a numeric vector |

The baseline scorer deliberately uses transparent, deterministic distance functions. It does not yet provide taxonomy-aware genre similarity, perceptual timbre embeddings, validated mood recognition, beat-grid extraction, key detection, or section segmentation. Until those extractors exist, fingerprints should only include dimensions supported by real evidence. Synthetic fixtures are for tests, not production track analysis.

## Confidence and missing data

Pair confidence for a dimension is the lower confidence of the two track measurements. If method identifiers differ, confidence is discounted by 20% and both method IDs are retained in the result. Missing or unavailable dimensions are excluded from the score and coverage denominator. If total confidence-weighted coverage is below 50%, the result has `insufficient_data` status and no numeric relationship score.

## Versioning

Increment `fingerprint_version` when extraction semantics or feature layout changes. Increment the relationship model version when weights, similarity transforms, thresholds, or aggregation behavior changes. Cached comparisons must include both fingerprint versions and the relationship model version in their key.
