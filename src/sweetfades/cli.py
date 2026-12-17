from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from sweetfades.analyzer import analyze_wav
from sweetfades.media import fingerprint_media
from sweetfades.relationship import compare_fingerprints
from sweetfades.relationship_cache import RelationshipCache


def _read_fingerprint(path: str) -> Mapping[str, Any]:
    with Path(path).open(encoding="utf-8") as source:
        value = json.load(source)
    if not isinstance(value, Mapping):
        raise TypeError(f"Fingerprint file must contain a JSON object: {path}")
    return value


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
        help="Extract an audio-derived fingerprint from WAV or FFmpeg-supported media",
    )
    fingerprint.add_argument("file")
    fingerprint.add_argument("--track-id", required=True)
    fingerprint.add_argument("--pretty", action="store_true")

    compare = sub.add_parser(
        "compare",
        help="Compare two previously extracted fingerprint JSON files",
    )
    compare.add_argument("fingerprint_a")
    compare.add_argument("fingerprint_b")
    compare.add_argument("--cache", help="Optional SQLite relationship cache path")
    compare.add_argument("--pretty", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "analyze":
            result = analyze_wav(
                args.file,
                window_seconds=args.window,
                silence_threshold_dbfs=args.silence_threshold,
                minimum_silence_seconds=args.minimum_silence,
            )
        elif args.command == "fingerprint":
            result = fingerprint_media(args.file, track_id=args.track_id)
        else:
            track_a = _read_fingerprint(args.fingerprint_a)
            track_b = _read_fingerprint(args.fingerprint_b)
            if args.cache:
                result = RelationshipCache(args.cache).get_or_compare(track_a, track_b)
            else:
                result = compare_fingerprints(track_a, track_b)
    except (OSError, TypeError, ValueError) as exc:
        print(f"sweet-fades: error: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2 if args.pretty else None, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
