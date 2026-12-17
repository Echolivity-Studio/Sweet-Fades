import json
import wave
from pathlib import Path

import numpy as np
import pytest

from sweetfades.audio_fingerprint import fingerprint_wav


def write_pcm(path, samples, sample_rate=11025):
    values = np.clip(samples, -1.0, 1.0)
    pcm = (values * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())


def test_fingerprint_extracts_real_audio_dimensions(tmp_path):
    sample_rate = 11025
    time = np.arange(sample_rate * 8) / sample_rate
    pulse = ((time % 0.5) < 0.04).astype(np.float32)
    tone = 0.35 * np.sin(2 * np.pi * 110 * time)
    samples = np.clip(pulse * 0.5 + tone, -1.0, 1.0)
    path = tmp_path / "dub-techno-test.wav"
    write_pcm(path, samples)

    result = fingerprint_wav(path, track_id="track-001")

    assert result["track_id"] == "track-001"
    assert result["fingerprint_version"] == "audio-fingerprint-v1"
    assert len(result["dimensions"]["timbre"]["features"]) == 32
    assert len(result["dimensions"]["energy"]["features"]) == 6
    assert len(result["dimensions"]["rhythm"]["features"]) == 8
    assert result["dimensions"]["tempo"]["features"] > 0
    assert result["source"]["duration_seconds"] == 8.0
    assert result["source"]["sample_rate_hz"] == sample_rate
    assert result["source"]["analysis_sample_rate_hz"] == sample_rate


def test_fingerprint_is_deterministic(tmp_path):
    sample_rate = 11025
    time = np.arange(sample_rate * 3) / sample_rate
    path = tmp_path / "tone.wav"
    write_pcm(path, 0.4 * np.sin(2 * np.pi * 220 * time))
    assert fingerprint_wav(path, track_id="x") == fingerprint_wav(path, track_id="x")


def test_fingerprint_rejects_short_audio(tmp_path):
    path = tmp_path / "short.wav"
    write_pcm(path, np.zeros(1000, dtype=np.float32))
    with pytest.raises(ValueError, match="one second"):
        fingerprint_wav(path, track_id="x")


def test_fingerprint_requires_track_id(tmp_path):
    path = tmp_path / "valid.wav"
    write_pcm(path, np.zeros(11025, dtype=np.float32))
    with pytest.raises(ValueError, match="track_id"):
        fingerprint_wav(path, track_id=" ")


def test_fingerprint_schema_is_valid_json_and_allows_extractor_metadata():
    schema_path = Path(__file__).parents[1] / "schemas" / "fingerprint-v1.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    assert schema["type"] == "object"
    assert {"track_id", "fingerprint_version", "dimensions", "source", "extractor"} <= set(
        schema["properties"]
    )


def test_high_sample_rate_is_downsampled_and_source_rate_is_preserved(tmp_path):
    source_rate = 44100
    time = np.arange(source_rate * 2) / source_rate
    path = tmp_path / "high-rate.wav"
    write_pcm(path, 0.25 * np.sin(2 * np.pi * 440 * time), sample_rate=source_rate)

    result = fingerprint_wav(path, track_id="high-rate")

    assert result["source"]["sample_rate_hz"] == source_rate
    assert result["source"]["analysis_sample_rate_hz"] == 11025
    assert result["source"]["duration_seconds"] == 2.0
