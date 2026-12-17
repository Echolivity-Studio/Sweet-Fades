# Compressed Audio Decoding

Sweet Fades can fingerprint WAV directly. For compressed formats such as Opus, FLAC and MP3, it can optionally use a separately installed FFmpeg executable.

## Behavior

- WAV input bypasses FFmpeg and uses the native PCM reader.
- Other formats are decoded to a temporary mono, 11,025 Hz, 16-bit PCM WAV.
- The temporary decoded file is removed automatically after analysis.
- Source media is never modified.
- The fingerprint version and dimension method identifiers include the FFmpeg decoder path so cached relationships from direct WAV analysis are not silently reused.
- If FFmpeg is missing, times out, or cannot decode the input, the command returns an actionable error.

## Install

Install an FFmpeg build separately and ensure `ffmpeg` is available on PATH. Sweet Fades does not bundle FFmpeg or link to its libraries. Codec availability depends on the installed FFmpeg build.

## Current limitation

This adapter is a first compatibility layer, not a production batch scanner. It starts one FFmpeg process per compressed track. A future long-running analysis worker should reuse decoder discovery/version information and schedule bounded parallel decoding.
