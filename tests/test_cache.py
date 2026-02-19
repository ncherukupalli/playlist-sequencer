"""Tests for SQLite caching layer."""

import os
from pathlib import Path

import pytest
from playlist_seq.cache import FeatureCache


@pytest.fixture
def cache():
    db_path = Path(f"/tmp/test_cache_{os.getpid()}.db")
    c = FeatureCache(db_path)
    yield c
    c.close()
    db_path.unlink(missing_ok=True)


class TestMbidCache:
    def test_get_missing(self, cache):
        assert cache.get_mbid("Unknown", "Song") is None

    def test_set_and_get(self, cache):
        cache.set_mbid("Radiohead", "Creep", "abc-123", {"result": "ok"})
        assert cache.get_mbid("Radiohead", "Creep") == "abc-123"

    def test_case_insensitive(self, cache):
        cache.set_mbid("Radiohead", "Creep", "abc-123", {})
        assert cache.get_mbid("radiohead", "creep") == "abc-123"

    def test_overwrite(self, cache):
        cache.set_mbid("A", "B", "old", {})
        cache.set_mbid("A", "B", "new", {})
        assert cache.get_mbid("A", "B") == "new"


class TestFeatureCache:
    def test_get_missing(self, cache):
        assert cache.get_features("nonexistent") is None

    def test_set_and_get(self, cache):
        cache.set_features("abc-123", 120.0, 0.75, "8B", "essentia", {"raw": True})
        result = cache.get_features("abc-123")
        assert result is not None
        assert result["bpm"] == 120.0
        assert result["energy"] == 0.75
        assert result["key"] == "8B"
        assert result["source"] == "essentia"

    def test_overwrite(self, cache):
        cache.set_features("abc", 100, 0.5, "1A", "manual", {})
        cache.set_features("abc", 140, 0.8, "5B", "essentia", {})
        result = cache.get_features("abc")
        assert result["bpm"] == 140
        assert result["key"] == "5B"
