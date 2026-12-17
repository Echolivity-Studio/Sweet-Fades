import json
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


def test_compare_cli_uses_optional_sqlite_cache(tmp_path, monkeypatch, capsys):
    fingerprint = {
        "fingerprint_version": "test-v1",
        "dimensions": {
            "genre_style": {
                "features": ["ambient"],
                "confidence": 1.0,
                "method": "tags-v1",
                "available": True,
            },
            "timbre": {
                "features": [0.2, 0.8],
                "confidence": 1.0,
                "method": "dsp-v1",
                "available": True,
            },
            "energy": {
                "features": [0.3, 0.7],
                "confidence": 1.0,
                "method": "dsp-v1",
                "available": True,
            },
            "rhythm": {
                "features": [0.1, 0.9],
                "confidence": 1.0,
                "method": "dsp-v1",
                "available": True,
            },
            "tempo": {
                "features": 120,
                "confidence": 1.0,
                "method": "dsp-v1",
                "available": True,
            },
        },
    }
    path_a, path_b = tmp_path / "a.json", tmp_path / "b.json"
    path_a.write_text(json.dumps({"track_id": "a", **fingerprint}), encoding="utf-8")
    path_b.write_text(json.dumps({"track_id": "b", **fingerprint}), encoding="utf-8")
    cache_path = tmp_path / "relationships.sqlite"
    monkeypatch.setattr(
        sys,
        "argv",
        ["sweet-fades", "compare", str(path_a), str(path_b),
         "--cache", str(cache_path)],
    )

    assert main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["relationship_score"] == 100
    assert output["status"] == "usable"
    assert cache_path.exists()
