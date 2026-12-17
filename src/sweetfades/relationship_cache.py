"""SQLite cache for deterministic pairwise relationship results."""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from sweetfades.relationship import MODEL_VERSION, compare_fingerprints


class RelationshipCache:
    """Persist pair scores, keyed by both fingerprint versions and model version."""

    def __init__(self, database: str | Path) -> None:
        self.database = str(database)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, timeout=10.0)
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS relationship_cache (
                    track_a TEXT NOT NULL,
                    track_b TEXT NOT NULL,
                    fingerprint_version_a TEXT NOT NULL,
                    fingerprint_version_b TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    PRIMARY KEY (
                        track_a, track_b,
                        fingerprint_version_a, fingerprint_version_b,
                        model_version
                    ),
                    CHECK (track_a < track_b)
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_relationship_cache_track_a "
                "ON relationship_cache(track_a)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_relationship_cache_track_b "
                "ON relationship_cache(track_b)"
            )

    @staticmethod
    def _key(track_a: Mapping[str, Any], track_b: Mapping[str, Any]) -> tuple[str, str, str, str]:
        id_a, id_b = track_a.get("track_id"), track_b.get("track_id")
        version_a, version_b = track_a.get("fingerprint_version"), track_b.get("fingerprint_version")
        if not all(isinstance(value, str) and value for value in (id_a, id_b, version_a, version_b)):
            raise ValueError("Track IDs and fingerprint versions must be non-empty strings.")
        if id_a == id_b:
            raise ValueError("Cannot cache a relationship for a track compared with itself.")
        if id_a < id_b:
            return id_a, id_b, version_a, version_b
        return id_b, id_a, version_b, version_a

    def get(self, track_a: Mapping[str, Any], track_b: Mapping[str, Any],
            *, model_version: str = MODEL_VERSION) -> dict[str, Any] | None:
        key = self._key(track_a, track_b)
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT result_json FROM relationship_cache
                WHERE track_a=? AND track_b=?
                  AND fingerprint_version_a=? AND fingerprint_version_b=?
                  AND model_version=?
                """,
                (*key, model_version),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, track_a: Mapping[str, Any], track_b: Mapping[str, Any],
            result: Mapping[str, Any]) -> None:
        key = self._key(track_a, track_b)
        if result.get("track_a") != key[0] or result.get("track_b") != key[1]:
            raise ValueError("Relationship result track IDs do not match cache key.")
        model_version = result.get("model_version")
        if not isinstance(model_version, str) or not model_version:
            raise ValueError("Relationship result requires a model_version.")
        payload = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO relationship_cache (
                    track_a, track_b, fingerprint_version_a, fingerprint_version_b,
                    model_version, result_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (
                    track_a, track_b, fingerprint_version_a, fingerprint_version_b,
                    model_version
                ) DO UPDATE SET result_json=excluded.result_json
                """,
                (*key, model_version, payload),
            )

    def get_or_compare(self, track_a: Mapping[str, Any],
                       track_b: Mapping[str, Any]) -> dict[str, Any]:
        """Return a cached pair result or calculate and persist it on a cache miss."""
        cached = self.get(track_a, track_b)
        if cached is not None:
            return cached
        result = compare_fingerprints(track_a, track_b)
        self.put(track_a, track_b, result)
        return result

    def top_related(self, track: Mapping[str, Any],
                    candidates: list[Mapping[str, Any]], *,
                    limit: int = 10) -> list[dict[str, Any]]:
        """Return top related candidates, reusing cached pair scores."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer.")
        ranked: list[tuple[float, str, dict[str, Any]]] = []
        for candidate in candidates:
            if candidate.get("track_id") == track.get("track_id"):
                continue
            result = self.get_or_compare(track, candidate)
            if result["status"] != "insufficient_data":
                ranked.append((result["relationship_score"],
                               str(candidate["track_id"]), result))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        return [item[2] for item in ranked[:limit]]

    def invalidate_track(self, track_id: str) -> int:
        if not isinstance(track_id, str) or not track_id:
            raise ValueError("track_id must be a non-empty string.")
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM relationship_cache WHERE track_a=? OR track_b=?",
                (track_id, track_id),
            )
            return cursor.rowcount

    def clear_model(self, model_version: str) -> int:
        if not isinstance(model_version, str) or not model_version:
            raise ValueError("model_version must be a non-empty string.")
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM relationship_cache WHERE model_version=?",
                (model_version,),
            )
            return cursor.rowcount
