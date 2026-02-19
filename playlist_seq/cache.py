"""SQLite caching layer for API responses and computed features."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

DEFAULT_CACHE_DIR = Path.home() / ".playlist-seq"
DEFAULT_CACHE_DB = DEFAULT_CACHE_DIR / "cache.db"


class FeatureCache:
    """Simple SQLite cache for track features and API responses."""

    def __init__(self, db_path: Path = DEFAULT_CACHE_DB):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self._init_tables()

    def _init_tables(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS musicbrainz_lookup (
                artist TEXT NOT NULL,
                title TEXT NOT NULL,
                mbid TEXT,
                response_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (artist, title)
            );
            CREATE TABLE IF NOT EXISTS track_features (
                mbid TEXT PRIMARY KEY,
                bpm REAL,
                energy REAL,
                key_camelot TEXT,
                source TEXT,
                raw_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        self.conn.commit()

    def get_mbid(self, artist: str, title: str) -> Optional[str]:
        row = self.conn.execute(
            "SELECT mbid FROM musicbrainz_lookup WHERE artist=? AND title=?",
            (artist.lower(), title.lower()),
        ).fetchone()
        return row[0] if row else None

    def set_mbid(self, artist: str, title: str, mbid: str, response: dict) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO musicbrainz_lookup
               (artist, title, mbid, response_json)
               VALUES (?, ?, ?, ?)""",
            (artist.lower(), title.lower(), mbid, json.dumps(response)),
        )
        self.conn.commit()

    def get_features(self, mbid: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT bpm, energy, key_camelot, source FROM track_features WHERE mbid=?",
            (mbid,),
        ).fetchone()
        if row:
            return {"bpm": row[0], "energy": row[1], "key": row[2], "source": row[3]}
        return None

    def set_features(
        self, mbid: str, bpm: float, energy: float, key: str, source: str, raw: dict
    ) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO track_features
               (mbid, bpm, energy, key_camelot, source, raw_json)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (mbid, bpm, energy, key, source, json.dumps(raw)),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
