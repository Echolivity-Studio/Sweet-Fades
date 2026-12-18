from __future__ import annotations

from collections.abc import Mapping

import json
import os
import re
import shutil
import subprocess
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


_ACOUSTICBRAINZ_BASE = "https://acousticbrainz.org/api/v1"
_ACOUSTID_LOOKUP_URL = "https://api.acoustid.org/v2/lookup"
_GETSONGBPM_BASE = "https://api.getsong.co"
_MBID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


class MetadataLookupError(RuntimeError):
    """Raised when an external metadata provider cannot complete a lookup."""


def _get_json(url: str, *, headers: Mapping[str, str] | None = None) -> Any:
    request = Request(url, headers={"User-Agent": "Sweet-Fades/0.1.0", **(headers or {})})
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise MetadataLookupError(f"External metadata request failed: {exc}") from exc


def _post_json(url: str, fields: Mapping[str, str], *, headers: Mapping[str, str] | None = None) -> Any:
    body = urlencode(fields).encode("utf-8")
    request = Request(
        url,
        data=body,
        headers={
            "User-Agent": "Sweet-Fades/0.1.0",
            "Content-Type": "application/x-www-form-urlencoded",
            **(headers or {}),
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise MetadataLookupError(f"External metadata request failed: {exc}") from exc


def lookup_acousticbrainz(recording_mbid: str) -> dict[str, Any]:
    """Fetch historical AcousticBrainz low-level analysis for a MusicBrainz recording ID."""
    if not _MBID_RE.fullmatch(recording_mbid):
        raise ValueError("recording_mbid must be a valid MusicBrainz recording UUID")
    url = f"{_ACOUSTICBRAINZ_BASE}/{recording_mbid.lower()}/low-level"
    payload = _get_json(url)
    if not isinstance(payload, Mapping):
        raise MetadataLookupError("AcousticBrainz returned an unexpected response")
    return {
        "provider": "acousticbrainz",
        "recording_mbid": recording_mbid.lower(),
        "status": "found",
        "retrieved_from": url,
        "data": dict(payload),
        "authority": "historical community-submitted analysis; unverified",
    }


def identify_acoustid(
    audio_path: str,
    *,
    app_key: str | None = None,
    user_key: str | None = None,
) -> dict[str, Any]:
    """Identify a local audio file via fpcalc + AcoustID; audio itself is not uploaded."""
    application_key = app_key or os.environ.get("ACOUSTID_APP_KEY")
    personal_key = user_key or os.environ.get("ACOUSTID_USER_KEY")
    if not application_key:
        raise ValueError("Set ACOUSTID_APP_KEY to your registered AcoustID application key")
    if not personal_key:
        raise ValueError("Set ACOUSTID_USER_KEY to your AcoustID user key")
    executable = shutil.which("fpcalc")
    if not executable:
        raise MetadataLookupError("fpcalc was not found; install Chromaprint and add fpcalc to PATH")
    try:
        process = subprocess.run(
            [executable, "-json", audio_path],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        fingerprint = json.loads(process.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise MetadataLookupError(f"Could not fingerprint audio with fpcalc: {exc}") from exc
    duration = fingerprint.get("duration")
    chromaprint = fingerprint.get("fingerprint")
    if not isinstance(duration, (int, float)) or duration <= 0 or not chromaprint:
        raise MetadataLookupError("fpcalc returned incomplete duration/fingerprint data")
    payload = _post_json(
        _ACOUSTID_LOOKUP_URL,
        {
            "format": "json",
            "duration": str(int(round(duration))),
            "fingerprint": str(chromaprint),
            "meta": "recordings+sources",
        },
        headers={"Acoustid-App-Key": application_key, "Acoustid-User-Key": personal_key},
    )
    if not isinstance(payload, Mapping) or payload.get("status") != "ok":
        raise MetadataLookupError(f"AcoustID lookup failed: {payload}")
    return {
        "provider": "acoustid",
        "status": "found" if payload.get("results") else "not_found",
        "duration_seconds": duration,
        "results": payload.get("results", []),
        "authority": "community-submitted audio fingerprint identity; verify recording match",
    }


def lookup_getsongbpm(
    artist: str,
    title: str,
    *,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Search GetSongBPM and return candidates without silently choosing a recording."""
    if not artist.strip() or not title.strip():
        raise ValueError("artist and title must both be non-empty")
    key = api_key or os.environ.get("GETSONGBPM_API_KEY")
    if not key:
        raise ValueError(
            "GetSongBPM requires an API key. Set GETSONGBPM_API_KEY; see docs/EXTERNAL-METADATA.md"
        )
    lookup = f"song:{title.strip()} artist:{artist.strip()}"
    query = urlencode({"type": "both", "lookup": lookup, "limit": 10})
    url = f"{_GETSONGBPM_BASE}/search/?{query}"
    payload = _get_json(url, headers={"X-API-KEY": key})
    if not isinstance(payload, Mapping):
        raise MetadataLookupError("GetSongBPM returned an unexpected response")
    candidates = payload.get("search", [])
    if not isinstance(candidates, list):
        raise MetadataLookupError("GetSongBPM response did not contain a search array")
    return {
        "provider": "getsongbpm",
        "query": {"artist": artist.strip(), "title": title.strip()},
        "status": "found" if candidates else "not_found",
        "candidates": candidates,
        "authority": "third-party catalogue; candidate match requires review",
    }


def lookup_external_metadata(
    *,
    recording_mbid: str | None = None,
    artist: str | None = None,
    title: str | None = None,
    getsongbpm_api_key: str | None = None,
) -> dict[str, Any]:
    """Query only providers for which the caller supplied sufficient identifiers."""
    results: dict[str, Any] = {
        "schema_version": "external-metadata-v1",
        "matches_are_unverified": True,
        "providers": [],
    }
    if recording_mbid:
        results["providers"].append(lookup_acousticbrainz(recording_mbid))
    if artist and title:
        results["providers"].append(
            lookup_getsongbpm(artist, title, api_key=getsongbpm_api_key)
        )
    if not results["providers"]:
        raise ValueError("Supply a recording MBID and/or both --artist and --title")
    return results
