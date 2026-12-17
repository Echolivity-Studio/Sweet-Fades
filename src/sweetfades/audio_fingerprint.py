"""Baseline audio-derived musical fingerprints from uncompressed PCM WAV files.

Features are deliberately transparent and versioned. They are not genre, mood,
key, or section classifiers, and their confidence values are provisional.
"""
from __future__ import annotations

import itertools
import wave
from pathlib import Path
from typing import Any

import numpy as np

FINGERPRINT_VERSION = "audio-fingerprint-v1"
METHOD = "sweet-fades-dsp-v1"
TARGET_SAMPLE_RATE = 11025
ENERGY_WINDOW_SECONDS = 0.1


def _decode_pcm(raw: bytes, width: int) -> np.ndarray:
    if width == 1:
        values = np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0
        return values / 128.0
    if width == 2:
        values = np.frombuffer(raw, dtype="<i2").astype(np.float32)
        return values / 32768.0
    if width == 3:
        bytes_ = np.frombuffer(raw, dtype=np.uint8)
        if bytes_.size % 3:
            raise ValueError("Truncated 24-bit PCM sample data.")
        triples = bytes_.reshape(-1, 3).astype(np.int32)
        values = triples[:, 0] | (triples[:, 1] << 8) | (triples[:, 2] << 16)
        values = (values ^ 0x800000) - 0x800000
        return values.astype(np.float32) / 8388608.0
    if width == 4:
        values = np.frombuffer(raw, dtype="<i4").astype(np.float32)
        return values / 2147483648.0
    raise ValueError(f"Unsupported PCM sample width: {width} bytes.")


def _read_mono(path: str | Path) -> tuple[np.ndarray, int, int]:
    try:
        with wave.open(str(path), "rb") as wav:
            channels = wav.getnchannels()
            sample_rate = wav.getframerate()
            width = wav.getsampwidth()
            if wav.getcomptype() != "NONE":
                raise ValueError("Only uncompressed PCM WAV is supported by this extractor.")
            if channels < 1 or sample_rate < 1 or width not in (1, 2, 3, 4):
                raise ValueError("Invalid or unsupported PCM WAV format.")
            raw = wav.readframes(wav.getnframes())
    except wave.Error as exc:
        raise ValueError(f"Unable to read WAV file: {exc}") from exc

    source_sample_rate = sample_rate
    samples = _decode_pcm(raw, width)
    usable = samples.size - samples.size % channels
    if usable == 0:
        raise ValueError("WAV file contains no audio samples.")
    mono = samples[:usable].reshape(-1, channels).mean(axis=1, dtype=np.float64)
    if sample_rate > TARGET_SAMPLE_RATE:
        output_length = max(1, round(mono.size * TARGET_SAMPLE_RATE / sample_rate))
        boundaries = np.linspace(0, mono.size, output_length + 1, dtype=np.int64)
        cumulative = np.concatenate(([0.0], np.cumsum(mono, dtype=np.float64)))
        starts, ends = boundaries[:-1], boundaries[1:]
        counts = np.maximum(1, ends - starts)
        mono = (cumulative[ends] - cumulative[starts]) / counts
        sample_rate = TARGET_SAMPLE_RATE
    elif sample_rate < TARGET_SAMPLE_RATE:
        output_length = max(1, round(mono.size * TARGET_SAMPLE_RATE / sample_rate))
        old_positions = np.arange(mono.size, dtype=np.float64)
        new_positions = np.arange(output_length, dtype=np.float64) * sample_rate / TARGET_SAMPLE_RATE
        mono = np.interp(new_positions, old_positions, mono)
        sample_rate = TARGET_SAMPLE_RATE
    return np.asarray(mono, dtype=np.float32), sample_rate, source_sample_rate


def _normalise(values: np.ndarray) -> list[float]:
    return [round(float(value), 6) for value in np.clip(values, 0.0, 1.0)]


def _spectral_profile(samples: np.ndarray, sample_rate: int) -> list[float]:
    frame_size = 2048
    hop = sample_rate // 2
    if samples.size < frame_size:
        padded = np.pad(samples, (0, frame_size - samples.size))
        frames = padded[np.newaxis, :]
    else:
        starts = np.arange(0, samples.size - frame_size + 1, hop, dtype=np.int64)
        frames = np.stack([samples[start:start + frame_size] for start in starts])
    window = np.hanning(frame_size).astype(np.float32)
    magnitude = np.abs(np.fft.rfft(frames * window, axis=1))
    power = np.mean(magnitude * magnitude, axis=0)
    frequencies = np.fft.rfftfreq(frame_size, 1.0 / sample_rate)
    edges = np.geomspace(40.0, sample_rate / 2.0, 33)
    bands = []
    for low, high in itertools.pairwise(edges):
        selected = power[(frequencies >= low) & (frequencies < high)]
        bands.append(float(np.mean(selected)) if selected.size else 0.0)
    profile = np.asarray(bands, dtype=np.float64)
    total = float(profile.sum())
    if total <= 1e-20:
        return [0.0] * len(bands)
    return _normalise(profile / total)


def _energy_profile(samples: np.ndarray, sample_rate: int) -> tuple[list[float], np.ndarray]:
    frame = max(1, round(sample_rate * ENERGY_WINDOW_SECONDS))
    usable = samples.size - samples.size % frame
    if usable == 0:
        padded = np.pad(samples, (0, frame - samples.size))
        blocks = padded.reshape(1, frame)
    else:
        blocks = samples[:usable].reshape(-1, frame)
    rms = np.sqrt(np.mean(blocks.astype(np.float64) ** 2, axis=1))
    db = 20.0 * np.log10(np.maximum(rms, 1e-6))
    percentiles = np.percentile(db, [10, 25, 50, 75, 90])
    mapped = np.clip((percentiles + 60.0) / 60.0, 0.0, 1.0)
    spread = np.clip((percentiles[4] - percentiles[0]) / 40.0, 0.0, 1.0)
    return _normalise(np.append(mapped, spread)), rms


def _rhythm_and_tempo(rms: np.ndarray) -> tuple[list[float], float | None, float]:
    if rms.size < 30 or float(np.max(rms)) < 1e-5:
        return [], None, 0.0
    onset = np.maximum(0.0, np.diff(rms, prepend=rms[0]))
    onset = onset - float(np.mean(onset))
    norm = float(np.linalg.norm(onset))
    signal_norm = float(np.linalg.norm(rms))
    if norm <= max(1e-8, signal_norm * 1e-5):
        return [], None, 0.0
    onset /= norm
    lags = np.arange(3, 11)
    correlations = np.asarray([
        float(np.dot(onset[:-lag], onset[lag:])) for lag in lags
    ])
    correlations = np.clip(correlations, 0.0, 1.0)
    best = int(np.argmax(correlations))
    bpm = 60.0 / (int(lags[best]) * ENERGY_WINDOW_SECONDS)
    peak = float(correlations[best])
    confidence = float(np.clip(0.45 + peak * 0.5, 0.45, 0.9))
    return _normalise(correlations), round(bpm, 3), round(confidence, 3)


def fingerprint_wav(path: str | Path, *, track_id: str) -> dict[str, Any]:
    """Extract a provisional, audio-derived fingerprint from a PCM WAV file."""
    if not isinstance(track_id, str) or not track_id.strip():
        raise ValueError("track_id must be a non-empty string.")
    samples, sample_rate, source_sample_rate = _read_mono(path)
    if samples.size < sample_rate:
        raise ValueError("At least one second of audio is required for fingerprinting.")
    energy, rms = _energy_profile(samples, sample_rate)
    timbre = _spectral_profile(samples, sample_rate)
    rhythm, tempo, tempo_confidence = _rhythm_and_tempo(rms)
    dimensions: dict[str, Any] = {
        "timbre": {
            "features": timbre, "confidence": 0.9, "method": METHOD, "available": True,
        },
        "energy": {
            "features": energy, "confidence": 0.95, "method": METHOD, "available": True,
        },
    }
    if rhythm and tempo is not None:
        dimensions["rhythm"] = {
            "features": rhythm, "confidence": 0.8, "method": METHOD, "available": True,
        }
        dimensions["tempo"] = {
            "features": tempo, "confidence": tempo_confidence,
            "method": METHOD, "available": True,
        }
    return {
        "track_id": track_id,
        "fingerprint_version": FINGERPRINT_VERSION,
        "dimensions": dimensions,
        "source": {
            "filename": Path(path).name,
            "sample_rate_hz": source_sample_rate,
            "analysis_sample_rate_hz": sample_rate,
            "duration_seconds": round(samples.size / sample_rate, 3),
        },
        "extractor": {
            "method": METHOD,
            "notes": [
                "Tempo is a coarse onset-envelope estimate, not a beat grid.",
                "Timbre is a normalized 32-band spectral profile.",
                "Energy is a six-value RMS percentile and spread profile.",
                "No genre, mood, harmony, or structure labels are inferred.",
            ],
        },
    }
