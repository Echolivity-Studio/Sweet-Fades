import struct
import wave

import pytest

from sweetfades.analyzer import analyze_wav


def write_wav(path, samples, sample_rate=1000):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(b"".join(struct.pack("<h", value) for value in samples))


def test_duration_and_peak(tmp_path):
    path = tmp_path / "tone.wav"
    write_wav(path, [0, 16384, -16384, 0], sample_rate=4)
    result = analyze_wav(path, window_seconds=0.5, minimum_silence_seconds=0.1)
    assert result["audio"]["duration_seconds"] == 1.0
    assert result["measurements"]["sample_peak_dbfs"] == pytest.approx(-6.021, abs=0.01)


def test_silence_regions(tmp_path):
    path = tmp_path / "silence.wav"
    write_wav(path, [0] * 500 + [12000] * 500 + [0] * 500)
    regions = analyze_wav(path, window_seconds=0.1)["silence"]["regions"]
    assert len(regions) == 2
    assert regions[0] == {"start_seconds": 0.0, "end_seconds": 0.5}
    assert regions[1] == {"start_seconds": 1.0, "end_seconds": 1.5}


def test_non_silent_has_no_regions(tmp_path):
    path = tmp_path / "noise.wav"
    write_wav(path, [10000] * 1000)
    assert analyze_wav(path)["silence"]["regions"] == []


def test_invalid_window_rejected(tmp_path):
    path = tmp_path / "tone.wav"
    write_wav(path, [0] * 100)
    with pytest.raises(ValueError, match="Window"):
        analyze_wav(path, window_seconds=0)


def test_output_does_not_expose_absolute_path(tmp_path):
    path = tmp_path / "private-name.wav"
    write_wav(path, [0] * 100)
    result = analyze_wav(path)
    assert result["source"]["path"] == "private-name.wav"
    assert str(tmp_path) not in str(result)
