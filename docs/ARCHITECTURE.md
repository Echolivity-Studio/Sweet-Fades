# Architecture

```text
foobar2000 v2 x64
  native C++20 component
       | asynchronous, versioned request/response
       v
local Sweet Fades analysis engine
  decoder / signal analysis / boundary candidates / transition proposal
       |
       v
local disposable cache (media identity + analysis version)
```

## R0.1 boundary

R0.1 is a command-line process for manual testing. It accepts a local WAV path and emits JSON conforming to `schemas/analysis-v1.schema.json`. It does not expose IPC or control playback.

## Planned IPC

Use a Windows named pipe with request IDs, bounded message sizes, explicit protocol version, timeout/cancellation, and no shell interpolation of media paths. Manage process lifecycle off the audio thread; check cache before analysis. Never make synchronous subprocess calls from an audio callback or DSP process function.

## Evolution

1. R0.1: integer PCM WAV, peak, window RMS, silence candidates.
2. R0.2: decoder abstraction, common formats, EBU R128 / BS.1770 validation.
3. R0.3: intro/outro and structural feature extraction.
4. R0.4: pairwise transition scoring and overlap recommendation.
5. R0.5: native component, pre-analysis and cache.
6. R1.0: scheduling, settings UI, packaging and library validation.

## Invariants

- Source media is read-only.
- Cache is disposable and rebuildable.
- Results identify schema and analysis versions.
- Missing, corrupt, stale or timed-out analysis falls back to ordinary playback.
- No transition decision is made from metadata alone when audio evidence is missing.
