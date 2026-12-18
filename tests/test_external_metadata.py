import json
from types import SimpleNamespace

import pytest

from sweetfades import external_metadata


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_acousticbrainz_lookup_validates_mbid_and_preserves_payload(monkeypatch):
    payload = {"rhythm": {"bpm": 138.0}, "tonal": {"key_key": "F#"}}
    monkeypatch.setattr(external_metadata, "_get_json", lambda url: payload)

    result = external_metadata.lookup_acousticbrainz(
        "12345678-1234-1234-1234-123456789abc"
    )

    assert result["provider"] == "acousticbrainz"
    assert result["data"] == payload
    assert result["recording_mbid"] == "12345678-1234-1234-1234-123456789abc"


def test_acousticbrainz_rejects_invalid_mbid():
    with pytest.raises(ValueError, match="valid MusicBrainz"):
        external_metadata.lookup_acousticbrainz("not-an-mbid")


def test_getsongbpm_requires_key(monkeypatch):
    monkeypatch.delenv("GETSONGBPM_API_KEY", raising=False)
    with pytest.raises(ValueError, match="requires an API key"):
        external_metadata.lookup_getsongbpm("Artist", "Track")


def test_getsongbpm_search_returns_candidates_without_selecting(monkeypatch):
    captured = {}

    def fake_get_json(url, *, headers=None):
        captured["url"] = url
        captured["headers"] = headers
        return {"search": [{"id": "abc", "title": "Track", "tempo": "138"}]}

    monkeypatch.setattr(external_metadata, "_get_json", fake_get_json)
    result = external_metadata.lookup_getsongbpm(
        "Artist", "Track", api_key="test-key"
    )

    assert result["status"] == "found"
    assert result["candidates"][0]["tempo"] == "138"
    assert captured["headers"] == {"X-API-KEY": "test-key"}
    assert "song%3ATrack+artist%3AArtist" in captured["url"]


def test_getsongbpm_not_found_is_explicit(monkeypatch):
    monkeypatch.setattr(external_metadata, "_get_json", lambda *args, **kwargs: {"search": []})
    result = external_metadata.lookup_getsongbpm("Artist", "Unknown", api_key="test")
    assert result["status"] == "not_found"
    assert result["candidates"] == []


def test_acoustid_requires_both_keys(monkeypatch):
    monkeypatch.delenv("ACOUSTID_APP_KEY", raising=False)
    monkeypatch.delenv("ACOUSTID_USER_KEY", raising=False)
    with pytest.raises(ValueError, match="ACOUSTID_APP_KEY"):
        external_metadata.identify_acoustid("track.opus")


def test_acoustid_runs_fpcalc_and_posts_only_fingerprint(monkeypatch):
    captured = {}
    monkeypatch.setenv("ACOUSTID_APP_KEY", "app-key")
    monkeypatch.setenv("ACOUSTID_USER_KEY", "user-key")
    monkeypatch.setattr(external_metadata.shutil, "which", lambda name: "/usr/bin/fpcalc")
    monkeypatch.setattr(
        external_metadata.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout=json.dumps({"duration": 215.4, "fingerprint": "chromaprint-data"})
        ),
    )

    def fake_post(url, fields, *, headers=None):
        captured["url"] = url
        captured["fields"] = fields
        captured["headers"] = headers
        return {"status": "ok", "results": [{"recordings": [{"id": "mbid"}]}]}

    monkeypatch.setattr(external_metadata, "_post_json", fake_post)
    result = external_metadata.identify_acoustid("track.opus")

    assert result["provider"] == "acoustid"
    assert result["status"] == "found"
    assert captured["fields"]["fingerprint"] == "chromaprint-data"
    assert captured["fields"]["duration"] == "215"
    assert captured["headers"]["Acoustid-App-Key"] == "app-key"
    assert captured["headers"]["Acoustid-User-Key"] == "user-key"
