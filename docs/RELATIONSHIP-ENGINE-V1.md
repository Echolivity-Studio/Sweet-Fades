# Relationship Engine v1.0 — Technical Specification

**Status:** Proposed implementation contract  
**Target milestone:** R0.3  
**Model ID:** `relationship-v1`

## 1. Purpose

Estimate how musically related two tracks are. This is a discovery and library-relationship score, not a prediction that the tracks will mix well.

Sweet Fades MUST keep these outputs separate:

- **Relationship score:** symmetric; compares the musical identity and character of two tracks.
- **Transition compatibility:** directional; evaluates whether track A can transition into track B and is specified separately.
- **Transition plan:** playback instruction produced only after transition compatibility and boundary analysis.

A high relationship score MUST NOT guarantee a transition. A low relationship score MUST NOT automatically prohibit one.

## 2. Weighted dimensions

The initial configurable weights total 1.0:

| Dimension ID | Weight | Evidence |
|---|---:|---|
| genre_style | 0.20 | Multi-label genre/style descriptors and taxonomy distance |
| timbre | 0.20 | Audio-derived spectral texture and instrument-family evidence |
| energy | 0.15 | Time-varying energy/dynamics profile, not only average loudness |
| rhythm | 0.15 | Beat pattern, rhythmic density and groove descriptors |
| mood | 0.10 | Audio-derived affect/atmosphere descriptors |
| tempo | 0.10 | Tempo distance with half-time/double-time hypotheses |
| harmony | 0.05 | Key/chroma and tonal-distance evidence |
| structure | 0.05 | Section sequence and arrangement progression |

Weights are defaults, not universal truths. They MUST be stored in a versioned model configuration and changed only with a model-version increment.

## 3. Score and confidence semantics

Each dimension returns:

- `similarity`: number in [0, 1].
- `confidence`: number in [0, 1].
- `method`: stable identifier for the method/model that generated the score.
- `available`: whether the dimension has usable evidence.

For available dimensions, calculate:

`relationship = 100 * sum(weight * confidence * similarity) / sum(weight * confidence)`

The denominator is the available evidence weight, not the sum of configured weights.

Rules:

1. If a dimension is unavailable, omit it from the numerator and denominator; do not treat missing data as zero similarity.
2. Return `insufficient_data` instead of a numeric relationship score if total confidence-weighted coverage is below 0.50 of configured weight.
3. Return `low_confidence` when coverage is at least 0.50 but below 0.75.
4. Return `usable` when coverage is at least 0.75.
5. Always expose coverage separately. A 90% score with 52% coverage is not equivalent to a 90% score with 98% coverage.
6. Do not round intermediate values. Round only serialized display values.

## 4. Initial similarity methods

These are deterministic baseline methods; ML-based extractors may replace individual feature providers later, while preserving the result contract.

- **Genre/style:** compare normalized multi-label descriptors using a curated hierarchy/distance table. Exact labels match; parent/child and adjacent styles receive partial similarity. Unknown labels are not assumed dissimilar.
- **Timbre:** compare normalized audio feature vectors using a documented distance-to-similarity transform. Store feature extractor/version identifiers. Do not claim instrument recognition from spectral features alone.
- **Energy:** compare normalized, time-aligned coarse energy profiles plus distribution statistics. Keep loudness normalization separate from dynamics.
- **Rhythm:** compare beat interval patterns, rhythmic density and onset/groove descriptors. BPM equality alone is insufficient.
- **Mood:** compare a fixed, documented descriptor vector. If no validated mood extractor exists, mark unavailable rather than inventing labels.
- **Tempo:** compare plausible tempo hypotheses, including half/double-time. Use a smooth distance function; expose the selected hypothesis and confidence.
- **Harmony:** compare chroma/key evidence with a documented tonal-distance map. Unknown or unstable key estimates are unavailable.
- **Structure:** compare coarse section sequences and relative section positions. Do not infer verse/chorus labels from silence or loudness alone.

Every method must have unit tests, documented input ranges, and deterministic behavior for a fixed extractor version.

## 5. Relationship bands

Initial display labels:

| Score | Label |
|---:|---|
| 90–100 | extremely_related |
| 80–<90 | highly_related |
| 65–<80 | related |
| 45–<65 | loosely_related |
| 0–<45 | dissimilar |

These are presentation bands only. They must not be used as hard transition gates and should be recalibrated against a human-reviewed listening set.

## 6. Pairwise matrix and scale

For N tracks, a complete matrix requires N(N-1)/2 unique comparisons. Do not eagerly compute or persist a dense all-library matrix.

Required behavior:

- Store one versioned fingerprint per track.
- Compute pair scores lazily when requested or during bounded background jobs.
- Cache by ordered pair of stable track IDs plus both fingerprint versions and relationship model version.
- Canonicalize pair identity so A-B and B-A share one cached result.
- Return nearest neighbors/top-K without requiring a full matrix.
- Invalidate only pairs involving a track whose fingerprint changes, or when the relationship model version changes.
- Never run analysis or matrix computation on foobar2000's audio callback/playback thread.

## 7. Reference dataset and calibration

Before calling the score meaningful, create a small manually reviewed dataset containing varied genres, artists, production styles, acoustic/electronic tracks, and edge cases.

For each pair, collect:
- Human relatedness rating (0–100).
- Optional tags explaining why the tracks are related.
- Extractor and model versions.
- Separate human judgement of whether A→B is a good transition (not part of this score).

Evaluate rank correlation and top-K relevance, not just average numeric error. Preserve disagreements; musical relatedness is partly subjective.

## 8. Acceptance criteria

1. Identical track fingerprints score 100 for every available dimension.
2. Pair scoring is symmetric: relationship(A,B) equals relationship(B,A).
3. Missing dimensions do not become zero-similarity penalties.
4. Insufficient coverage returns no numeric score and an explicit status.
5. Same inputs and versions produce deterministic output.
6. Weight changes require a new model version and invalidate cached relationship results.
7. The result schema validates all output.
8. Tests cover identical, unrelated, partially missing, low-confidence, and version-mismatch cases.
9. Relationship results do not contain fade duration, fade curves, entry/exit points, or directional transition recommendations.

## 9. Out of scope

- Predicting whether a crossfade sounds good.
- Choosing overlap duration or fade curves.
- DJ sequencing or playlist generation.
- Claiming semantic genre, instrument, mood, or section understanding without validated extractors.
- Reproducing Plexamp's proprietary algorithm.

## 10. Implementation order

1. Stabilize R0.1 packaging, tests and CI.
2. Define versioned per-track fingerprint contract and extraction provenance.
3. Implement pure relationship scoring against synthetic fingerprints.
4. Add tests and reference fixtures.
5. Connect real feature extractors incrementally as they become available.
6. Add bounded top-K relationship queries and cache.
7. Calibrate weights and bands against human-reviewed listening examples.
