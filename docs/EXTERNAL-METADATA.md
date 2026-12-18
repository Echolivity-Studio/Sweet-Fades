# External Metadata Enrichment (R0.5)

Sweet Fades can query historical/community analysis sources as corroborating evidence. These results are kept separate from audio-derived fingerprints and must never overwrite them.

## Providers

### AcousticBrainz (read-only historical archive)

- Lookup key: MusicBrainz **recording** MBID (not artist or release MBID).
- Endpoint: `GET https://acousticbrainz.org/api/v1/{recording_mbid}/low-level`.
- Returns the provider's original low-level JSON document, including whatever rhythm/tonal descriptors are present.
- The project stopped accepting submissions in 2022. Its maintainers explicitly cautioned that the collected dataset was not accurate enough to promote as authoritative.
- Data is CC0. Treat it as historical, unverified evidence.

### GetSongBPM

- Search by artist and title using `GET https://api.getsong.co/search/`.
- Set `GETSONGBPM_API_KEY` in the environment. The key is sent in the `X-API-KEY` header.
- A free key requires registration and a backlink to GetSongBPM in the application/site. The API documents a limit of 3,000 requests/hour.
- Search results are returned as candidates. Sweet Fades deliberately does not auto-select a recording based on title alone.

## CLI

```powershell
# AcousticBrainz, using a known MusicBrainz recording MBID
sweet-fades metadata --recording-mbid "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" --pretty

# GetSongBPM search (set the API key first)
$env:GETSONGBPM_API_KEY = "your-key"
sweet-fades metadata --artist "Artist Name" --title "Track Title" --pretty

# Query both providers
sweet-fades metadata --recording-mbid "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" --artist "Artist Name" --title "Track Title" --pretty
```

## Data integrity rules

- Provider payloads are stored as external evidence, not merged into local fingerprint dimensions.
- Each result identifies its provider, query/recording ID, status, and authority caveat.
- Multiple GetSongBPM candidates remain visible; no fuzzy candidate is silently accepted.
- Missing provider data is not a zero score and does not reduce local fingerprint confidence.
- Network errors fail the metadata command; they do not affect local analysis or playback.
- No audio is uploaded to either provider by this adapter.

## Deliberate exclusions

AcoustID is an audio-identification service, not an acoustic-feature database. Its fingerprint lookup requires Chromaprint/fpcalc and application credentials; from 1 January 2027 its lookup API also requires a user key. It should be implemented as a separate identity-resolution stage after explicit credential and privacy handling, not hidden inside every fingerprint operation.
