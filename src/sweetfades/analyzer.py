"""Deterministic PCM WAV analysis for Sweet Fades R0.1."""
from __future__ import annotations

import math
import wave
from pathlib import Path
from typing import Any


def _decode_sample(raw: bytes, sample_width: int) -> int:
    if sample_width == 1:
        return raw[0] - 128
    if sample_width in (2, 4):
        return int.from_bytes(raw, "little", signed=True)
    if sample_width == 3:
        extension = b"\xff" if raw[2] & 0x80 else b"\x00"
        return int.from_bytes(raw + extension, "little", signed=True)
    raise ValueError(f"Unsupported PCM sample width: {sample_width} bytes")


def _dbfs(amplitude: float) -> float:
    return -120.0 if amplitude <= 0 else max(-120.0, 20.0 * math.log10(amplitude))


def analyze_wav(path: str | Path, *, window_seconds: float = 0.1,
                silence_threshold_dbfs: float = -60.0,
                minimum_silence_seconds: float = 0.25) -> dict[str, Any]:
    source = Path(path)
    if window_seconds <= 0 or minimum_silence_seconds < 0:
        raise ValueError("Window must be positive and minimum silence cannot be negative.")
    try:
        with wave.open(str(source), "rb") as wav:
            channels, sample_rate = wav.getnchannels(), wav.getframerate()
            width, frame_count = wav.getsampwidth(), wav.getnframes()
            if wav.getcomptype() != "NONE":
                raise ValueError("Only uncompressed PCM WAV is supported in R0.1.")
            if channels < 1 or sample_rate < 1 or width not in (1, 2, 3, 4):
                raise ValueError("Invalid or unsupported PCM WAV format.")
            frames_per_window = max(1, round(sample_rate * window_seconds))
            max_integer = float(1 << (width * 8 - 1))
            rms_values, peaks, silence_flags = [], [], []
            processed = 0
            while processed < frame_count:
                count = min(frames_per_window, frame_count - processed)
                raw = wav.readframes(count)
                frame_bytes = channels * width
                raw = raw[:len(raw) - len(raw) % frame_bytes]
                if not raw:
                    break
                squares, peak, samples = 0.0, 0.0, 0
                for offset in range(0, len(raw), width):
                    value = _decode_sample(raw[offset:offset + width], width)
                    normalized = value / max_integer
                    peak = max(peak, abs(normalized))
                    squares += normalized * normalized
                    samples += 1
                rms_db = _dbfs(math.sqrt(squares / samples)) if samples else -120.0
                rms_values.append(round(rms_db, 3))
                peaks.append(peak)
                silence_flags.append(rms_db <= silence_threshold_dbfs)
                processed += count
    except wave.Error as exc:
        raise ValueError(f"Unable to read WAV file: {exc}") from exc

    duration, actual_window = frame_count / sample_rate, frames_per_window / sample_rate
    regions, run_start = [], None
    for index, silent in enumerate(silence_flags + [False]):
        if silent and run_start is None:
            run_start = index
        elif not silent and run_start is not None:
            start, end = run_start * actual_window, min(duration, index * actual_window)
            if end - start >= minimum_silence_seconds:
                regions.append({"start_seconds": round(start, 3), "end_seconds": round(end, 3)})
            run_start = None
    return {
        "schema_version": 1, "analysis_version": "0.1.0",
        "source": {"path": source.name},
        "audio": {"duration_seconds": round(duration, 6), "sample_rate_hz": sample_rate,
                  "channels": channels, "sample_format": f"pcm_s{width * 8}le"},
        "measurements": {"sample_peak_dbfs": round(_dbfs(max(peaks, default=0.0)), 3),
                         "window_seconds": round(actual_window, 6), "window_rms_dbfs": rms_values},
        "silence": {"threshold_dbfs": silence_threshold_dbfs,
                    "minimum_duration_seconds": minimum_silence_seconds, "regions": regions},
    }
