# Sweet Fades

Adaptive, music-aware transitions for foobar2000.

**Status:** R0.5 — baseline audio fingerprints, weighted relationships and external metadata adapters (prototype)

Sweet Fades is designed as two cooperating pieces:

1. **Analysis engine** — a standalone process that analyses audio and emits versioned JSON metadata.
2. **foobar2000 component** — a native C++20 x64 component that will request analysis results and eventually schedule adaptive transitions.

R0.1 established the external engine contract; R0.3 added weighted track relationships and a version-aware SQLite cache; R0.4 adds the first audio-derived fingerprint extractor; R0.5 adds optional read-only enrichment from external music databases. It does **not** implement playback transitions or claim to reproduce Plexamp's proprietary/internal algorithm.

## Current capabilities

- Read uncompressed PCM WAV files (8/16/24/32-bit integer PCM).
- Optionally decode Opus, FLAC, MP3 and other FFmpeg-supported formats through an external FFmpeg executable.
- Produce duration, sample peak, windowed RMS levels and candidate silence regions.
- Emit deterministic, versioned JSON.
- Extract a baseline audio fingerprint: 32-band spectral profile, RMS energy profile, onset-envelope rhythm profile and coarse tempo estimate.
- Compare fingerprints using weighted, confidence-aware relationship scoring.
- Cache pairwise relationship results in SQLite and retrieve cached top-K related tracks.
- Identify local audio through the community-submitted AcoustID fingerprint database (external Chromaprint/fpcalc required).
- Query historical AcousticBrainz low-level analysis by MusicBrainz recording MBID.
- Search GetSongBPM for BPM/key candidates using an optional API key.
- Keep external evidence separate from locally computed fingerprints; ambiguous catalogue matches are never silently accepted.
- Run without modifying audio files or foobar2000 playlists.

Float WAV, EBU R128/BS.1770 loudness, reliable beat grids, genre/mood/key/structure recognition, intro/outro classification, directional transition scoring and playback integration are future work. The current tempo and timbre descriptors are baselines, not perceptually validated classifiers.

## Quick start (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
sweet-fades analyze "C:\Music\example.wav" --pretty
sweet-fades fingerprint "C:\Music\example.opus" --track-id "library:track-001" --pretty
sweet-fades compare "track-a.json" "track-b.json" --cache ".\sweet-fades.sqlite" --pretty
pytest
```

## External metadata lookup

```powershell
# AcoustID identity lookup (install Chromaprint/fpcalc and configure both keys)
$env:ACOUSTID_APP_KEY = "your-application-key"
$env:ACOUSTID_USER_KEY = "your-personal-user-key"
sweet-fades identify "C:\Music\example.opus" --pretty

# Historical AcousticBrainz analysis (requires a MusicBrainz recording MBID)
sweet-fades metadata --recording-mbid "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" --pretty

# GetSongBPM search (register an API key and configure the backlink first)
$env:GETSONGBPM_API_KEY = "your-key"
sweet-fades metadata --artist "Artist Name" --title "Track Title" --pretty
```

See [docs/EXTERNAL-METADATA.md](docs/EXTERNAL-METADATA.md) for provider limitations, API terms, and data-integrity rules. AcousticBrainz is a discontinued historical archive, not a trusted source of ground truth. AcoustID identifies recordings; GetSongBPM supplies BPM/key catalogue candidates. External results are evidence only; they never overwrite local analysis.

## Project layout

- `src/sweetfades/` — external analysis engine and CLI
- `schemas/` — stable JSON contract for the future native component
- `docs/ARCHITECTURE.md` — component boundaries and IPC plan
- `docs/R0.1.md` — initial scope, acceptance criteria and known limits
- `docs/AUDIO-FINGERPRINT-V1.md` — current audio feature definitions and limitations
- `docs/COMPRESSED-AUDIO.md` — optional FFmpeg decoding for compressed formats
- `docs/EXTERNAL-METADATA.md` — external metadata providers and safeguards
- `docs/RELATIONSHIP-ENGINE-V1.md` — weighted relationship model
- `tests/` — deterministic unit tests

## Design rules

- Analysis must never alter source media.
- The foobar2000 component must remain responsive; no long-running analysis on the playback thread.
- Missing or stale analysis must degrade to ordinary gapless playback, never a broken transition.
- The engine protocol is versioned and validated.
- Network enrichment is optional and never required for local analysis or playback.
- External provider data is provenance-tagged and cannot silently replace local measurements.

## License

MIT. Not affiliated with foobar2000 or Plex.
