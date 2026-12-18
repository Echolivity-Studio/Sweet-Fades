import json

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
