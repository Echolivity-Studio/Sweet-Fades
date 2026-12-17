"""Optional FFmpeg decoder for compressed audio formats."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from sweetfades.audio_fingerprint import (
    FINGERPRINT_VERSION,
    TARGET_SAMPLE_RATE,
    fingerprint_wav,
)


def fingerprint_media(
    path: str | Path,
    *,
    track_id: str,
    ffmpeg_binary: str = "ffmpeg",
) -> dict[str, Any]:
    """Fingerprint WAV directly or decode compressed media through FFmpeg."""
    source = Path(path)
    if source.suffix.lower() == ".wav":
        return fingerprint_wav(source, track_id=track_id)

    executable = shutil.which(ffmpeg_binary)
    if executable is None:
        raise ValueError(
            "FFmpeg was not found. Install FFmpeg and ensure it is on PATH "
            "to fingerprint compressed audio."
        )

    with tempfile.TemporaryDirectory(prefix="sweet-fades-") as directory:
        decoded_path = Path(directory) / "decoded.wav"
        command = [
            executable,
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(TARGET_SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            str(decoded_path),
        ]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=600,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("FFmpeg decoding timed out after 10 minutes.") from exc
        if completed.returncode != 0 or not decoded_path.is_file():
            detail = completed.stderr.strip()[-1000:]
            suffix = f" Details: {detail}" if detail else ""
            raise ValueError(f"FFmpeg could not decode {source.name}.{suffix}")

        result = fingerprint_wav(decoded_path, track_id=track_id)

    result["fingerprint_version"] = f"{FINGERPRINT_VERSION}+ffmpeg"
    result["source"]["filename"] = source.name
    result["extractor"]["decoder"] = "ffmpeg"
    result["extractor"]["decoder_output_sample_rate_hz"] = TARGET_SAMPLE_RATE
    for dimension in result["dimensions"].values():
        dimension["method"] = f"{dimension['method']}+ffmpeg"
    return result
