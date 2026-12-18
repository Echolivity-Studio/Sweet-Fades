# foobar2000 Native Component Spike

## Purpose

The final product is a native foobar2000 component. The Python analysis engine is a development and analysis service, not the product users install or interact with directly.

This spike must answer the playback-integration questions before more analysis features are added.

## Target platform

- foobar2000 v2, Windows x64 first.
- Current official foobar2000 SDK as of this work: 2026-12-03.
- C++20 and Visual Studio 2022 or newer, matching the current SDK project files.
- Build and test against the user's installed foobar2000 version before declaring compatibility.

## First vertical slice

Build the smallest loadable component that:

1. Is discovered and loaded by foobar2000.
2. Registers a playback callback and observes track start, stop, seek, and track changes.
3. Identifies the current track using stable media identity plus available file metadata.
4. Starts and stops a background worker without blocking the playback or audio-processing thread.
5. Reads a precomputed transition decision from a local test fixture.
6. Exposes diagnostic logging so lifecycle and timing can be verified.
7. Unloads cleanly without orphaned worker threads or child processes.

This first slice does not perform live analysis, modify playlists automatically, or alter audio.

## Critical playback feasibility test

A normal DSP component processes the audio stream foobar2000 is already playing. It must not be assumed that a DSP alone can decode a second track and overlap it with the current track.

Before implementing crossfades, prove which supported integration point can provide two-track overlap while preserving foobar2000's normal decoder, output, seeking, pause, stop, and device-change behavior.

Evaluate the current SDK's playback, DSP, output, and track-skipping interfaces. Record a decision with a minimal reproducible prototype:

- **Preferred:** use a supported extension point that permits reliable overlap without replacing more of foobar2000's playback pipeline than necessary.
- **Alternative:** if true overlap cannot be achieved safely through a normal component, document the required custom playback/output architecture and its compatibility cost.
- Do not label a fade-to-silence between tracks as a crossfade.

## Threading and real-time rules

- No network calls, file scanning, database queries, process creation, locks with unbounded waits, heap allocation, or analysis on the audio callback/DSP processing path.
- Playback callbacks should capture minimal state and enqueue work.
- A worker owns IPC, cache access, analysis requests, and transition planning.
- Audio processing may consume only an already-prepared, bounded, immutable transition plan.
- Every queue must be bounded; stale work must be cancellable or safely discarded.
- Shutdown must signal cancellation, join workers, and release resources deterministically.

## Engine boundary

Keep the analysis engine independent of foobar2000. The native component communicates through a versioned local protocol.

Initial request/response concepts:

- `hello`: protocol version and engine capabilities.
- `get_track_analysis`: stable media identity and analysis version.
- `get_transition`: outgoing track, candidate incoming track, playback context, and model version.
- `cancel`: request ID.
- Responses include request ID, protocol version, status, data, and diagnostic error information.

Use a local Windows IPC mechanism (named pipe is the current proposal). Define framing, maximum message size, timeouts, cancellation, and process lifecycle before implementation. Never interpolate media paths into shell commands.

## Acceptance criteria

- Component loads in foobar2000 v2 x64 and unloads cleanly.
- Playback events are observed without changing playback behavior.
- A deliberately delayed or unavailable engine never stalls playback.
- Engine crash, timeout, malformed response, stale result, or missing cache falls back to ordinary playback.
- No worker or IPC operation executes on the audio callback/DSP processing path.
- Crossfade feasibility is demonstrated with a real two-track test, or explicitly rejected with a documented technical reason.
- Build instructions and the tested SDK/foobar2000 versions are recorded.

## Out of scope for this spike

- Full-library scanning.
- More metadata providers.
- Automatic relationship matrix generation for the entire library.
- User-facing settings UI.
- Production crossfade scheduling.
- Packaging and public release.

## Immediate sequence

1. Fix and confirm the existing analysis-engine CI baseline.
2. Download the official SDK and build a minimal x64 component.
3. Verify playback callback lifecycle and clean shutdown.
4. Prototype and prove (or disprove) true two-track overlap.
5. Freeze the native/engine protocol based on the proven integration design.
6. Only then connect the relationship and transition engines to playback.
