import sys
import wave

import numpy as np

from sweetfades.cli import main


def test_fingerprint_cli_emits_json(tmp_path, monkeypatch, capsys):
    sample_rate = 11025
    time = np.arange(sample_rate * 2) / sample_rate
    samples = (0.3 * np.sin(2 * np.pi * 220 * time) * 32767).astype("<i2")
    path = tmp_path / "cli-tone.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(samples.tobytes())

    monkeypatch.setattr(
        sys,
        "argv",
        ["sweet-fades", "fingerprint", str(path), "--track-id", "cli-track"],
    )
    assert main() == 0
    assert '"track_id": "cli-track"' in capsys.readouterr().out
