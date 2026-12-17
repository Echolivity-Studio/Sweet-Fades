from __future__ import annotations

import argparse
import json
import sys

from sweetfades.analyzer import analyze_wav
from sweetfades.audio_fingerprint import fingerprint_wav


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="sweet-fades",
        description="Sweet Fades local audio analysis engine",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyse an integer-PCM WAV file")
    analyze.add_argument("file")
    analyze.add_argument("--window", type=float, default=0.1)
    analyze.add_argument("--silence-threshold", type=float, default=-60.0)
    analyze.add_argument("--minimum-silence", type=float, default=0.25)
    analyze.add_argument("--pretty", action="store_true")

    fingerprint = sub.add_parser(
        "fingerprint",
        help="Extract an audio-derived fingerprint from a PCM WAV file",
    )
    fingerprint.add_argument("file")
    fingerprint.add_argument("--track-id", required=True)
    fingerprint.add_argument("--pretty", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "analyze":
            result = analyze_wav(
                args.file,
                window_seconds=args.window,
                silence_threshold_dbfs=args.silence_threshold,
                minimum_silence_seconds=args.minimum_silence,
            )
        else:
            result = fingerprint_wav(args.file, track_id=args.track_id)
    except (OSError, ValueError) as exc:
        print(f"sweet-fades: error: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2 if args.pretty else None, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
