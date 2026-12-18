# Sweet Fades — native foobar2000 component prototype

This directory contains the first native Windows x64 component slice. It is intentionally limited to component loading, playback-event observation, bounded event handoff, and deterministic worker shutdown.

It does **not** alter playback, perform a crossfade, launch the Python engine, or scan the library.

## Requirements

- foobar2000 v2 x64
- Visual Studio 2022 or newer with the C++ desktop workload
- CMake 3.24+
- Official foobar2000 SDK 2026-12-03 (or a compatible v2 SDK)

Download the SDK from https://www.foobar2000.org/SDK and extract it. The SDK root must contain both `pfc/` and `foobar2000/`.

## Configure and build

From the repository root, in a Visual Studio Developer PowerShell:

```powershell
cmake -S .\foobar2000 -B .\build\foobar2000 -A x64 -DFB2K_SDK_ROOT="C:\path\to\SDK-2026-12-03"
cmake --build .\build\foobar2000 --config Release
```

The output is `build\foobar2000\Release\foo_sweetfades.dll`.

## Install for local testing

1. Close foobar2000.
2. Copy `foo_sweetfades.dll` into the foobar2000 `user-components-x64\foo_sweetfades\` directory (create the directory if needed).
3. Start foobar2000.
4. Confirm **Sweet Fades** appears under Preferences → Components.
5. Start, pause, seek, change, and stop tracks.
6. Inspect the Windows debugger output (Visual Studio Output window or DebugView) for `Sweet Fades:` messages.
7. Exit foobar2000 and confirm the component unloads without hanging.

Remove the component directory to uninstall.

## Safety properties

- Playback callbacks only enqueue small event records into a preallocated ring (no heap allocation or blocking wait).
- The handoff is a fixed-size 64-slot single-producer/single-consumer ring; overflow drops the newest diagnostic event.
- No filesystem, network, process, database, or audio work occurs in the callback.
- The worker is started/stopped by foobar2000's init/quit lifecycle and joined on shutdown.
- The observer has no playback-control side effects.

## Current limitations

- Track identity is not yet captured; this slice verifies lifecycle only.
- Logging uses `OutputDebugStringA`, not foobar2000's console.
- The worker queue is diagnostic scaffolding, not the final engine IPC queue.
- This component has not yet been compiled against the SDK or loaded in the user's foobar2000 installation. Those are the next validation gates.
