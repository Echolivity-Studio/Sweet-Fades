# Audio Fingerprint v1 — Baseline Extractor

This release introduces the first genuine audio-derived fingerprint. It reads uncompressed integer-PCM WAV files and emits only measurements it actually computes.

## Extracted dimensions

- **Timbre:** normalized 32-band log-frequency spectral power profile, sampled at half-second intervals.
- **Energy:** six normalized values derived from RMS level percentiles and dynamic spread over 100 ms windows.
- **Rhythm:** eight normalized onset-envelope autocorrelation values over candidate beat periods.
- **Tempo:** coarse BPM estimate from the strongest onset-envelope autocorrelation in the 60–200 BPM search range.

Genre/style, mood, harmony/key, and track structure are intentionally omitted. No metadata is guessed.

## Limitations

The tempo estimate is a rough periodicity estimate, not a beat grid or downbeat detector. Half/double-time ambiguity remains. The timbre profile is a basic spectral descriptor, not a learned perceptual embedding. The energy profile describes global level distribution, not musical intensity semantics.

Confidence values are provisional engineering priors, not calibrated probabilities. They must be calibrated against a manually reviewed reference set before relationship scores are interpreted as perceptual truth.

## Input and runtime

- PCM WAV, 8/16/24/32-bit integer, mono or multi-channel.
- Compressed formats can be decoded through the optional FFmpeg adapter documented in [COMPRESSED-AUDIO.md](COMPRESSED-AUDIO.md).
- Audio is downmixed to mono and resampled to 11,025 Hz (box-average downsampling for higher-rate input; linear interpolation for lower-rate input).
- Source sample rate and analysis sample rate are recorded separately in the fingerprint provenance. For FFmpeg-decoded inputs, the recorded source rate is the decoded PCM rate supplied to the feature extractor.
- NumPy performs vectorized decoding, resampling, spectral analysis and statistics.
- Compressed formats such as Opus/FLAC/MP3 require FFmpeg to be installed; they are not silently accepted when the decoder is unavailable.

## Versioning

The emitted fingerprint version is `audio-fingerprint-v1`. Any change to feature layout, scaling, resampling, or extraction semantics requires a new fingerprint version so cached pair scores cannot be reused incorrectly.
