from __future__ import annotations

import argparse
import json
import sys

from sweetfades.analyzer import analyze_wav


def main() -> int:
    parser = argparse.ArgumentParser(prog="sweet-fades", description="Sweet Fades audio analysis engine")
    sub = parser.add_subparsers(dest="command", required=True)
    analyze = sub.add_parser("analyze", help="Analyse an integer-PCM WAV file")
    analyze.add_argument("file")
    analyze.add_argument("--window", type=float, default=0.1)
    analyze.add_argument("--silence-threshold", type=float, default=-60.0)
    analyze.add_argument("--minimum-silence", type=float, default=0.25)
    analyze.add_argument("--pretty", action="store_true")
    args = parser.parse_args()
    try:
        result = analyze_wav(args.file, window_seconds=args.window,
                             silence_threshold_dbfs=args.silence_threshold,
                             minimum_silence_seconds=args.minimum_silence)
    except (OSError, ValueError) as exc:
        print(f"sweet-fades: error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2 if args.pretty else None, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
