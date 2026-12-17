import shutil
import subprocess
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from sweetfades.media import fingerprint_media


def write_decoded_wav(path):
    sample_rate = 11025
    time = np.arange(sample_rate * 2) / sample_rate
    samples = (0.3 * np.sin(2 * np.pi * 220 * time) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(samples.tobytes())


def test_compressed_audio_uses_ffmpeg_decoder(tmp_path, monkeypatch):
    source = tmp_path / "library-track.opus"
    monkeypatch.setattr(shutil, "which", lambda _: "/usr/bin/ffmpeg")

    def fake_run(command, **kwargs):
        write_decoded_wav(Path(command[-1]))
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = fingerprint_media(source, track_id="opus-track")

    assert result["track_id"] == "opus-track"
    assert result["fingerprint_version"] == "audio-fingerprint-v1+ffmpeg"
    assert result["source"]["filename"] == "library-track.opus"
    assert result["extractor"]["decoder"] == "ffmpeg"
    assert result["dimensions"]["timbre"]["method"].endswith("+ffmpeg")


def test_compressed_audio_requires_ffmpeg(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(ValueError, match="FFmpeg was not found"):
        fingerprint_media(tmp_path / "track.opus", track_id="x")


def test_ffmpeg_decode_errors_are_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1, stderr="decoder failed"),
    )
    with pytest.raises(ValueError, match="decoder failed"):
        fingerprint_media(tmp_path / "broken.flac", track_id="x")


def test_wav_bypasses_ffmpeg(tmp_path, monkeypatch):
    path = tmp_path / "direct.wav"
    write_decoded_wav(path)
    monkeypatch.setattr(shutil, "which", lambda _: None)
    result = fingerprint_media(path, track_id="wav-track")
    assert result["fingerprint_version"] == "audio-fingerprint-v1"
