"""Deterministic PCM WAV analysis for Sweet Fades R0.1."""
from __future__ import annotations

import math
import wave
from pathlib import Path
from typing import Any


def _decode_sample